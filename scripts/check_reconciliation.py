"""Check the internal pointer and immutable products. --deep replays every scientific join."""
import argparse
import gzip
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
import assess

if not __debug__:
    raise SystemExit('Do not disable validation with -O.')

ROOT=assess.BASE
BASE=assess.RES
EXPORTS=BASE/'atlas_exports'
RAW=assess.F
RETURN=RAW.stem+'_Atlas_Return.jsonl.gz'
INTAKE=BASE/'atlas_intake'/RAW.stem/'2026-12-15'


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def path_for(root,key):
    p=(root/key).resolve()
    assert p.is_relative_to(root.resolve()) and p.is_relative_to(ROOT),key
    return p


def current():
    pointer=read(EXPORTS/'current.json')
    v=pointer['checkpoint']
    assert re.fullmatch(r'\d{4}-\d\d-\d\d-r\d{2,}',v)
    manifest=path_for(ROOT,pointer['manifest'])
    assert manifest==EXPORTS/v/'manifest.json' and sha(manifest)==pointer['sha256']
    m=read(manifest)
    assert m['checkpoint']==v and m['schema']=='cm-atlas-return-v1'
    assert m['rawSHA256']==assess.HASH==sha(RAW)
    assert m['datasetKey']=='6720aee6-2aad-446d-bb97-ba009d1b5666'
    assert m['importReady'] is False and pointer['importReady'] is False
    assert m['returnFile']==RETURN and sha(manifest.parent/RETURN)==m['returnSHA256']
    review_dir=assess.OUT/v
    assert set(m['products'])=={p.name for p in review_dir.iterdir() if p.is_file()}
    for name,h in m['products'].items():
        assert sha(path_for(review_dir,name))==h,name
    for name,h in m['inputs'].items():
        assert sha(path_for(ROOT,name))==h,name
    for name,h in m['snapshotFiles'].items():
        assert sha(path_for(manifest.parent,name))==h,name
    assert m['reviewSHA256']==m['products'][RAW.stem+'_Georeferencing_Review.csv']
    assert m['caseFiles'] and all(m['snapshotFiles']['inputs/'+k]==v for k,v in m['caseFiles'].items())
    stats=read(review_dir/'statistics.json')
    assert stats['reconciliation']==v and stats['dispositions']==m['dispositions']
    assert sum(m['dispositions'].values())==84309==m['rows']
    assert stats['pendingPairs']+stats['finishedPairs']==3758
    pending=stats['dispositions'].get('pending',0)
    assert pending==stats['counts'].get('Awaiting review',0)==84309-m['reviewedOccurrences']
    assert bool(pending)==bool(stats['pendingPairs'])
    assert stats['distributions']['actions']['no_card']==25
    assert stats['distributions']['actions']==m['internalDisplay']
    assert m['scientificDirectory']==review_dir.relative_to(ROOT).as_posix()
    assert m['pendingPairs']==stats['pendingPairs'] and m['completedPairs']==stats['finishedPairs']
    assert m['reviewBatches']==len(m['caseFiles']) and m['rules']==stats['reviewBatches']
    assert m['internalOnly'] is True and stats['distributions']['layer']==m['occurrencesByLayer']
    qa=read(review_dir/'validation.json')
    book=read(review_dir/'workbook-check.json')
    assert qa['checkpoint']==book['checkpoint']==v
    assert book['sha256']==m['products'][RAW.stem+'_Georeferencing_Review.xlsx']
    assert qa['returnSHA256']==m['returnSHA256'] and qa['rows']==m['rows']
    assert all(m['products'][name]==h for name,h in qa['scientific'].items())
    assert m['previousCheckpoint'] and m['previousCheckpoint']!=v
    if 'previousPointerSHA256' in m:
        assert sha(manifest.parent/'previous.json')==m['previousPointerSHA256']
        previous=read(manifest.parent/'previous.json')
        assert previous['checkpoint']==m['previousCheckpoint'] and sha(path_for(ROOT,previous['manifest']))==previous['sha256']
    progress=read(BASE/'progress_manifest.json')['reconciliation']
    assert all(progress[k]==pointer[k] for k in pointer)
    assert progress['dispositions']==m['dispositions']
    dirty=[k for k,h in m['caseFiles'].items() if not (ROOT/k).is_file() or sha(ROOT/k)!=h]
    new=[p.name for p in (BASE/'locality_investigations/reconciliation').glob('*.json')
         if p.relative_to(ROOT).as_posix() not in m['caseFiles']]
    if dirty or new:
        print('Working rules differ from frozen checkpoint. Reconcile edits before building.',dirty,new)
    print(f"Verified internal checkpoint {v}, {m['rows']:,} rows and {len(m['products'])} products. Import disabled.")
    return v


