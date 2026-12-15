"""Exercise the proposed Precise card adapter against the frozen Atlas baseline.

This diagnostic writes aggregate results only. It cannot create an Atlas ledger
or change the Atlas release selection.
"""

import csv
import gzip
import json
import re
import sqlite3
import sys
from collections import Counter
from contextlib import closing, redirect_stdout
from hashlib import sha256
from urllib.parse import urlsplit

from check_reconciliation import EXPORTS, INTAKE, RAW, current, read, sha


RAW_OVERRIDE_BLOCKERS = (
    'informationWithheld', 'dataGeneralizations', 'decimalLatitude', 'decimalLongitude',
    'verbatimLatitude', 'verbatimLongitude', 'verbatimCoordinates',
)


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def position(selection):
    return selection['longitude'], selection['latitude']


def project_card(row, base_point):
    """Return the final point, caption and seven Atlas fields, or no card.

    Callers must first enforce source access and pairing rules. A null final
    point is an unmapped result even when the base has coordinates.
    """
    action = row['internalDisplay']
    if action == 'no_card':
        return None

    selected = row['selection']
    caption = ''
    if action == 'use_selected':
        final_point = position(selected)
        if row['origin'] == 'supplied':
            label = 'Supplied coordinates'
        elif row['disputed']:
            label = 'Disputed location'
        elif row['status'] == 'provisional':
            label = 'Provisional estimate'
        else:
            label = 'Research estimate'
        caption = f"{label} · {row['scope']}"
    elif action == 'keep_base':
        final_point = base_point
        if selected and position(selected) != base_point:
            raise ValueError('Catalogue selection differs from its paired base point')
    elif action == 'unmapped':
        # Do not carry spatial metadata, interpreted places or notes containing
        # coordinates into an intentionally unmapped card.
        return None, 'Collecting location unmapped', ('',) * 7
    else:
        raise ValueError(f'Unsupported Atlas display action {action!r}')

    links = {}
    for source in row['sources']:
        if source['showOnCard']:
            url = source['url']
            parsed = urlsplit(url)
            if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password:
                raise ValueError('Invalid visible source URL')
            links.setdefault(url, source['title'])

    note = row['cardNote']
    if any(int(number) > len(links) for number in re.findall(r'\[([1-9][0-9]*)\]', note)):
        raise ValueError('Card note references a missing citation')

    coords = f'{final_point[1]}, {final_point[0]}' if final_point else ''
    details = {'confidence': row['confidence'], 'method': row['method']}
    if selected and selected['radiusM'] is not None:
        details['radius'] = selected['radiusM']
    if row['disputed']:
        details['conflict'] = True
    if area := row['widerArea']:
        details['area'] = [*position(area), area['radiusM']]
    fields = (note, compact([[title, url] for url, title in links.items()]) if links else '',
              row['interpretedLocality'], row['parentLocality'], ' | '.join(row['aliases']),
              coords, compact(details))
    return final_point, caption, fields


def base_catalogue(manifest):
    directory = INTAKE / 'atlas/dist/data'
    schema = read(directory / 'records.json')['paleontology']
    serialized = json.dumps(schema, sort_keys=True, separators=(',', ':')).encode()
    if sha256(serialized).hexdigest() != manifest['basePaleontology']:
        raise ValueError('Frozen Atlas base schema differs from return manifest')

    base = {}
    for group, info in schema['groups'].items():
        group_count = mapped = 0
        for name in info['files']:
            chunk = directory / 'paleontology' / name
            if name != sha(chunk)[:24] + '.json.gz':
                raise ValueError('Frozen base chunk failed its content hash')
            with gzip.open(chunk, 'rt', encoding='utf-8') as stream:
                _, rows, _ = json.load(stream)
            for catalog, lon, lat, identity, *_ in rows:
                gbif_id = identity['gbif'] if isinstance(identity, dict) else identity
                if gbif_id in base or (lon is None) != (lat is None):
                    raise ValueError('Duplicate GBIF ID or incomplete point in base chunk')
                base[gbif_id] = (catalog, group, (lon, lat) if lon is not None else None)
                group_count += 1
                mapped += lon is not None
        if (group_count, mapped) != (info['count'], info['mapped']):
            raise ValueError('Frozen base chunk counts differ from its schema')
    return base


