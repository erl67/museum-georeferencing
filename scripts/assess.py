"""Independent snapshot audit. Read-only with respect to the supplied CSV."""
from pathlib import Path
import csv, hashlib, collections as co, json, re, datetime, sys, io, os
BASE=Path(__file__).resolve().parents[1]
F=BASE/'data'/'raw'/'CM_Vertebrate_Paleontology.csv'
RES=BASE/'research'
OUT=BASE/'output'/F.stem
HASH='52be1e7e1165890e38e111f60f99b38293c3471049ba850cf1adefcf24f2da29'
DAY='2026-12-14'
def write(p,txt):
 tmp=p.with_suffix(p.suffix+'.part')
 tmp.write_text(txt,encoding='utf8')
 tmp.replace(p)
def dump(p,d):write(p,json.dumps(d,indent=2,ensure_ascii=False))
def save(p,header,records):
 t=p.with_suffix('.part')
 with t.open('w',encoding='utf-8-sig',newline='') as h:
  w=csv.writer(h);w.writerow(header);w.writerows(records)
 t.replace(p)
def normalize(v):return re.sub(r'[\s,;.|#:\-]+',' ',v.upper()).strip()
def gid(v):return 'L-'+hashlib.sha256(v.encode()).hexdigest()[:12].upper()
def key(d):
 v=d['verbatimLocality']
 if not v or v=='UNKNOWN':return (v or 'BLANK')+'@'+d['gbifID']
 if v=='USA | WYOMING | TWIN BUTTES':v+='@'+('FORT UNION' if d['formation']=='FORT UNION' else 'BRIDGER')
 return v
def check():
 assert hashlib.file_digest(F.open('rb'),'sha256').hexdigest()==HASH,'Different snapshot, stop and review.'
def rows():
 with F.open('r',encoding='utf-8-sig',newline='') as f:
  rd=csv.DictReader(f,strict=True)
  assert len(rd.fieldnames)==len(set(rd.fieldnames))==231
  for d in rd:
   assert None not in d and None not in d.values()
   yield d
