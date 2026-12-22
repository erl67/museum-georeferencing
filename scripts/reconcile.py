"""Assemble an internal, source-ordered research checkpoint from the immutable comparison."""
import csv
import gzip
import hashlib
import io
import itertools
import json
import math
import re
import shutil
import sqlite3
import statistics
import subprocess
import sys
from collections import Counter, defaultdict
from contextlib import ExitStack
from datetime import date as calendar_date
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlencode

import assess
import review

ROOT = assess.BASE
sys.path.insert(0, str(ROOT / 'local/gis'))
from geographiclib.geodesic import Geodesic

COL = assess.F.stem
BASE = ROOT / 'research'
INTAKE = BASE / 'atlas_intake' / COL / '2026-12-15'
BATCHES = BASE / 'locality_investigations/reconciliation'
EXPORTS = BASE / 'atlas_exports'
EVIDENCE = ROOT / 'evidence/reconciliation'
SCRATCH = ROOT / 'local/build/reconcile'
RETURN = COL + '_Atlas_Return.jsonl.gz'
DATASET = '6720aee6-2aad-446d-bb97-ba009d1b5666'
CONTRACT = 'cm-atlas-return-v1'
ORIGINAL = '2026-12-14-independent'
SOURCE_KEYS = ('title', 'url', 'locator', 'supports', 'origin', 'showOnCard')
ALTS = ('base', 'a0', 'g', 'a1', 'atlas')
TOTAL = 84309
DATE = '2026-12-15'
HOLD = 'Internal research only. Institutional and release review pending.'
STAGES = ('Reviewed and resolved', 'Reviewed but unresolved', 'Awaiting review')


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def rel(p):
    return p.relative_to(ROOT).as_posix()


def put(path, text):
    tmp = path.with_suffix(path.suffix + '.part')
    tmp.write_text(text, encoding='utf8', newline='\n')
    tmp.replace(path)


def dump(path, x):
    put(path, json.dumps(x, ensure_ascii=False, indent=2, allow_nan=False) + '\n')


def guard(version):
    assert __debug__ and re.fullmatch(r'\d{4}-\d\d-\d\d-r\d{2,}', version)
    assert ROOT == Path.cwd().resolve() == Path(subprocess.check_output(
        ['git','rev-parse','--show-toplevel'], text=True).strip()).resolve()
    assert sha(assess.F) == assess.HASH
    return SCRATCH / version


def db_open():
    db = sqlite3.connect((INTAKE/'reconciliation.sqlite').as_uri()+'?mode=ro&immutable=1', uri=True)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA temp_store=MEMORY')
    db.execute('PRAGMA query_only=ON')
    return db


def csvrows(p):
    with p.open(encoding='utf-8-sig', newline='') as f:
        yield from csv.DictReader(f, strict=True)


def table(name, folder=assess.OUT):
    return folder / (COL+'_'+name+'.csv')


def fields(name):
    with table(name).open(encoding='utf-8-sig', newline='') as f:
        return next(csv.reader(f))


def save(p, cols, rows):
    with p.open('w', encoding='utf-8-sig', newline='') as f:
        w=csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)


def getkey(row):
    return row['locality_id']+'/'+row['investigation_id']


def snapshot():
    paths = [*sorted(BATCHES.glob('*.json')), *sorted(p for p in EVIDENCE.rglob('*') if p.is_file())]
    return {rel(p):sha(p) for p in paths}


def load_rules(db):
    members=defaultdict(dict)
    for d in db.execute('select * from decisions order by source_row'):
        members[getkey(d)][d['gbifID']]=d['catalogNumber']
    assert len(members)==3758
    rules, source, by_id = {}, {}, {}
    seen_rules=set()
    for path in sorted(BATCHES.glob('*.json')):
        batch=read(path)
        # A later file may partition an entire prior decision, never part of it.
        # Pin the input bytes and keep the original batch and its evidence intact.
        parents={}
        remaining={}
        for old,digest in batch.get('supersedesRules',{}).items():
            parent=parents[old]=rules.pop(old)
            assert sha(ROOT/parent['file'])==digest,old
            ids=remaining[old]={g for g,r in by_id.items() if r is parent}
            assert len(ids)==parent['count'],old
            for g in ids:
                del by_id[g]
        # Bibliographic errata amend the register without editing sealed sources.
        for sid,change in batch.get('sourceDateCorrections',{}).items():
            assert source[sid]['accessed']==change['was'] and change['reason'],sid
            source[sid]['accessed']=calendar_date.fromisoformat(change['now']).isoformat()
        for sid,s in batch['sources'].items():
            assert sid not in source and all(k in s for k in (*SOURCE_KEYS,'rights')),sid
            assert s['url'] is None or re.fullmatch(r'https://\S+',s['url']), (sid,s['url'])
            assert s['url'] or not s['showOnCard']
            s.setdefault('accessed',batch.get('date',DATE))
            source[sid]=s
        for rule in batch['rules']:
            rid=rule['id']
            rule.setdefault('aliases',[])
            assert isinstance(rule['aliases'],list) and all(isinstance(s,str) for s in rule['aliases']),rid
            assert all(k in rule for k in ('place','confidence','method','scope','next','note','disputed','check')),rid
            assert rid not in seen_rules and rule['count']>0 and rule['rationale'] and rule['budget'],rid
            seen_rules.add(rid)
            pairs=rule['pairs']
            assert len(set(pairs))==len(pairs) and set(pairs)<=members.keys(),rid
            all_ids={g:cat for p in pairs for g,cat in members[p].items()}
            only=rule.get('only',list(all_ids))
            exclude=rule.get('except',[])
            assert len(only)==len(set(only)) and set(only)<=all_ids.keys(), rid
            assert set(exclude)<=set(only) and len(set(exclude))==len(exclude),rid
            ids=set(only)-set(exclude)
            assert len(ids)==rule['count'] and all(ids & members[p].keys() for p in pairs), (rid,len(ids))
            assert not (ids & by_id.keys()),(rid,list(ids & by_id.keys())[:3])
            inherited=set()
            if parents:
                old=rule['replacesRule']
                assert ids<=remaining[old],rid
                remaining[old]-=ids
                inherited=set(parents[old]['sources'])
                assert inherited<=set(rule['sources']) and rule['revision']>parents[old]['revision'],rid
            else:
                assert 'replacesRule' not in rule,rid
            assert set(rule['sources'])<=batch['sources'].keys()|inherited and rule['sources'],rid
            assert len(rule['sources'])==len(set(rule['sources'])),rid
            item_notes=rule.get('specimens',{})
            for cat in item_notes:
                assert sum(all_ids[g]==cat for g in ids)==1,(rid,cat)
            rule['notesByID']={g:item_notes[all_ids[g]] for g in ids if all_ids[g] in item_notes}
            rule['membership']=hashlib.sha256(compact(sorted(ids)).encode()).hexdigest()
            rule['file']=rel(path)
            rule['revision']=rule.get('revision',batch.get('date',DATE))
            rule['links']=[dict(sourceID=k, **{v:source[k][v] for v in SOURCE_KEYS}) for k in rule['sources']]
            rule['primary']=next((s['url'] for s in rule['links'] if s['showOnCard']), '')
            pt=rule['point']
            assert rule['status'] in ('accepted','provisional','unresolved')
            assert rule['confidence'] in ('Very high','High','Moderate','Low','Insufficient evidence'),rid
            assert (pt is None)==(rule['origin']=='none')==(rule['status']=='unresolved')
            if pt is not None:
                lat,lon,radius=pt
                assert -90<=lat<=90 and -180<=lon<=180 and lat and lon and (radius is None or radius>0)
                if rule['status']=='accepted':
                    assert radius and rule['origin']=='research' and rule['primary'] and rule['check'],rid
            rules[rid]=rule
            by_id.update(dict.fromkeys(ids,rule))
        assert not any(remaining.values()),'Incomplete replacement partition'
    return rules,source,by_id


@lru_cache(maxsize=None)
def dist(a,b,c,d):
    if None not in (a,b,c,d):
        return Geodesic.WGS84.Inverse(a,b,c,d)['s12']


def point(pt,budget):
    if pt is not None:
        return dict(latitude=pt[0],longitude=pt[1],datum='WGS84',radiusM=pt[2],budgetOrReason=budget)


def geo_checks():
    from shapely.geometry import shape, Point
    from shapely import STRtree
    import admin
    geos, meta=[],[]
    for geom,st,county,code in admin.files():
        geos.append(geom)
        meta.append(('US',st,county))
    for f in read(ROOT/'evidence/geographic_sources/ne_world.json')['features']:
        geos.append(shape(f['geometry']))
        meta.append((f['properties']['iso'],'',''))
    tree=STRtree(geos)
    @lru_cache(maxsize=None)
    def test(lat,lon):
        if lat is None:
            return ('','','')
        hits=[meta[i] for i in tree.query(Point(lon,lat),predicate='intersects')]
        return tuple(' / '.join(sorted({r[j] for r in hits if r[j]})) for j in range(3))
    return test