def deep(work,returned):
    import fastjsonschema
    import jsonschema
    import reconcile as a
    from geographiclib.geodesic import Geodesic
    schema=read(INTAKE/'atlas-return.schema.json')
    jsonschema.Draft202012Validator.check_schema(schema)
    # v1 uses the common draft-07 subset. Compile the same constraints for the full stream.
    validator=fastjsonschema.compile({**schema,'$schema':'http://json-schema.org/draft-07/schema#'},use_default=False)
    def rows(t):
        return a.csvrows(a.table(t,work))
    def keyed(t,k):
        out={}
        for r in rows(t):
            assert r[k] not in out
            out[r[k]]=r
        return out
    def num(value):
        return float(value) if value!='' else None
    def geo(name):
        d=read(work/(RAW.stem+'_'+name+'.geojson'))
        assert d['type']=='FeatureCollection'
        geo={x['id']:x for x in d['features']}
        assert len(geo)==len(d['features'])
        return geo
    version=work.name
    m=read(work/'statistics.json')
    reg=keyed('Locality_Registry','Decision ID')
    costs=keyed('Uncertainty_Analysis','Decision ID')
    nxt=keyed('Unresolved_and_Priority_Review','Decision ID')
    cross=keyed('Decision_Crosswalk','decisionID')
    pairs=keyed('Pair_Queue','pair')
    src=keyed('Research_Sources','Source ID')
    checks=keyed('Spatial_Checks','decisionID')
    exceptions=keyed('Exceptions','gbifID')
    assert len(pairs)==3758 and costs.keys()==nxt.keys()==cross.keys()==reg.keys()
    links=defaultdict(list)
    for q in rows('Evidence_Associations'):
        k=q['Decision ID']
        sid=q['Source ID']
        assert k in reg and sid in src and sid not in links[k]
        assert q['Source claim']==src[sid]['Supporting claim'] and q['Locator']==src[sid]['Page or figure']
        assert q['Records']==reg[k]['Specimens'] and q['Locality ID']==reg[k]['Locality ID']
        assert q['Investigation ID']==reg[k]['Investigation IDs']
        links[k].append(sid)
    points=geo('Georeferences')
    rings=geo('Uncertainty_Circles')
    assert points.keys()==rings.keys()
    errors=[]
    ext=[180,90,-180,-90]
    for k,p in points.items():
        ring=rings[k]
        assert p['properties']==ring['properties'] and p['geometry']['type']=='Point'
        lat,lon,rad=[float(reg[k][t]) for t in ['Latitude','Longitude','Radius (m)']]
        assert p['geometry']['coordinates']==[lon,lat] and p['properties']['radiusM']==rad
        assert p['properties']['recordCount']==int(reg[k]['Specimens'])
        v=ring['geometry']['coordinates'][0]
        assert ring['geometry']['type']=='Polygon' and len(v)==181 and v[0]==v[-1]
        for x,y in v[:-1]:
            assert -180<=x<=180 and -90<=y<=90
            errors.append(abs(Geodesic.WGS84.Inverse(lat,lon,y,x)['s12']-rad))
            ext=[min(ext[0],x),min(ext[1],y),max(ext[2],x),max(ext[3],y)]
        assert max(errors[-180:])<0.01
    assigned=defaultdict(list)
    types=Counter()
    cats=defaultdict(list)
    actions,dispositions,pairstate=Counter(),Counter(),defaultdict(Counter)
    seen=set()
    reviewtypes=set()
    assert sha(RAW)==assess.HASH
    db=a.db_open()
    sql=db.execute('select * from comparison order by source_row')
    with gzip.open(returned,'rt',encoding='utf8',newline='') as f:
        data=zip(assess.rows(),sql,rows('Georeferencing_Review'),rows('Darwin_Core_Recommendations'),
                 rows('Change_Log'),f,strict=True)
        for i,(orig,c,q,d,h,line) in enumerate(data,2):
            assert line.endswith('\n')
            j=json.loads(line)
            validator(j)
            g=orig['gbifID']
            cat=orig['catalogNumber']
            assert g not in seen and g==c['gbifID']==j['gbifID']==q['gbifID']==d['gbifID']==h['gbifID']
            seen.add(g)
            cats[cat].append(g)
            assert i==c['source_row']==j['sourceRow']==int(q['Source Row'])==int(d['sourceRow'])==int(h['source_row'])
            assert cat==j['catalogNumber']==h['catalogNumber']==q['Catalogue Number']==d['catalogNumber']
            assert orig['occurrenceID']==j['occurrenceID']==h['occurrenceID']==q['occurrenceID']==d['occurrenceID']
            assert orig['verbatimLocality']==j['verbatimLocality']==h['verbatim']==q['Original Locality']==d['verbatimLocality']
            assert orig['scientificName']==q['Scientific Name']==d['scientificName']
            assert orig['typeStatus']==q['Type Status']==d['typeStatus']==h['type_status']
            assert h['rawValuesSHA256']==hashlib.sha256(a.compact(list(orig.values())).encode()).hexdigest()
            assert all(h[t]==('' if c[t] is None else str(c[t])) for t in a.HISTORY)
            assert j['checkpoint']==version and j['revision']==q['Revision']==h['revision']
            k=j['decisionID']
            assert k==h['decisionID']==d['decisionID']==q['Decision ID'] and k in reg
            assert j['localityID']==reg[k]['Locality ID']==q['Locality Registry ID']==c['locality_id']==d['localityID']
            assert j['investigationID']==reg[k]['Investigation IDs']==q['Investigation ID']==c['investigation_id']==d['researchCase']
            assert j['parentID']==reg[k]['Parent ID']==q['Parent Locality ID']
            assert j['interpretedLocality']==reg[k]['Interpreted locality']==q['Interpreted Locality']
            assert j['rationale']==q['Georeferencing Remarks']==h['reason']
            assert j['specimenEvidence']==q['Specimen Evidence']==h['specimenEvidence']
            assert j['confidence']==q['Confidence']==reg[k]['Confidence'] and j['scope']==q['Geographic Resolution']
            assert j['method']==q['Georeferencing Method']==costs[k]['Method']
            assert j['releaseReview']==h['releaseReview']==q['Release Review']==d['releaseReview']
            assert q['GBIF Record']=='https://www.gbif.org/occurrence/'+g
            assert q['Review Stage']==h['stage']==reg[k]['Research status']==nxt[k]['Review stage']
            what=h['disposition']
            assert what==q['Disposition']==cross[k]['disposition']
            assert (what=='pending')==(q['Review Stage']=='Awaiting review')==k.startswith('OPEN/')
            assert j['status']==('unresolved' if what=='pending' else what)
            replaced=[] if what=='pending' else ['G/'+a.getkey(c),'A2/'+g]
            if (h['authorityChange']=='amended' and h['previousCheckpoint']!=a.ORIGINAL
                    and h['previousDisposition']!='pending'):
                replaced.append(h['previousCheckpoint']+'/'+h['previousDecisionID'])
            assert j['supersedes']==replaced
            assigned[k].append(g)
            types[k]+=bool(orig['typeStatus'])
            dispositions[what]+=1
            pairstate[a.getkey(c)][what]+=1
            assert [x['sourceID'] for x in j['sources']]==links[k]
            assert q['Research Source IDs']==', '.join(links[k])==h['sourceIDs']==reg[k]['Source IDs']
            urls=[]
            for x in j['sources']:
                ref=src[x['sourceID']]
                assert x['title']==ref['Title'] and (x['url'] or '')==ref['Source URL']
                assert x['locator']==ref['Page or figure'] and x['supports']==ref['Supporting claim']
                assert ref['Rights'] and ref['Accessed'] and str(x['showOnCard'])==ref['Show on card']
                if x['showOnCard']:
                    assert x['url'] and x['url'] not in urls
                    urls.append(x['url'])
            assert q['Primary Georeferencing Reference']==next(iter(urls),'')
            pos=j['selection']
            xyz=[pos[t] for t in ('latitude','longitude','radiusM')] if pos else [None]*3
            assert xyz==[num(h[t]) for t in ('selectionLat','selectionLon','selectionRadiusM')]
            assert (k in checks)==bool(pos)
            if pos:
                assert pos['latitude'] and pos['longitude'] and (pos['radiusM'] is None or pos['radiusM']>0)
                assert pos['budgetOrReason']==h['newBudget']==costs[k]['Extent, components and assumptions']==q['Position budget']
                assert xyz==[num(checks[k][t]) for t in ('latitude','longitude','radiusM')]
            prop=xyz if what=='accepted' else [None]*3
            assert prop==[num(q[t]) for t in ('Recommended Latitude','Recommended Longitude','Recommended Uncertainty (m)')]
            assert prop==[num(d[t]) for t in ('decimalLatitude','decimalLongitude','coordinateUncertaintyInMeters')]
            assert prop==[num(costs[k][t]) for t in ('Latitude','Longitude','Radius (m)')]
            assert (k in points)==(what=='accepted')==bool(d['geodeticDatum'])
            assert [num(q[t]) for t in ('Provisional latitude','Provisional longitude','Provisional radius (m)')]==(xyz if what=='provisional' else [None]*3)
            for pre in a.ALTS:
                old=[c[pre+'_'+axis] for axis in ['lat','lon']]
                assert [num(h[pre+'_'+axis]) for axis in ['lat','lon']]==old
                delta=a.dist(*old,*xyz[:2])
                assert num(h[pre+'MovementM'])==(round(delta,3) if delta is not None else None)
            for key in ('decimalLatitude','decimalLongitude','coordinateUncertaintyInMeters'):
                assert orig[key]==d['original'+key[0].upper()+key[1:]]
            assert (j['origin']=='supplied')==(g=='1271928639')
            assert (j['origin']=='catalogue')==(g=='1271996778')
            if j['origin'] in ('catalogue','supplied'):
                assert xyz[2] is None and j['status']=='provisional'
                assert xyz[:2]==([float(orig['decimalLatitude']),float(orig['decimalLongitude'])] if j['origin']=='catalogue' else [c['atlas_lat'],c['atlas_lon']])
            assert (j['atlasTarget']=='specimen')==bool(c['layer'])==(q['Atlas Target']=='Specimen')
            atlas=urlsplit(q['Collection Atlas'])
            route={'layer':['paleontology-'+c['layer']],'record':[cat]} if c['layer'] else {'layer':['paleontology']}
            assert atlas.netloc=='ericlaslo.com' and atlas.path=='/birds/atlas/' and parse_qs(atlas.query)==route
            action=j['internalDisplay']
            actions[action]+=1
            assert action==h['internalDisplay']
            # Routing, evidence and mapping are distinct. In particular, an
            # unmapped row cannot inherit the existing Atlas base marker.
            if not c['layer']:
                assert action=='no_card'
            elif j['origin']=='catalogue':
                assert action=='keep_base'
            elif j['origin']=='supplied':
                assert action=='use_selected' and g=='1271928639'
            elif not pos or not urls or xyz[2] is None:
                assert action=='unmapped' and what!='accepted'
            else:
                assert action=='use_selected' and j['origin']=='research'
            assert bool(orig['typeStatus'] or c['identity_check'] or not c['layer'])==(g in exceptions)
            if orig['typeStatus']:
                reviewtypes.add(g)
            if g in exceptions:
                assert exceptions[g]['decisionID']==k and exceptions[g]['occurrenceID']==orig['occurrenceID']
            if i%25000==0:
                print('Validated',i-1,flush=True)
    if 'pending' in m['dispositions']:
        dispositions.setdefault('pending',0)
    assert dispositions==m['dispositions'] and actions==m['distributions']['actions']
    assert sum(bool(t['pending']) for t in pairstate.values())==m['pendingPairs']
    assert dispositions['pending']==m['counts'].get('Awaiting review',0)==len(seen)-m['geographicallyReviewed']
    assert len(seen)==84309 and len(reviewtypes)==491 and actions['no_card']==25
    repeated=[g for v in cats.values() if len(v)>1 for g in v]
    assert len(repeated)==26 and set(repeated)&reviewtypes=={'1271968507'}
    assert all(bool(exceptions[g]['layer'])==(g=='1271968507') for g in repeated)
    assert reg.keys()==assigned.keys() and checks.keys()=={k for k in reg if cross[k]['disposition'] in ('accepted','provisional')}
    for k,ids in assigned.items():
        assert len(ids)==int(reg[k]['Specimens'])==int(cross[k]['members'])==int(costs[k]['Records'])==int(nxt[k]['Records'])
        assert types[k]==int(reg[k]['Types'])
        assert hashlib.sha256(a.compact(sorted(ids)).encode()).hexdigest()==cross[k]['membershipSHA256']
    assert pairs.keys()==pairstate.keys()
    for k,counts in pairstate.items():
        assert all(counts[name]==int(pairs[k][name]) for name in ('accepted','provisional','unresolved','pending'))
    result=dict(checkpoint=version,rows=len(seen),pairs=len(pairs),decisionGroups=len(assigned),types=len(reviewtypes),
                repeatedCatalogueRows=len(repeated),exceptions=len(exceptions),actions=actions,dispositions=dispositions,
                mappedGroups=len(points),mappedExtentWGS84=ext,maxVertexErrorM=max(errors),rawSHA256=sha(RAW),
                schemaSHA256=sha(INTAKE/'atlas-return.schema.json'),returnSHA256=sha(returned),
                scientific={p.name:sha(p) for p in sorted(work.iterdir())
                            if p.suffix in ('.csv','.geojson') or p.name=='statistics.json'})
    print('Verified rows, evidence relationships, routes, point and circle extents.',result,flush=True)
    return result


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--deep',action='store_true')
    args.add_argument('--stage')
    opts=args.parse_args()
    assert ROOT==Path.cwd().resolve()==Path(subprocess.check_output(['git','rev-parse','--show-toplevel'],text=True).strip()).resolve()
    if opts.stage:
        import reconcile as a
        work=a.guard(opts.stage)
        a.dump(work/'validation.json',deep(work,work/RETURN))
    else:
        v=current()
        if opts.deep:
            assert deep(assess.OUT/v,EXPORTS/v/RETURN)==read(assess.OUT/v/'validation.json')