def main():
 check()
 cnt=co.defaultdict(co.Counter);fields=co.Counter();wide=co.Counter();cat=co.defaultdict(list); flags=co.Counter()
 admin=co.Counter();events=co.Counter();var=co.defaultdict(set);groups=co.Counter();sp=co.Counter();exact=co.Counter()
 cols='gbifID occurrenceID catalogNumber institutionCode collectionCode countryCode stateProvince county continent municipality locality verbatimLocality recordedBy fieldNumber recordNumber eventDate year eventID parentEventID typeStatus formation group member bed earliestPeriodOrLowestSystem earliestEpochOrLowestSeries earliestAgeOrLowestStage class order family genus scientificName verbatimScientificName hasCoordinate hasGeospatialIssues coordinateUncertaintyInMeters decimalLatitude decimalLongitude georeferenceSources georeferenceProtocol accessRights informationWithheld dataGeneralizations issue georeferenceVerificationStatus datasetKey license'.split()
 for i,d in enumerate(rows(),2):
  if i==2:header=list(d)
  for k in cols:
   if d[k]:cnt[k][d[k]]+=1
  for k,v in d.items():
   if v:
    fields[k]+=1
    if len(v)>wide[k]:wide[k]=len(v)
  a,b=d['decimalLatitude'],d['decimalLongitude']
  if a and b:
   try:
    x,y=float(a),float(b)
    if abs(x)<=90 and abs(y)<=180:
     sp['valid']+=1;sp['zero axis']+=int(not x or not y)
    else:sp['out of range']+=1
   except ValueError:sp['malformed']+=1
  elif a or b:sp['partial']+=1
  else:sp['absent']+=1
  cat[d['catalogNumber'].strip()].append((i,d['gbifID'],d['occurrenceID'],d['verbatimLocality'],d['verbatimScientificName'],d['preparations'][:70]))
  flags.update(filter(None,d['issue'].split(';')))
  v=d['verbatimLocality'];groups[key(d)]+=1
  if v:var[normalize(v)].add(v)
  admin[d['countryCode'],d['stateProvince'],d['county'],d['municipality']]+=1
  if v and d['recordedBy'] and d['eventDate']:events[gid(key(d)),v,d['recordedBy'],d['eventDate'],d['fieldNumber']]+=1
  exact[hashlib.sha256('\x1f'.join(d.values()).encode()).digest()]+=1
 n=i-1; assert n==84309 and len(cnt['gbifID'])==len(cnt['occurrenceID'])==n
 print(dict(sp),len(groups),len(var),len(events),len(cat),len([g for g in groups if groups[g]==1]))
 save(RES/'field_inventory.csv',['field','populated','missing','max length'],((c,fields[c],n-fields[c],wide[c]) for c in header))
 save(RES/'distributions.csv',['field','value','count'],((c,v,x) for c in cols[3:] for v,x in cnt[c].most_common()))
 save(RES/'geographic_hierarchy.csv',['countryCode','stateProvince','county','municipality','records'],((*k,m) for k,m in admin.most_common()))
 save(RES/'event_candidates.csv',['registryID','verbatimLocality','recordedBy','eventDate','fieldNumber','records'],((*k,m) for k,m in events.most_common()))
 save(RES/'catalogue_collisions.csv',['trimmed','row','gbifID','occurrenceID','verbatimLocality','taxon','material preview'],((c,*v) for c,L in cat.items() if len(L)>1 for v in L))
 save(RES/'name_candidates.csv',['loose key','verbatimLocality','n'],((k,v,cnt['verbatimLocality'][v]) for k,V in var.items() if len(V)>1 for v in sorted(V)))
 save(RES/'profiles.csv',['n','verbatimLocality','countryCode','stateProvince','county','locality','formation','member','bed','earliestEpochOrLowestSeries','year','recordedBy','fieldNumber','typeStatus','class','holotype catalogues'],profiles())
 a=dict(input=F.name,bytes=F.stat().st_size,modified=datetime.datetime.fromtimestamp(F.stat().st_mtime,datetime.timezone.utc).isoformat(),sha256=HASH,rows=n,cols=len(header),exact_duplicates=n-len(exact),counts=fields,distinct={k:len(cnt[k]) for k in cols},top={k:cnt[k].most_common(10) for k in cols[3:]},coordinates=sp,flags=flags,candidates=len(groups),singletons=sum(m==1 for m in groups.values()),loose=len(var),catalogue_collisions=[c for c,L in cat.items() if len(L)>1],events=len(events),holotype_groups=len([l for l in csv.DictReader((RES/'profiles.csv').open(encoding='utf-8-sig')) if l['holotype catalogues']]),top10=sum(x for _,x in cnt['verbatimLocality'].most_common(10)))
 dump(RES/'assessment.json',a)
 print(a['flags'],a['holotype_groups'],a['catalogue_collisions'],a['top10'],a['modified'])
 for k in ('year','class','recordedBy','issue','fieldNumber','countryCode','scientificName','typeStatus','stateProvince','county','eventDate','formation','member','bed','hasCoordinate','hasGeospatialIssues'):print(k,fields[k],len(cnt[k]),a['top'][k][:3])
def profiles():
 cols='countryCode stateProvince county locality formation member bed earliestEpochOrLowestSeries year recordedBy fieldNumber typeStatus class'.split()
 data=co.defaultdict(lambda:co.defaultdict(co.Counter))
 for d in rows():
  g=data[d['verbatimLocality']]
  for k in cols:g[k][d[k]]+=1
  if d['typeStatus']:g['type'][d['catalogNumber']]+=1
 for k,g in sorted(data.items(),key=lambda x:-x[1]['countryCode'].total()):
  yield [g['countryCode'].total(),k,*[' / '.join(f"{v or '-'} ({n})" for v,n in g[c].most_common(10)) for c in cols],','.join(g['type'])]
if __name__=='__main__':main()