def compare_raw(index,d,c,v,old):
    gb=d['gbifID']
    assert c['source_row']==index==int(v['Source Row'])==int(old['sourceRow'])
    for key in ('gbifID','occurrenceID','catalogNumber','verbatimLocality','scientificName','typeStatus','eventDate','recordedBy','fieldNumber','countryCode','stateProvince','county'):
        assert d[key]==old[key],(gb,key)
    assert d['datasetKey']==DATASET and not d['informationWithheld'] and not d['dataGeneralizations']
    assert (gb,d['occurrenceID'],d['catalogNumber'],d['verbatimLocality'],d['typeStatus'])==tuple(c[k] for k in ('gbifID','occurrenceID','catalogNumber','verbatim','type_status'))
    assert (d['decimalLatitude'],d['decimalLongitude'])==(c['gbif_lat'] or '',c['gbif_lon'] or '')
    assert [d[k] for k in ('formation','member','bed','preparations','verbatimScientificName')]==[v[k] for k in ('Formation','Member','Bed','Preparations','Source Identification')]
    assert (c['locality_id'],c['investigation_id'])==(v['Locality Registry ID'],v['Investigation ID'])
    choices=[x for x in review.look.get(d['verbatimLocality'],[]) if review.matches(d,x)]
    assert len(choices)==1 and choices[0]['id']==c['investigation_id'],gb
    match=choices[0]
    assert review.group(d,match)==c['locality_id'] and [match.get(k) for k in ('lat','lon','radius')]==[c['g_lat'],c['g_lon'],c['g_radius_m']],gb
    return hashlib.sha256(compact(list(d.values())).encode()).hexdigest()


def change(c,pt,prefix,examined):
    x,y=c[prefix+'_lat'],c[prefix+'_lon']
    if x is None:
        return 'absent',None
    if not examined:
        return 'pending',None
    if not pt:
        return 'not selected',None
    delta=dist(x,y,*pt[:2])
    if delta<0.001:
        return 'same centre',round(delta,3)
    return 'superseded',round(delta,3)


def screen(c,d,test):
    flags=[]
    for pre in ('g','a0','atlas'):
        lat,lon=c[pre+'_lat'],c[pre+'_lon']
        if lat is None:
            continue
        country,state,county=test(lat,lon)
        label=pre.upper()+' '
        if d['countryCode'] and d['countryCode'] not in country.split(' / '):
            flags.append(label+'country or shoreline')
        if d['countryCode']=='US':
            if d['stateProvince'] and d['stateProvince'] not in state.split(' / '):
                flags.append(label+'state')
            if d['county'] and d['county'].casefold().removesuffix(' county') not in county.casefold():
                flags.append(label+'county')
    if re.search(r'\b(?:T\.?\s*\d+\s*[NS]|SEC(?:TION)?\.?\s*\d+|\d+\s*(?:MI|KM|MILES?)\b)',c['verbatim'],re.I):
        flags.append('survey or offset')
    if c['g_vs_atlas_m'] and c['g_vs_atlas_m']<=1000:
        flags.append('within 1 km, different')
    if c['g_lat'] is not None and c['g_vs_a0_m'] is not None and c['g_vs_a0_m']>c['g_radius_m']:
        flags.append('reopen A0')
    return ' | '.join(flags)


def open_writer(stack,path,head):
    f=stack.enter_context(path.open('w',encoding='utf-8-sig',newline=''))
    w=csv.DictWriter(f, fieldnames=head)
    w.writeheader()
    return w.writerow


def consume(version):
    work=guard(version)
    assert not (EXPORTS/version).exists() and not (assess.OUT/version).exists(), 'Use a new revision'
    work.mkdir(parents=True,exist_ok=True)
    subprocess.run([sys.executable,'-B','-X','utf8',str(INTAKE/'check_intake.py')],check=True)
    start=snapshot()
    current=EXPORTS/'current.json'
    if current.exists():
        from check_reconciliation import current as verify_previous
        previous=verify_previous()
        assert previous<version, 'Checkpoint must supersede current version'
        put(work/'previous.json',current.read_text(encoding='utf8'))
    else:
        assert not (work/'previous.json').exists()
    db=db_open()
    queue={getkey(x):x for x in db.execute('select * from case_queue')}
    older={x['gbifID'] for x in db.execute('select gbifID from earlier_outside')}
    assert len(older)==25179
    oldreg={x['Locality ID']:x for x in db.execute('select * from g_registry')}
    prevcost={x['Locality ID']+'/'+x['Investigation ID']:x for x in db.execute('select * from g_uncertainty')}
    assert set(prevcost)==set(queue)
    _,_,review.look=review.read()
    rules,sources,by_id=load_rules(db)
    print('Saved rules',len(rules),'members',len(by_id),flush=True)
    test=geo_checks()
    return assemble(work,db,start,queue,older,oldreg,prevcost,rules,sources,by_id,test)

EXTRA = ['Decision ID','Revision','Disposition','Prior release review','Provisional latitude','Provisional longitude',
         'G latitude','G longitude','G radius (m)','A0 latitude','A0 longitude','A2 latitude','A2 longitude',
         'A2 radius (m)','Change from G (m)','Change from A2 (m)','G sources','Screen flags','Next evidence','Position budget','Provisional radius (m)']
OTHER = ['Decision ID','Revision']
ANALYSIS = ('Georeferencing_Review','Darwin_Core_Recommendations','Locality_Registry','Research_Sources',
            'Evidence_Associations','Uncertainty_Analysis','Unresolved_and_Priority_Review')
HISTORY = ('gbifID','occurrenceID','catalogNumber','source_row','locality_id','investigation_id','verbatim',
           'type_status','layer','comparison_class','atlas_decision','priority','review_reasons','historical_flags',
           'gbif_lat','gbif_lon','base_label','a0_card','a1_card','atlas_card','g_outcome','g_release','g_place',
           'g_confidence','g_scale','g_source_ids','atlas_label','atlas_place','atlas_radius_m','g_radius_m',
           'g_vs_a0_m','g_vs_atlas_m','wider_lat','wider_lon','wider_radius_m','disputed','identity_check','mixed_context')
REASONS = {
    'different':'Compare both locations and the extent of the collecting feature with independent controls.',
    'atlas_only':'Test the Atlas estimate against the original collection and the independent reason for leaving the position open.',
    'same':'Check locality identity and geographic scope independently. The Atlas reused the earlier decision.',
    'fallback_only':'Resolve the field locality before using a generic reference area.',
    'unmapped':'Seek an original locality register or accession association.',
    'excluded':'Reconcile the catalogue collision and evidence by occurrence ID.',
    'catalogue_only':'Test the original pair against primary documentation.'}


def pending(c,job):
    lead=job['prior_research_lead'] or 'Compare collection register and original published description.'
    # One open decision can span several input comparisons. Use case-wide leads.
    focus=next((k for k in ('different','atlas_only','fallback_only','unmapped','excluded') if job[k]),'same')
    nxt=REASONS[focus]+' '+lead
    return dict(id='OPEN',status='unresolved',point=None,origin='none',place='',scope='',confidence='',
                budget='No reconciliation estimate yet.',method='Awaiting review',
                rationale='Evidence review pending. '+nxt,primary='',links=[],sources=[],aliases=[],
                note='',notesByID={},disputed=bool(c['disputed']),check='',revision=DATE,next=nxt,file='')


