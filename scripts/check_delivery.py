"""Verify the local delivery without regenerating any research files."""
import hashlib, json, csv, re
from collections import Counter
from assess import BASE as root, F as source, OUT as out, RES as r, HASH

if not __debug__:
 raise SystemExit("Run without Python optimization to enable all validation checks.")
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def csvread(p):
 with p.open(encoding='utf-8-sig',newline='') as h:yield from csv.DictReader(h,strict=True)
assert all(p.resolve().is_relative_to(root) for p in (source,r,out)), "Expected local project paths"
m=json.loads((r/'progress_manifest.json').read_bytes());v=json.loads((r/'verification.json').read_bytes())
assert source.stat().st_size==106517932 and digest(source)==HASH==m['snapshot']==v['inputSHA256']
fs=[]
for row in csvread(r/'output_manifest.csv'):
 p=out/row['file'];fs.append(p)
 assert p.resolve().parent==out and p.stat().st_size==int(row['bytes']) and digest(p)==row['sha256'],p.name
assert len(fs)>=12 and set(fs)=={p for p in out.iterdir() if p.is_file() and p.name.startswith(source.stem+'_')}
e=list(csvread(r/'evidence_inventory.csv'))
assert len(e)==m['localEvidenceFiles']
for q in e:
 p=(root/q['relativePath'].replace('\\','/')).resolve()
 assert p.is_relative_to(root/'evidence') and p.stat().st_size==int(q['bytes']) and digest(p)==q['sha256'],p.name
wb=next(f for f in fs if f.suffix=='.xlsx');assert digest(wb)==v['workbookSHA256']==m['workbookSHA256']
assert set([p.name for p in fs if p.suffix=='.geojson'])=={source.stem+'_Uncertainty_Circles.geojson',source.stem+'_Georeferences.geojson'}
a=list(csvread(r/'circle_index.csv'));assert sum(int(x['records']) for x in a)==m['exportedOccurrences']
assert len(set(q['circleID']for q in a))==m['uncertaintyCircleCount'] and len(a)==m['mappedFeatures']
led=Counter(q['stage'] for q in csvread(r/'specimen_review_ledger.csv'))
assert sum(led.values())==84309 and all(led[k]==m['counts'][k]for k in led)
assert led['Reviewed and resolved']+led['Reviewed but unresolved']==m['fullyReviewed']
if m.get('reviewTransition'):
 transition=json.loads((r/'review_transition.json').read_bytes())
 assert transition['snapshot']==HASH and transition['matchedIdentifiers']==84309
 assert led==Counter(transition['currentStages']) and not led['Awaiting review']
 assert transition['currentLedgerSHA256']==digest(r/'specimen_review_ledger.csv')
 assert transition['unchangedEarlierOutcomeCategoriesAndIDs']+sum(transition['decisionsForPreviouslyOpen'].values())==84309
 assert sum(transition['decisionsForPreviouslyOpen'].values())==m['newDecisions']==16776
 assert transition['completedNonblankLabels']==m['investigatedLabels']==3455
 assert sum(transition['proposedConfidence'].values())==m['counts']['Reviewed and resolved']
 assert m['externalModerateOrHigher']==transition['counts']['externalModerateOrHigher']
 changes=list(csvread(root/m['proposalAmendments']))
 registry={q['Locality ID']:q for q in csvread(next(p for p in fs if p.name.endswith('Locality_Registry.csv')))}
 assert len(changes)==len({c['registryID'] for c in changes})==12
 assert sum(int(c['records']) for c in changes)==transition['counts']['previousProposalChanges']==157
 for c in changes:
  site=registry[c['registryID']]
  assert c['records']==site['Specimens'] and c['originalLabel']==site['Verbatim locality']
  assert (float(c['priorLat']),float(c['priorLon']),int(c['priorRadius']))==(42.44,-103.82,30000)
  assert all(float(site[f])==float(c[k]) for f,k in [('Latitude','newLat'),('Longitude','newLon'),('Radius (m)','newRadius')])
 assert (r/'map_fit_checks.json').is_file() and (r/'screening_sources.csv').is_file()
report=next(p for p in fs if p.suffix=='.md').read_text(encoding='utf8')
assert all(f'{q:,}' in report for q in [m['exportedOccurrences'],m['counts']['mapped release hold'],m['uncertaintyCircleCount']])
assert not list(out.glob('*.part'))
srcids={q['Source ID']:q['Source URL'] for q in csvread(next(p for p in fs if p.name.endswith('Research_Sources.csv')))}
links=re.findall(r'\[([A-Z]+\d+)\]\(([^)]+)\)',report)
assert links and all(srcids[k].replace('(','%28').replace(')','%29')==u for k,u in links)
print('Verified current local source,',len(fs),'exports,',len(e),'evidence files,',len(links),'report links and the 3-way ledger',dict(led),'circle links',len(a))
print('Local manifest',m['quality'], 'Workbook bytes',wb.stat().st_size)