def preflight():
    with redirect_stdout(sys.stderr):
        version = current()
    export = EXPORTS / version
    manifest = read(export / 'manifest.json')
    base = base_catalogue(manifest)
    actions, dispositions, selected, unmapped = (Counter() for _ in range(4))
    coverage = Counter()

    frozen = (INTAKE / 'reconciliation.sqlite').resolve().as_uri() + '?mode=ro&immutable=1'
    with (
        closing(sqlite3.connect(frozen, uri=True)) as db,
        gzip.open(export / manifest['returnFile'], 'rt', encoding='utf-8') as source,
        RAW.open(encoding='utf-8-sig', newline='') as snapshot,
    ):
        comparison = db.execute('''
            SELECT source_row, gbifID, occurrenceID, catalogNumber, verbatim, layer, atlas_lon, atlas_lat
            FROM comparison ORDER BY source_row
        ''')
        for line, expected, raw in zip(source, comparison, csv.DictReader(snapshot), strict=True):
            row = json.loads(line)
            identity = tuple(row[key] for key in (
                'sourceRow', 'gbifID', 'occurrenceID', 'catalogNumber', 'verbatimLocality'
            ))
            if identity != expected[:5] or row['checkpoint'] != version:
                raise ValueError('Return row differs from frozen Atlas occurrence pairing')
            if identity[1:4] != tuple(raw[key] for key in ('gbifID', 'occurrenceID', 'catalogNumber')):
                raise ValueError('Return row differs from the raw occurrence')
            action = row['internalDisplay']
            pending = row['decisionID'].startswith('OPEN/')
            disposition = 'pending' if pending else row['status']
            actions[action] += 1
            dispositions[disposition] += 1
            coverage['occurrences'] += 1
            layer, old_lon, old_lat = expected[5:]
            entry = base.pop(row['gbifID'], None)
            if action == 'no_card':
                if layer or entry is not None or project_card(row, None) is not None:
                    raise ValueError('Collection-only row would create a specimen card')
                continue
            if entry is None or entry[:2] != (row['catalogNumber'], layer):
                raise ValueError('Atlas GBIF ID, catalogue string or preparation layer differs')
            coverage['cards'] += 1
            coverage['types'] += layer == 'types'
            base_point = entry[2]
            coverage['baseMapped'] += base_point is not None
            point, _, fields = project_card(row, base_point)
            coverage['projectedMapped'] += point is not None
            if fields[5] and tuple(map(float, fields[5].split(', '))) != point[::-1]:
                raise ValueError('Atlas coordinate search pair differs from marker')
            if action == 'unmapped':
                if point is not None or any(fields):
                    raise ValueError('An unmapped card still contains geographic display fields')
                unmapped['fromBase'] += base_point is not None
                unmapped['fromTransferredPrecise'] += old_lon is not None and old_lat is not None
                unmapped[disposition] += 1
            if action == 'use_selected':
                if any(raw.get(key) for key in RAW_OVERRIDE_BLOCKERS) or (
                    raw.get('hasGeospatialIssues', '').lower() == 'true'
                ):
                    raise ValueError('Atlas selection conflicts with raw source geography or restrictions')
                selected[disposition] += 1
                if point != position(row['selection']):
                    raise ValueError('Atlas marker differs from the selected position')

    if base or coverage['occurrences'] != manifest['rows']:
        raise ValueError('Incomplete occurrence coverage')
    if actions != manifest['internalDisplay'] or dispositions != manifest['dispositions']:
        raise ValueError('Return totals differ from the manifest')
    return dict(checkpoint=version, manifestSHA256=sha(export / 'manifest.json'),
                returnSHA256=manifest['returnSHA256'], basePaleontology=manifest['basePaleontology'],
                importReady=False, coverage=dict(coverage), dispositions=dict(dispositions),
                actions=dict(actions), selectedByDisposition=dict(selected),
                unmapped=dict(unmapped))


if __name__ == '__main__':
    print(json.dumps(preflight(), indent=2))