def assign(c,r,version):
    gb=c['gbifID']
    kind=r['status']
    pending_case=r['id']=='OPEN'
    accepted=kind=='accepted'
    stage=STAGES[2] if pending_case else STAGES[0] if accepted else STAGES[1]
    outcome='Awaiting review' if pending_case else 'Accepted at stated scale' if accepted else (
        'Provisional position' if kind=='provisional' else 'Reviewed without position')
    origin=r['origin']
    disp=('no_card' if not c['layer'] else 'unmapped' if origin=='none' or (origin=='research' and (r['point'][2] is None or not r['primary'])) else
          'keep_base' if origin=='catalogue' else 'use_selected')
    ident=getkey(c)
    decision=r['id']+'/'+ident
    specimen=r['notesByID'].get(gb,'')
    if not pending_case and r['count']==1 and not specimen:
        specimen=r['note']
    obj=dict(schema=CONTRACT,checkpoint=version,sourceRow=c['source_row'],gbifID=gb,occurrenceID=c['occurrenceID'],
             catalogNumber=c['catalogNumber'],localityID=c['locality_id'],investigationID=c['investigation_id'],
             parentID=r.get('parentID',''),verbatimLocality=c['verbatim'],atlasTarget='specimen' if c['layer'] else 'collection',
             origin=origin,selection=point(r['point'],r['budget']),scope=r['scope'],interpretedLocality=r['place'],
             parentLocality=r.get('parent',''),aliases=r['aliases'],confidence=r['confidence'],disputed=r['disputed'],
             status=kind,method=r['method'],rationale=r['rationale'],cardNote=r['note'],specimenEvidence=specimen,
             sources=r['links'],widerArea=None,internalDisplay=disp,releaseReview=HOLD,decisionID=decision,
             revision=r['revision'],supersedes=[] if pending_case else ['G/'+ident,'A2/'+gb])
    return obj,stage,outcome,'pending' if pending_case else kind


def subjects(c,d,older):
    if d['typeStatus']:
        yield 'Type'
        if c['g_lat'] is None:
            yield 'Type without G proposal'
    if c['gbifID'] in older:
        yield 'Earlier outside'
    if c['g_release'].startswith('Suppress') and c['g_lat'] is not None:
        yield 'Former map hold with G position'
    if c['revised_scope']=='8,401 review':
        yield '8,401 review'
    if c['atlas_decision']=='prior':
        yield 'Retained without radius'
    if c['jurisdiction_check']=='differ':
        yield 'A2 jurisdiction flag'
    if c['disputed']:
        yield 'A2 disputed'
    if c['identity_check']:
        yield 'Identity flag'
    if c['g_confidence']=='Low':
        yield 'G low confidence'
    yield c['comparison_class']


def row_values(v,old,c,obj,stage,outcome,dispo,r,flags,changes):
    accepted=dispo=='accepted'
    xyz=r['point'] if accepted else ['','','']
    provisional=r['point'][:2] if dispo=='provisional' else ['','']
    ids=', '.join(r['sources'])
    urls=list(dict.fromkeys(t['url'] for t in r['links'] if t['showOnCard']))
    date='' if dispo=='pending' else r['revision'][:10]
    route={'layer':'paleontology'}
    if c['layer']:
        route.update(layer='paleontology-'+c['layer'],record=c['catalogNumber'])
    note=review.join(r['rationale'],obj['specimenEvidence'],r['budget'])
    v.update(zip(EXTRA,[obj['decisionID'],obj['revision'],dispo,c['g_release'],*provisional,c['g_lat'],c['g_lon'],
              c['g_radius_m'],c['a0_lat'],c['a0_lon'],c['atlas_lat'],c['atlas_lon'],c['atlas_radius_m'],
              changes['gMovementM'],changes['atlasMovementM'],c['g_source_ids'],flags,r['next'],r['budget'],r['point'][2] if dispo=='provisional' else ''],strict=True))
    v.update({'Review Outcome':outcome,'Review Stage':stage,'Confidence':r['confidence'],'Geographic Resolution':r['scope'],
              'Interpreted Locality':r['place'],'Google Maps':'','Recommended Latitude':xyz[0],'Recommended Longitude':xyz[1],
              'Recommended Uncertainty (m)':xyz[2],'Coordinate Displacement (m)':'',
              'Collection Atlas':'https://ericlaslo.com/birds/atlas/?'+urlencode(route),
              'Primary Georeferencing Reference':r['primary'],'Additional References':', '.join(
                  t['sourceID'] for t in r['links'] if not t['url'] or t['url']!=r['primary']),
              'Georeferencing Method':r['method'],'Georeferencing Remarks':r['rationale'],'Parent Locality ID':obj['parentID'],
              'Manual Review Required':'Yes','Research Note':r['check'],'Specimen Evidence':obj['specimenEvidence'],
              'Release Review':HOLD,'Review Date':date,'Research Source IDs':ids,
              'Evidence Scope':'Pending' if dispo=='pending' else 'Occurrence' if r['count']==1 else 'Defined series'})
    old.update(locationID=obj['decisionID'] if accepted else '',locality=r['place'] if accepted else '',
               decimalLatitude=xyz[0],decimalLongitude=xyz[1],geodeticDatum='EPSG:4326' if accepted else '',
               coordinateUncertaintyInMeters=xyz[2],georeferencedBy='Museum Georeferencing, internal research' if accepted else '',
               georeferencedDate=date if accepted else '',georeferenceProtocol=r['method'] if accepted else '',
               georeferenceSources=' | '.join(urls) if accepted else '',georeferenceRemarks=note,
               georeferenceVerificationStatus='',locationRemarks=outcome,researchStatus=outcome,
               researchConfidence=r['confidence'],researchResolution=r['scope'],releaseReview=HOLD,
               decisionID=obj['decisionID'],localityID=c['locality_id'])
    return v,old


def decisions(db,work,stack,heads):
    write={}
    for name,head in heads.items():
        write[name]=open_writer(stack,table(name,work),head)
    raw=stack.enter_context((work/RETURN).open('wb'))
    gz=stack.enter_context(gzip.GzipFile(filename='',mode='wb',fileobj=raw,compresslevel=6,mtime=0))
    return write,gz


def assemble(work,db,start,queue,older,oldreg,prevcost,rules,sources,by_id,test):
    version=work.name
    counts=Counter({s:0 for s in STAGES})
    distros=defaultdict(Counter)
    cohorts=defaultdict(Counter)
    gaps=defaultdict(Counter)
    covered=defaultdict(Counter)
    sites,conf,radii,labels,coords={},Counter(),[],set(),set()
    seen=set()
    heads={n:fields(n)+(['decisionID','localityID'] if n==ANALYSIS[1] else EXTRA) for n in ANALYSIS[:2]}
    logged=[*HISTORY,'rawValuesSHA256','decisionID','revision','stage','disposition','ruleFile','priorityFollowup',
            'screenFlags','earlierOutside','G_parentID','G_budget','selectionLat','selectionLon','selectionRadiusM',
            'newBudget','sourceIDs','reason','specimenEvidence','disputedNow','internalDisplay','releaseReview']
    for k in ALTS:
        logged.extend([k+'_lat',k+'_lon',k+'Disposition',k+'MovementM'])
    heads['Change_Log']=logged
    heads['Exceptions']=['source_row','gbifID','occurrenceID','catalogNumber','type_status','verbatim','identity_check',
                        'layer','g_specimen_evidence','specimen_evidence','decisionID','disposition','specimenEvidence',
                        'recordedBy','eventDate','fieldNumber','preparations','formation','member','bed','priorityFollowup']
    details=['comparison_category','identity_disposition','other_occurrence_gbif','screen_depth','additional_evidence',
             'unresolved_identity_action','type_batch_rule']
    heads['Exceptions'].extend(details+['currentEvidence','currentReviewDepth'])
    etypes={x['gbifID']:x for x in csvrows(EVIDENCE/'types/type_review.csv')}
    ident={x['gbifID']:x for x in csvrows(EVIDENCE/'types/identity_review.csv')}
    assert len(etypes)==491 and len(ident)==454
    heads['Change_Log'].extend(['previousCheckpoint','previousDecisionID','previousDisposition','authorityChange'])
    prior=read(work/'previous.json')['checkpoint'] if (work/'previous.json').exists() else ORIGINAL
    last=iter(csvrows(table('Change_Log',assess.OUT/prior))) if prior!=ORIGINAL else None
    with ExitStack() as stack:
        write,gz=decisions(db,work,stack,heads)
        rows=zip(assess.rows(),db.execute('select * from comparison order by source_row'),
                 csvrows(table(ANALYSIS[0])),csvrows(table(ANALYSIS[1])),strict=True)
        for index,(d,c,v,old) in enumerate(rows,2):
            rowhash=compare_raw(index,d,c,v,old)
            gb=c['gbifID']
            assert gb not in seen
            seen.add(gb)
            key=getkey(c)
            job=queue[key]
            rule=by_id.get(gb) or pending(c,job)
            obj,stage,outcome,dispo=assign(c,rule,version)
            flags=screen(c,d,test)
            changes={}
            for k in ALTS:
                state,delta=change(c,rule['point'],k,dispo!='pending')
                changes[k+'Disposition']=state
                changes[k+'MovementM']=delta
                gaps[k][state]+=1
                if delta and delta>=10000:
                    gaps[k]['at least 10 km']+=1
            v,old=row_values(v,old,c,obj,stage,outcome,dispo,rule,flags,changes)
            write[ANALYSIS[0]](v)
            write[ANALYSIS[1]](old)
            record={k:c[k] for k in HISTORY}
            for k in ALTS:
                record.update({k+'_'+axis:c[k+'_'+axis] for axis in ('lat','lon')})
            pt=rule['point']
            lat,lon,radius=pt or (None,)*3
            lid=c['locality_id']
            record.update(changes,rawValuesSHA256=rowhash,decisionID=obj['decisionID'],revision=rule['revision'],
                          stage=stage,disposition=dispo,ruleFile=rule['file'],priorityFollowup=rule['next'],
                          screenFlags=flags,earlierOutside=int(gb in older),G_parentID=oldreg[lid]['Parent ID'],
                          G_budget=prevcost[key]['Extent, components and assumptions'],selectionLat=lat,
                          selectionLon=lon,selectionRadiusM=radius,newBudget=rule['budget'],sourceIDs=', '.join(rule['sources']),
                          reason=rule['rationale'],specimenEvidence=obj['specimenEvidence'],disputedNow=obj['disputed'],
                          internalDisplay=obj['internalDisplay'],releaseReview=HOLD)
            previous=next(last) if last is not None else None
            if previous:
                assert previous['gbifID']==gb and previous['rawValuesSHA256']==rowhash
                assert previous['disposition']=='pending' or dispo!='pending', 'An examined occurrence dropped out'
                amended=any(previous[k]!=review.show(record[k]) for k in ('decisionID','disposition','selectionLat',
                              'selectionLon','selectionRadiusM','reason','newBudget','specimenEvidence','sourceIDs'))
                assert not amended or previous['disposition']=='pending' or rule['revision']>previous['revision'],gb
                if previous['disposition']!='pending' and amended:
                    obj['supersedes'].append(prior+'/'+previous['decisionID'])
            else:
                amended=dispo!='pending'
            gz.write((compact(obj)+'\n').encode())
            record.update(previousCheckpoint=prior,previousDecisionID=previous['decisionID'] if previous else 'G/'+key,
                          previousDisposition=previous['disposition'] if previous else c['g_outcome'],
                          authorityChange='amended' if amended else 'deferred' if dispo=='pending' else 'retained')
            write['Change_Log'](record)
            if d['typeStatus'] or c['identity_check'] or not c['layer']:
                context=etypes.get(gb) or ident[gb]
                assert context['source_value_sha256']==rowhash and context['occurrenceID']==d['occurrenceID'],gb
                record.update({k:context.get(k,'') for k in details})
                record['currentEvidence']=record['sourceIDs']
                record['currentReviewDepth']=('Identity screen only. Geographic review pending.' if dispo=='pending'
                    else 'Individual evidence note and geographic review. Read limitations in specimenEvidence.'
                    if obj['specimenEvidence'] else 'Geographic series. See initial screen and independent evidence limits.')
                write['Exceptions']({k:record[k] if k in record else c[k] if k in c.keys() else d[k] for k in heads['Exceptions']})
            for label in subjects(c,d,older):
                cohorts[label][dispo]+=1
            counts[stage]+=1
            counts['independent research']+=bool(rule['primary'])
            counts['notes']+=bool(obj['specimenEvidence'])
            counts['types mapped']+=bool(d['typeStatus'] and dispo=='accepted')
            counts['mapped release hold']+=0
            counts['disputed reviewed']+=bool(dispo!='pending' and obj['disputed'])
            if dispo!='pending':
                labels.add(c['verbatim'])
            if dispo=='accepted':
                distros['acceptedScope'][rule['scope']]+=1
                radii.append(radius)
                coords.add(tuple(pt))
                conf[rule['confidence']]+=1
                if c['g_lat'] is None:
                    counts['new G']+=1
                elif changes['gDisposition']=='superseded' or radius!=c['g_radius_m']:
                    counts['changed G']+=1
                else:
                    counts['unchanged G']+=1
            for label,value in [('confidence',rule['confidence']),('resolution',rule['scope']),
                                ('outcome',outcome),('disposition',dispo),('actions',obj['internalDisplay']),
                                ('origin',obj['origin']),('layer',c['layer'] or 'excluded')]:
                distros[label][value or 'Unassessed']+=1
            covered[key][dispo]+=1
            site=sites.setdefault(obj['decisionID'],dict(c=c,r=rule,stage=stage,outcome=outcome,dispo=dispo,
                                  n=0,types=0,members=[],flags=set(),values=defaultdict(set),priority=4))
            site['n']+=1
            site['members'].append(gb)
            site['types']+=bool(d['typeStatus'])
            site['priority']=min(site['priority'],c['priority'])
            site['flags'].update(flags.split(' | ') if flags else [])
            for k in ('recordedBy','formation','fieldNumber','eventDate','member','bed'):
                if d[k]:
                    site['values'][k].add(d[k])
            if index%20000==0:
                print('Compared',index-1,flush=True)
    assert last is None or next(last,None) is None
    assert len(seen)==TOTAL and by_id.keys()<=seen and covered.keys()==queue.keys()
    for k in queue:
        assert covered[k].total()==queue[k]['specimens']
    assert [cohorts[k].total() for k in ('Type','Type without G proposal','Former map hold with G position',
           'Earlier outside','8,401 review','Retained without radius','different','excluded')]==[491,27,34074,25179,8401,4301,2829,25]
    other=case_tables(work,db,sites,oldreg,queue,covered,sources,test)
    # A missing Counter key reads as zero but disappears on JSON export.
    counts.setdefault(STAGES[2],0)
    distros['disposition'].setdefault('pending',0)
    assert counts[STAGES[2]]==distros['disposition']['pending']==TOTAL-len(by_id)
    m=dict(reconciliation=version,total=TOTAL,geographicallyReviewed=TOTAL-counts[STAGES[2]],counts=counts,
           dispositions=distros['disposition'],distributions=distros,proposedConfidence=conf,cohorts=cohorts,movements=gaps,
           minimumRadiusM=min(radii),maximumRadiusM=max(radii),medianRadiusM=statistics.median(radii),
           thresholds={str(a):sum(x<=a for x in radii) for a in [25,100,500,1000,5000,10000]},registryRows=len(sites),
           investigatedLabels=len(labels),registryStatuses=Counter(t['stage'] for t in sites.values()),mappedAreas=len(coords),
           multipleChildren=sum(len(v)>1 for v in covered.values()),sources=len(sources),exportedOccurrences=len(radii),
           externalMapLinks=0,reviewBatches=len(rules),**other)
    m['previousCheckpoint']=prior
    dump(work/'statistics.json',m)
    dump(work/'dependencies.json',start)
    print('Assembled',counts,dict(m['dispositions']),flush=True)

@lru_cache(maxsize=None)
def circle(lat,lon,radius):
    # True geodesic vertices. Interpolation between vertices is only for drawing.
    ring=[]
    for angle in range(0,360,2):
        p=Geodesic.WGS84.Direct(lat,lon,-angle,radius)
        ring.append([round(p['lon2'],9),round(p['lat2'],9)])
    ring.append(ring[0])
    assert all(abs(a[0]-b[0])<180 for a,b in itertools.pairwise(ring))
    return [ring]


def source_tables(work,db,sources):
    items=[]
    by_url=defaultdict(list)
    for k,s in sorted(sources.items()):
        items.append([k,s['title'],s.get('author',''),s.get('year',''),s['url'],'',s['locator'],
                      s['supports'],s['origin'],s['rights'],s.get('accessed',DATE),s['showOnCard'],s.get('examinedSHA256','')])
        if s['url']:
            by_url[s['url']].append(k)
    save(table(ANALYSIS[3],work),fields(ANALYSIS[3])+['Show on card','Examined SHA-256'],items)
    links=db.execute('select * from atlas_source_crosswalk order by phase, card_id, sequence')
    save(table('Source_Crosswalk',work),[c[0] for c in links.description]+['newIDsExactURL'],
         ([*row,', '.join(by_url[row['url']])] for row in links))
    g=db.execute('select * from g_sources order by 1')
    save(table('Original_Sources',work),fields(ANALYSIS[3])+['newIDsExactURL'],
         ([*row,', '.join(by_url[row['Source URL']])] for row in g))


def case_tables(work,db,sites,oldreg,queue,covered,sources,test):
    source_tables(work,db,sources)
    reg,assoc,cost,priority,check,cross=[],[],[],[],[],[]
    points,rings=[],[]
    split=Counter(getkey(x['c']) for x in sites.values())
    used=set()
    pending_keys=Counter()
    for decision,item in sorted(sites.items()):
        c,r=item['c'],item['r']
        st=item['stage']
        key=getkey(c)
        lid,iid=c['locality_id'],c['investigation_id']
        old=oldreg[lid]
        links=r['links']
        ids=', '.join(r['sources'])
        n=item['n']
        nt=item['types']
        scope='CM '+c['catalogNumber'] if n==1 else str(n)+' occurrences'
        accepted=item['dispo']=='accepted'
        lat,lon,rad=r['point'] if accepted else ('','','')
        extra=[decision,r['revision']]
        place=r['place']
        verbatim=c['verbatim']
        ctx=item['values']
        context=' • '.join(f'{k} ({len(v)}) '+', '.join(sorted(v)[:4])+(' …' if len(v)>4 else '')
                          for k,v in sorted(ctx.items()))
        flags=' | '.join(sorted(item['flags']))
        if item['dispo']=='pending':
            pending_keys[key]+=n
        cross.append([key,lid,iid,old['Parent ID'],old['Parent locality'],decision,r['id'],r['file'],n,nt,st,item['dispo'],
                      split[key],item['members'][0],hashlib.sha256(compact(sorted(item['members'])).encode()).hexdigest(),
                      r['check'],r['next'],flags,place,verbatim])
        reg.append([lid,r.get('parentID',''),place,' | '.join(r['aliases']),verbatim,old['Source geography'],r['scope'],
                    n,nt,lat,lon,rad,r['confidence'],st,'',r['primary'],ids,r['method'],r['check'],r['budget'],
                    r['rationale'],context,iid,r.get('parent',''),old['Search key'],len(ctx['formation']),
                    len(ctx['recordedBy']),len(ctx['fieldNumber']),'Internal only' if accepted else item['dispo'],
                    item['outcome'],*extra])
        cost.append([lid,iid,verbatim,n,r['method'],r['budget'],rad,ids,r['confidence'],item['outcome'],scope,lat,lon,*extra])
        for s in links:
            used.add(s['sourceID'])
            assoc.append([lid,iid,s['sourceID'],n,scope,verbatim,s['supports'],r['rationale'],s['locator'],r['id'],*extra])
        priority.append([item['priority'],lid,n,nt,verbatim,item['outcome'],
                         review.join(r['rationale'],flags),r['next'],c['catalogNumber'],old['Source geography'],
                         context,ids,st,*extra,iid,c['gbifID'],c['source_row']])
        if r['point']:
            y,x,radius=r['point']
            country,state,county=test(y,x)
            check.append([decision,verbatim,old['Source geography'],country,state,county,y,x,radius,n,nt,
                          item['dispo'],r['check']])
            if accepted:
                props=dict(decisionID=decision,localityID=lid,investigationID=iid,place=place,verbatim=verbatim,
                           radiusM=rad,recordCount=n,typeCount=nt,scope=r['scope'],confidence=r['confidence'],
                           disputed=r['disputed'],release=HOLD,sourceIDs=r['sources'])
                base=dict(type='Feature',id=decision,properties=props)
                points.append(dict(**base,geometry=dict(type='Point',coordinates=[lon,lat])))
                rings.append(dict(**base,geometry=dict(type='Polygon',coordinates=circle(lat,lon,rad))))
    assert used<=sources.keys()
    for name,rows in [('Georeferences',points),('Uncertainty_Circles',rings)]:
        put(work/(COL+'_'+name+'.geojson'),compact(dict(type='FeatureCollection',features=rows))+'\n')
    for i,rows,ext in [(2,reg,OTHER),(4,assoc,OTHER),(5,cost,OTHER),
                       (6,sorted(priority,key=lambda t:(t[12]!=STAGES[2],t[0],-t[3],-t[2],t[1],t[13])),
                        OTHER+['Investigation ID','Example gbifID','Source Row'])]:
        cols=fields(ANALYSIS[i])+ext
        assert all(len(x)==len(cols) for x in rows)
        save(table(ANALYSIS[i],work),cols,rows)
    save(table('Spatial_Checks',work),['decisionID','verbatim','priorGeography','country','state','county','latitude',
         'longitude','radiusM','records','types','status','independentCheck'],check)
    save(table('Decision_Crosswalk',work),['pair','localityID','investigationID','previousParentID','previousParent',
         'decisionID','rule','file','members','types','stage','disposition','decisionsForPair','firstGBIF',
         'membershipSHA256','controlCheck','nextEvidence','screenFlags','interpreted','verbatim'],cross)
    names=['accepted','provisional','unresolved','pending']
    order=sorted(queue,key=lambda k:(not pending_keys[k],queue[k]['priority'],-queue[k]['different'],
                                     -queue[k]['types'],-queue[k]['earlier_outside'],-queue[k]['specimens'],k))
    save(table('Pair_Queue',work),['pair',*names,'decisions',*next(iter(queue.values())).keys()],
         ([k,*[covered[k][s] for s in names],split[k],*queue[k]] for k in order))
    return dict(finishedPairs=len(queue)-len(pending_keys),partialPairs=sum(n<covered[k].total() for k,n in pending_keys.items()),
                pendingPairs=len(pending_keys),splitPairs=sum(n>1 for n in split.values()),usedSources=len(used),
                featureCount=len(points),decisionStages=Counter(x['dispo'] for x in sites.values()))

def dictionary(m):
    return [
        ['Topic','Field or term','Interpretation and use'],
        ['Scope',m['reconciliation'],'Internal research checkpoint. Use Review Stage and Disposition before using a position. The occurrence table includes the full source.'],
        ['Keys','Source Row','CSV record number counting the header as row 1. Match gbifID, occurrenceID and the literal catalogue string. Keep the original locality as a check.'],
        ['Source','Original Data','All 231 fields are preserved. Plain integer catalogues sort as numbers. Suffixes, leading zeros, text dates and original numeric strings remain literal in the source sheet.'],
        ['Navigation','Working sheets','Complete dates sort as Excel dates when representable. Partial dates remain text. Select long cells to read the entire value in the formula bar.'],
        ['Navigation','Decision ID','Use this field across sheets. One earlier locality and investigation pair can now have several groups. The amendment log lists every occurrence.'],
        ['Review','Accepted at stated scale','Evidence supports a WGS 84 estimate and a positive conditional radius at the stated resolution. A region or shared centre does not imply one excavation site.'],
        ['Review','Awaiting review','Compared with both audits. Evidence has not yet been adjudicated. The previous candidates remain available at right. See the priority sheet.'],
        ['Review','Provisional position','Kept separately from recommendations. A missing radius means unbounded point uncertainty. No radius is borrowed from a nearby area.'],
        ['Review','Reviewed without position','The evidence was examined and remains insufficient or contradictory. Read the reason and the next requested evidence.'],
        ['Evidence','G, A0 and A2','G is the original independent proposal. A0 and A2 are the earlier and later Atlas displays. The amendment log also preserves base and intermediate A1 keys.'],
        ['Evidence','Sources and alternatives','Research Sources describes the present evidence. Follow the stable source IDs and the phase and card index into the archived comparison for all previous interpretations. Shared material counts once.'],
        ['Evidence','Identity Check','Retains duplicate numbers, spacing differences and discrepancies against the occurrence suffix. No name, date or status was corrected in the source.'],
        ['Evidence','Confidence','High, Moderate and Low describe support for the named geographic interpretation. They cannot imply metre precision. A supplied grid may remain unverified even with strong locality evidence.'],
        ['Spatial','Radius and position budget','The radius is a horizontal bound in metres under the stated assumptions. It includes the feature extent and reconstruction allowances. These are not statistical confidence intervals.'],
        ['Spatial','Change from G or A2','Geodesic metres from the earlier centre to the selected position, including provisional positions. Blank indicates an absent comparison. A zero means the centre was retained.'],
        ['Spatial','Internal mapping','Only accepted groups enter GeoJSON. The files use longitude followed by latitude. Provisional and unresolved records have no recommendation. External map links are left empty.'],
        ['Spatial','Screen flags','Computed tests for earlier positions, offsets and historic gaps direct further reading. Coarse boundaries and missing coverage can trigger flags.'],
        ['Atlas','Eligibility','An individual link uses the supplied layer and URL-encoded catalogue string. Excluded occurrences link to the collection. Display choices and public release are separate decisions.'],
        ['Priority','Next evidence','Pending groups come first, ordered by intake priority, types and size. Reviewed groups follow with further evidence needs. See the pair queue for original ranks.'],
        ['Release','Internal use only','Keep the intake, source, case files, evidence and dated products together. Former release classifications are historical. No institutional approval, web import or publication is implied.'],
    ]


def format_template(path):
    """Set print defaults and check the Artifact Tool export before streaming rows."""
    from stream import N, xml, et, zipfile
    temp=path.with_suffix('.xlsx.part')
    sheets=0
    with zipfile.ZipFile(path) as source, zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as out:
        for name in source.namelist():
            data=source.read(name)
            if name=='xl/styles.xml':
                root=et.fromstring(data)
                fonts=root.find(N('fonts'))
                fonts[0].find(N('name')).set('val','Helvetica Neue')
                assert all(f.find(N('name')).get('val')=='Helvetica Neue' for f in fonts)
                data=xml(root)
            elif re.fullmatch(r'xl/worksheets/sheet[1-9]\.xml',name):
                sheets+=1
                root=et.fromstring(data)
                summary=name.endswith('/sheet1.xml')
                assert not root.xpath('//*[@t="e"]')
                formulas=root.findall('.//'+N('f'))
                assert len(formulas)==(30 if summary else 0)
                assert all('#REF!' not in f.text and math.isfinite(float(f.getparent().findtext(N('v')))) for f in formulas)
                if summary:
                    assert root.find('.//'+N('sheetView')).get('showGridLines')=='0'
                    et.SubElement(root.find(N('sheetPr')),N('pageSetUpPr'),fitToPage='1')
                else:
                    assert root.find('.//'+N('pane')).get('state')=='frozen'
                margin=root.find(N('pageMargins'))
                for side in ('left','right','top','bottom'):
                    margin.set(side,'0.25')
                setup=root.find(N('pageSetup'))
                if setup is None:
                    setup=et.Element(N('pageSetup'))
                    root.insert(root.index(margin)+1,setup)
                setup.set('orientation','landscape')
                if summary:
                    setup.set('fitToWidth','1')
                    setup.set('fitToHeight','0')
                data=xml(root)
            out.writestr(name,data)
    assert sheets==9
    temp.replace(path)


def workbook(version,tools,prepare=False,preview=False):
    import layout, stream, verify
    work=guard(version)
    w=SCRATCH
    review.OUT=work
    stream.RES=layout.RES=w
    m=read(work/'statistics.json')
    assert m['reconciliation']==version
    groups=Counter(m['distributions']['acceptedScope']).most_common()
    assert sum(x[1] for x in groups)==m['exportedOccurrences']
    summary=dict(groups[:10])
    if len(groups)>10:
        summary['Other accepted scopes']=sum(x[1] for x in groups[10:])
    m['resolutionSummary']=summary
    m['fullyReviewed']=m['geographicallyReviewed']  # original workbook template key
    dump(w/'progress_manifest.json',m)
    shutil.copyfile(BASE/'assessment.json',w/'assessment.json')
    if prepare or not (w/'source_rows.xml').is_file():
        stream.prepare_raw(w)
    layout.dictionary=dictionary
    layout.widths[1]+=[43,14,15,24,16,16,15,15,14,15,15,15,15,14,16,16,21,30,46,48,16]
    layout.widths[2]+=[43,14]
    layout.widths[3]+=[14,26]
    for j in (4,5,6):
        layout.widths[j]+=[43,14]
    layout.widths[6]+=[20,18,12]
    layout.widths[3][0]=19
    layout.widths[4][2]=19
    layout.widths[4][9]=21
    layout.widths[1][3]=26
    layout.number[1]+=list(range(64,76))+[80]
    layout.degrees[1]+=[64,65,66,67,69,70,71,72]
    layout.number[6]+=[18]
    layout.header_heights.update({2:38,3:38,4:38,5:38,6:38})
    layout.prep(w)
    shutil.copyfile(ROOT/'scripts/workbook.mjs',w/'workbook.mjs')
    subprocess.run(['node',str(w/'workbook.mjs')],check=True)
    if tools is None:
        format_template(w/'format.xlsx')
    else:
        subprocess.run(['pwsh','-NoProfile','-File','scripts/format.ps1','-Scratch',str(w),
                        '-Tools',str(tools),'-Python',sys.executable],check=True)
    if preview:
        return
    stream.assemble(w)
    results=verify.excel(w,w/'review.xlsx')
    target=table(ANALYSIS[0],work).with_suffix('.xlsx')
    shutil.copyfile(w/'review.xlsx',target)
    assert sha(target)==sha(w/'review.xlsx')
    dump(work/'workbook-check.json',dict(checkpoint=version,sha256=sha(target),result=results,
         tables={t:sha(table(t,work)) for t in ANALYSIS},statistics=sha(work/'statistics.json'),rawSHA256=sha(assess.F)))
    print('Verified workbook',target.stat().st_size,flush=True)

def followup_examples(work,limit=8):
    # Preserve the priority ordering within each stage. Keep unresolved
    # cases visible after every occurrence has had its geographic review.
    queue=list(csvrows(table(ANALYSIS[6],work)))
    for stage in (STAGES[2],STAGES[1]):
        examples=[row for row in queue if row['Review stage']==stage]
        if examples:
            return examples[:limit]
    return []


def report(work,qa,book):
    m=read(work/'statistics.json')
    v=work.name
    counts=m['counts']
    disposition=m['dispositions']
    outcomes=['accepted','provisional','unresolved','pending']
    out=[]
    def para(line):
        out.append(line+'\n')
    def tab(head,body):
        def cell(x):
            return (f'{x:,}' if type(x) in (int,float) else str(x)).replace('|',r'\|').replace('\n',' ')
        def row(ts):
            assert len(ts)==len(head)
            out.append('| '+' | '.join(map(cell,ts))+' |')
        row(head)
        row(['---']*len(head))
        for ls in body:
            row(ls)
        out.append('')
    def stages(d):
        return [d.get(k,0) for k in outcomes]
    para('# CM Vertebrate Paleontology geographic decisions')
    coverage='Geographic review in progress' if m['pendingPairs'] else 'Geographic review complete at recorded scales'
    remaining=(f'{disposition["pending"]:,} still need geographic review. ' if m['pendingPairs'] else
               'Every occurrence has been assessed. Provisional and unresolved decisions still require evidence. ')
    para(f'**Internal research · {v} · {coverage} · Import disabled**')
    para(f'This amendment to {m["previousCheckpoint"]} covers all {TOTAL:,} occurrences and all 3,758 original locality and investigation pairs. '
         f'{m["geographicallyReviewed"]:,} occurrences have an evidence-based geographic disposition. '
         +remaining+'A record may be supported only at the scale of a district. '
         'Geographic review of a defined series does not establish individual field positions, taxonomic identity or institutional verification.')
    tab(['Unit','Accepted','Provisional','Unresolved','Pending'],
        [['Occurrences',*stages(disposition)],['Decision groups within pairs',*stages(m['decisionStages'])]])
    open_pairs=(f'{m["pendingPairs"]:,} pairs have open rows including {m["partialPairs"]:,} partly examined pairs. '
                if m['pendingPairs'] else '')
    para(f'{m["finishedPairs"]:,} pairs have a disposition for every occurrence. '+open_pairs+
         f'{m["splitPairs"]:,} pairs have multiple decisions. '
         f'The {m["reviewBatches"]:,} saved rules can encompass multiple pairs. Splits include explicit specimen exceptions. '
         f'{counts["disputed reviewed"]:,} examined occurrences retain a dispute. Disputes can concern provenance, time or locality and can coexist with a defensible containing area.')
    para('Accepted estimates alone enter the recommendation columns and the internal GeoJSON files. Provisional estimates have separate columns. '
         'A missing radius is unknown. An unresolved review records why the evidence fails. Pending rows have no chosen interpretation. '
         'No earlier self-imposed map hold was used to discard evidence. Release, access and institutional review remain separate.')
    para('## Scope of comparison')
    para('The following sets overlap. G denotes the original independent investigation. A0, A1 and A2 are the transferred Atlas stages. '
         'The eight-thousand-record follow-up and the last revision are subsets. Matching G and A2 values often reflect a copied decision. Each underlying source counts once.')
    tab(['Intake set','Total','Accepted','Provisional','Unresolved','Pending'],
        [[k,sum(d.values()),*stages(d)] for k,d in sorted(m['cohorts'].items())])
    para('All 491 type flags and 454 identity flags received row and context checks. Exceptions retains both earlier evidence fields, '
         'the initial depth of the identity screen, specific new citations and the geographic disposition. Some rows have only group evidence. '
         'Review of the original descriptions remains open wherever a number, counterpart, designation or lot lacks primary verification. '
         'All 26 records for the 13 repeated catalogue strings remain in research. Only GBIF 1271968507 among them has a specimen route. '
         'Its namesake 1271929670 and 24 other occurrences retain collection-only routes.')
    para('## Revisions and rejected alternatives')
    para(f'Of the accepted rows, {counts["new G"]:,} add an estimate where G had none, {counts["changed G"]:,} change the centre or radius, '
         f'and {counts["unchanged G"]:,} retain both. The detailed Change Log lists the former centre, movement, disposition and new decision for each candidate. '
         'A superseded centre was rejected at this scale. Where the decision is provisional, a preference remains open to revision. '
         'A candidate without a selection was set aside for insufficient evidence. Missing candidates have no distance. Large movements are a subset of replacements.')
    labels=dict(base='Atlas base',a0='A0',g='G',a1='A1',atlas='A2')
    tab(['Earlier value','Same centre','Superseded','At least 10 km','No selection','Review pending','Candidate absent'],
        [[labels[k],*[d.get(t,0) for t in ('same centre','superseded','at least 10 km','not selected','pending','absent')]]
         for k,d in m['movements'].items()])
    para('Movement is the WGS 84 geodesic from a historical centre to the current accepted or provisional position. '
         'Differences below one millimetre count as a retained centre. A shift away from a state or country marker is not evidence of a past collecting error.')
    moves=defaultdict(lambda:[0,0,'',''])
    for t in csvrows(table('Change_Log',work)):
        for k in ('g','a0','atlas'):
            gap=float(t[k+'MovementM'] or 0)
            if gap<10000:
                continue
            record=moves[k,t['decisionID']]
            record[0]+=1
            if gap>record[1]:
                record[1:]=[gap,t['gbifID'],t['verbatim']]
    para('### Largest movements and series')
    para('For each comparison the table includes up to three groups with the largest displacement and three with the most affected records. The example occurrence has the largest displacement in its group.')
    selected={}
    for k in ('g','a0','atlas'):
        rows=[(key,vv) for key,vv in moves.items() if key[0]==k]
        for j in (1,0):
            selected.update(sorted(rows,key=lambda r:-r[1][j])[:3])
    tab(['From','Decision','Original locality','Rows ≥10 km','Max km','Example GBIF'],
        [[labels[k],decision,t,n,round(g/1000,2),gb] for (k,decision),(n,g,gb,t) in selected.items()])
    note=BASE/'reconciliation'/(v+'.md')
    if note.exists():
        para(note.read_text(encoding='utf-8-sig').strip())
    para('## Accepted resolution and uncertainty')
    para(f'Radii range from {m["minimumRadiusM"]:,} to {m["maximumRadiusM"]:,} m with a record-weighted median of {m["medianRadiusM"]:,} m. '
         'Uncertainty Analysis gives the assumptions and components. These are conditional bounds for the supported feature. A precise digital transformation cannot establish an unrecorded quarry or entrance. '
         'Confidence refers to identity at the stated geographic scale.')
    tab(['Confidence','Accepted occurrences'],sorted(m['proposedConfidence'].items()))
    tab(['Maximum radius (m)','Cumulative occurrences'],[[int(k),n] for k,n in m['thresholds'].items()])
    tab(['Scope','Accepted occurrences'],Counter(m['distributions']['acceptedScope']).most_common())
    para('## Next research')
    para('Begin with the following open groups from Unresolved and Priority Review. Check the other members by decision ID. '
         'Pair Queue preserves the earlier ranks, individual outcome counts and largest gaps. Also revisit provisional, disputed and unresolved results as new evidence becomes available.')
    tab(['Decision','Example GBIF','Catalogue','Locality','Rows','Types','Next step'],
        [[t[k] for k in ('Decision ID','Example gbifID','Example catalogue','Verbatim locality','Records','Types','Next research step')] for t in followup_examples(work)])
    para('## Reproducibility and limits')
    para('Use the source row (header is 1), gbifID, occurrenceID, catalogue string, verbatim locality and the original pair together. '
         'The Decision Crosswalk gives exact membership digests, old parents, new rule, checks and follow-up. Read the full source register for the '
         'ordered claims, original titles, links, rights and dates. Author and publication year are often in the title. '
         'Original Sources and Source Crosswalk identify reused URLs. URL equality is a finding aid only. Use phase, card ID and source ordinal to retrieve original notes and links from the immutable SQLite intake. '
         'Record hashes cover the ordered field values, including blanks. The raw byte hash also protects encoding and line endings.')
    para(f'Validated {qa["rows"]:,} joined rows, {qa["pairs"]:,} pairs, {qa["exceptions"]:,} exceptional rows, '
         f'{qa["decisionGroups"]:,} groups and {qa["mappedGroups"]:,} mapped groups. Multiple groups can share the same centre. '
         f'WGS 84 circle extent [west, south, east, north] is {compact([round(t,5) for t in qa["mappedExtentWGS84"]])}. '
         f'The maximum radial error at sampled vertices is {qa["maxVertexErrorM"]:.6f} m. Polygon edges approximate a circle at two-degree intervals. '
         'Spatial Checks lists present-day boundary overlays. Shorelines, unrepresented jurisdictions and historical boundaries require manual interpretation.')
    para(f'Workbook checks matched {book["result"]["populatedCells"]:,} nonempty table cells including headers against the source and scientific tables. '
         'The summary formula caches, native links, chart structure and worksheet XML were tested. Desktop Excel and all external links were not tested end to end. '
         'These checks do not establish the accuracy of published sources.')
    para('## Later Atlas use')
    tab(['Intended internal action','Occurrences'],sorted(qa['actions'].items()))
    para('The scientific layers contain only accepted estimates. The proposed internal Atlas actions also preserve eligible provisional interpretations. '
         'Read status, origin, evidence and radius before using a selection. An unmapped record must suppress any existing marker, directions and searchable coordinates. '
         'The existing Atlas fallback cannot accomplish this with a null override. The 25 exclusions stay in research without a specimen card.')
    para(f'Read research/atlas_exports/current.json in the project root and verify the manifest SHA-256. For this checkpoint the manifest is '
         f'research/atlas_exports/{v}/manifest.json and the adjacent return is {RETURN}. The dated scientific directory is {rel(assess.OUT/v)}. '
         'Use RECONCILIATION.md and the immutable instructions in '+rel(INTAKE/'ATLAS_WEB.md')+'.')
    if m['pendingPairs']:
        para('The v1 schema uses unresolved with method Awaiting review and an OPEN/ ID for pending cases.')
    para('Import is disabled. The former Atlas loader cannot interpret this return directly. '
         'Any later adapter must reconfirm flags from the paired source files and verify the final stored and indexed coordinates. '
         'No release or web change is authorized.')
    path=work/(COL+'_Research_Report.md')
    put(path,'\n'.join(out))
    return path

def original_inputs():
    manifest=read(INTAKE/'manifest.json')
    paths=read(INTAKE/'input-hashes.json')
    paths.update(manifest['caseFiles'])
    for item in manifest['files']:
        paths[rel(INTAKE/item['path'])]=item['sha256']
    for file in [INTAKE/'manifest.json',BASE/'output_manifest.csv',BASE/'evidence_inventory.csv',
                 BASE/'assessment.json',BASE/'verification.json']:
        paths[rel(file)]=sha(file)
    for item in csvrows(BASE/'output_manifest.csv'):
        paths[rel(assess.OUT/item['file'])]=item['sha256']
    for item in csvrows(BASE/'evidence_inventory.csv'):
        paths[rel(ROOT/item['relativePath'])]=item['sha256']
    for name,h in paths.items():
        p=ROOT/name
        assert p.resolve().is_relative_to(ROOT) and sha(p)==h,name
    return paths


def seal(version):
    from check_reconciliation import current
    work=guard(version)
    root=EXPORTS/version
    output=assess.OUT/version
    previous=EXPORTS/'current.json'
    assert not root.exists() and not output.exists(), 'A sealed directory may never be reused'
    m=read(work/'statistics.json')
    qa=read(work/'validation.json')
    book=read(work/'workbook-check.json')
    dependencies=read(work/'dependencies.json')
    progress=read(BASE/'progress_manifest.json')
    assert versions_match(version,m,qa,book) and dependencies==snapshot(), 'Stage and verify the current rules'
    assert previous.exists()==(work/'previous.json').exists()==('reconciliation' in progress)
    if previous.exists():
        assert current()==m['previousCheckpoint'] and sha(work/'previous.json')==sha(previous)
    else:
        assert m['previousCheckpoint']==ORIGINAL
    assert qa['rows']==TOTAL and qa['pairs']==3758 and qa['dispositions']==m['dispositions']
    assert sha(work/RETURN)==qa['returnSHA256']
    assert qa['rawSHA256']==book['rawSHA256']==assess.HASH
    assert qa['schemaSHA256']==sha(INTAKE/'atlas-return.schema.json')
    inventory={p.name:sha(p) for p in work.iterdir() if p.suffix in ('.csv','.geojson') or p.name=='statistics.json'}
    assert inventory==qa['scientific'] and book['statistics']==inventory['statistics.json']
    assert all(book['tables'][n]==inventory[table(n).name] for n in ANALYSIS)
    spreadsheet=table(ANALYSIS[0],work).with_suffix('.xlsx')
    assert book['sha256']==sha(spreadsheet)
    assert book['result']['tables']['Original Data']['records']==TOTAL
    assert book['result']['tables']['Original Data']['columns']==231
    checks=original_inputs()
    script_names=('assess.py','review.py','admin.py','measure.py','reconcile.py','check_reconciliation.py',
                  'check_workspace.py','check_delivery.py','layout.py','stream.py','verify.py','workbook.mjs','format.ps1')
    frozen=dependencies.copy()
    for p in [*[ROOT/'scripts'/s for s in script_names],ROOT/'RECONCILIATION.md',ROOT/'METHODOLOGY.md',
              ROOT/'requirements.txt',ROOT/'README.md',ROOT/'AGENTS.md',ROOT/'CONTRIBUTING.md',
              ROOT/'HANDOFF.md',BASE/'progress_manifest.json',BASE/'reconciliation'/(version+'.md')]:
        if p.is_file():
            frozen[rel(p)]=sha(p)
    article=report(work,qa,book)
    refs={t['Source ID']:t['Source URL'] for t in csvrows(table('Research_Sources',work))}
    for key,link in re.findall(r'\[([A-Z0-9-]+)\]\(([^)]+)\)',article.read_text(encoding='utf8')):
        assert refs[key].split('#')[0]==link.split('#')[0],key
    for other in (article,spreadsheet,work/'validation.json',work/'workbook-check.json'):
        inventory[other.name]=sha(other)
    assert dependencies==snapshot()
    paths=sorted(k for k in dependencies if k.startswith(rel(BATCHES)+'/'))
    assert paths
    cases={k:dependencies[k] for k in paths}
    manifest=dict(checkpoint=version,schema=CONTRACT,datasetKey=DATASET,generated=version[:10],rows=TOTAL,
                  reviewBatches=len(cases),rules=m['reviewBatches'],decisionGroups=qa['decisionGroups'],
                  acceptedScopes=m['distributions']['acceptedScope'],disputedReviewed=m['counts']['disputed reviewed'],
                  occurrencesByLayer=m['distributions']['layer'],reviewedOccurrences=m['geographicallyReviewed'],
                  rawSHA256=assess.HASH,reviewSHA256=inventory[table(ANALYSIS[0]).name],
                  previousCheckpoint=m['previousCheckpoint'],returnFile=RETURN,returnSHA256=qa['returnSHA256'],
                  products=inventory,caseFiles=cases,inputs=checks,snapshotFiles={'inputs/'+k:v for k,v in frozen.items()},
                  dispositions=m['dispositions'],internalDisplay=qa['actions'],pairs=qa['pairs'],types=qa['types'],
                  completedPairs=m['finishedPairs'],pendingPairs=m['pendingPairs'],partiallyReviewedPairs=m['partialPairs'],
                  scientificDirectory=rel(output),internalOnly=True,importReady=False,
                  reason='Internal research. A separately validated Atlas adapter and authorization are required.',
                  basePaleontology='e364f6744590ec3adeceafa938a9e188d46e856064ef4bb446409b78a7dff4a8',
                  transferredLedgerSHA256='78be7a520bbf2be13b9f46f91d4725bb680d3bc64ce6996f77c7690f043d523a')
    def copy_checked(p,t,h):
        assert p.resolve().is_relative_to(ROOT) and t.resolve().is_relative_to(ROOT)
        t.parent.mkdir(exist_ok=True,parents=True)
        assert not t.exists()
        shutil.copyfile(p,t)
        assert sha(t)==h,t
    # Copy and verify in holding directories. Readers follow the pointer only.
    before=work/'export-stage'
    products=work/'product-stage'
    for t in (before,products):
        t.mkdir()
    if previous.exists():
        manifest['previousPointerSHA256']=sha(work/'previous.json')
        copy_checked(work/'previous.json',before/'previous.json',manifest['previousPointerSHA256'])
    for k,h in frozen.items():
        copy_checked(ROOT/k,before/'inputs'/k,h)
    for name,h in inventory.items():
        copy_checked(work/name,products/name,h)
    copy_checked(work/RETURN,before/RETURN,qa['returnSHA256'])
    dump(before/'manifest.json',manifest)
    pointer=dict(checkpoint=version,manifest=rel(root/'manifest.json'),sha256=sha(before/'manifest.json'),importReady=False)
    progress['reconciliation']=dict(**pointer,dispositions=m['dispositions'],previousCheckpoint=m['previousCheckpoint'],
        report=rel(output/article.name),workbook=rel(output/spreadsheet.name),returnPath=rel(root/RETURN),
        scientificDirectory=rel(output),amendmentLog=rel(table('Change_Log',output)),verifiedRows=TOTAL,
        pairs=qa['pairs'],completedPairs=m['finishedPairs'],pendingPairs=m['pendingPairs'],typeRows=m['cohorts']['Type'],
        quality='Source, existing interpretations, schema, evidence joins, routes, geometry, workbook and product hashes checked. '
                +('Geographic work continues.' if m['pendingPairs'] else 'Geographic dispositions complete at recorded scales. Primary source follow-up remains open.'))
    next_rows=followup_examples(work,5)
    handoff=ROOT/'HANDOFF.md'
    prev=handoff.read_text(encoding='utf-8-sig')
    message=[f'# Current CM Vertebrate Paleontology reconciliation · {version}','',
        ('**Internal research in progress. Import disabled.** ' if m['pendingPairs'] else
         '**Geographic review complete at recorded scales. Import disabled.** ') +
        'Earlier handoffs below describe previous revisions and the independent baseline. '
        'Keep its original products, the comparison intake and all frozen versions unchanged. The agreement to compare transferred work is documented in AGENTS.md.','',
        f'All {TOTAL:,} rows checked. Geographic dispositions are '+', '.join(f'{v:,} {k}' for k,v in sorted(m['dispositions'].items()))+'. '
        f'{m["finishedPairs"]:,} pairs have no pending rows. {m["pendingPairs"]:,} need more work including {m["partialPairs"]:,} with partial membership.','',
        '1. Confirm the Git root. Run python -B scripts/check_workspace.py --checkpoint and the intake checker. Verify research/atlas_exports/current.json before work. '
        'Read RECONCILIATION.md and the transferred NEXT_PROMPT.md. The top-level progress counts refer to the baseline. Use the reconciliation member for the successor.',
        '2. Read '+rel(output/article.name)+' and the dated Change Log, Exceptions, Pair Queue and Unresolved and Priority Review tables. '
        'Reopen evidence for pending, disputed, provisional and unresolved cases. Identity screening alone is insufficient to verify holotypes.',
        '3. Work from all live rules under research/locality_investigations/reconciliation after comparing them with the archived inputs. '
        'Do not assign the other members of a pair from a one-row exception. Record every amendment under a later revision.','',
        '## Next open groups' if m['pendingPairs'] else '## Evidence to follow up after geographic review','']
    for row in next_rows:
        message.append(f'- {row["Decision ID"]}, GBIF {row["Example gbifID"]}, {row["Verbatim locality"]}, {row["Records"]} rows, {row["Types"]} type rows. {row["Next research step"]}')
    message+=['','## Earlier checkpoint preserved below','','---','',prev]
    assert dependencies==snapshot() and all(sha(ROOT/k)==h for k,h in frozen.items())
    assert (not previous.exists() if m['previousCheckpoint']==ORIGINAL else sha(previous)==manifest['previousPointerSHA256'])
    EXPORTS.mkdir(exist_ok=True)
    assert not output.exists() and not root.exists()
    products.rename(output)
    before.rename(root)
    assert sha(root/'manifest.json')==pointer['sha256']
    put(handoff,'\n'.join(message))
    dump(BASE/'progress_manifest.json',progress)
    dump(previous,pointer)
    assert current()==version
    print('Activated internal checkpoint',version,flush=True)


def versions_match(v,m,qa,book):
    return v==m['reconciliation']==qa['checkpoint']==book['checkpoint']


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['stage','workbook','seal'])
    parser.add_argument('version')
    parser.add_argument('--tools',type=Path)
    parser.add_argument('--prepare',action='store_true',help='Regenerate the cached original worksheet')
    opts=parser.parse_args()
    if opts.action=='stage':
        consume(opts.version)
    elif opts.action=='workbook':
        if opts.tools and not (opts.tools/'check_style.py').exists():
            parser.error('Pass --tools with the spreadsheet container_tools directory')
        workbook(opts.version,opts.tools.resolve() if opts.tools else None,prepare=opts.prepare)
    else:
        seal(opts.version)
