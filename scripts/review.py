"""Reconcile curated evidence to exact occurrence rows, then export the review."""
from assess import *
from collections import defaultdict,Counter
from urllib.parse import urlencode,quote
import math,statistics, itertools, shutil
from contextlib import ExitStack
from datetime import date
B=RES/'locality_investigations'
def op(n,ext='csv'):return OUT/(F.stem+'_'+n+'.'+ext)
def show(z):return '' if z is None else str(z)
def tag(prefix,v):return prefix+gid(v)[1:]
def join(*vs):return ' • '.join(str(v) for v in vs if v)
def text(v):return str(v or '').strip()
def urlmap(c):
 if c.get('suppress') or c.get('lat') is None:return ''
 return 'https://www.google.com/maps/search/?api=1&query='+str(c['lat'])+','+str(c['lon'])
def codes(c):return ', '.join(c.get('refs',[]))
def matches(d,c):
 k=d['catalogNumber'];f=c.get('filter','')
 if c.get('include') and k not in c['include']:return False
 if k in c.get('exclude',[]):return False
 s=d['recordedBy'] in ('JOHN F SUTTON','TEXAS TECH: J F SUTTON') and d['year']=='1972'
 return {'':True,'sutton':s,'other_anc':not s,'shotgun':d['formation']=='FORT UNION' and d['member']=='SHOTGUN','bridger':d['formation'].startswith('BRIDGER')}[f]
def read():
 src={};rules={};lookup=defaultdict(list);seen={}
 for p in sorted(B.glob('*.json')):
  j=json.loads(p.read_text(encoding='utf-8-sig'))
  for s in j['sources']:
   assert s['id'] not in src and not any(q['url']==s['url'] for q in src.values()),s
   assert s['url'].startswith(('https://','http://')),s
   src[s['id']]=s
  for c in j['cases']:
   assert c['match'] and c['refs'] and c['reason'] and c['budget']
   if c['status'] in ('parent','new'):
    assert -90<=c['lat']<=90 and -180<=c['lon']<=180 and c['radius']>0,c
   else:assert c['lat'] is None and c['lon'] is None and c['radius'] is None
   rid=tag('I',p.stem+json.dumps([sorted(c['match']),c.get('include',[]),c.get('filter','')]))
   assert rid not in rules,(rid,c['match'])
   c['batch']=p.stem;c['id']=rid
   rules[rid]=c
   for v in c['match']:lookup[v].append(c)
 for c in rules.values():assert set(c['refs'])<=set(src),(c['id'],c['refs'])
 return src,rules,lookup
status={'unverified':'Existing coordinates not independently verified','parent':'Georeferenced to parent locality','new':'Newly georeferenced','conflict':'Conflicting evidence','unresolved':'Insufficient geographic information','restricted':'Restricted or sensitive locality','partial':'Research in progress','pending':'Not yet reviewed'}
def group(d,rule):
 k=key(d)
 if rule and rule.get('filter') in ('sutton','other_anc'):k+='@'+rule['filter']
 if rule and rule.get('include') and d['verbatimLocality'] not in ('','UNKNOWN') and any((rr.get('lat'),rr.get('lon'),rr.get('radius'),rr['name'])!=(rule.get('lat'),rule.get('lon'),rule.get('radius'),rule['name']) for rr in look[d['verbatimLocality']]):
  k+='@'+rule['id']
 return gid(k)
def lead(v,d):
 if not v or v=='UNKNOWN':
  return ('Trace accession, original label and exchange records for CM '+d['catalogNumber']+'. '+('Check field number '+d['fieldNumber']+'.' if d['fieldNumber'] else 'Check associated field registers.')).strip()
 last=v.split('|')[-1].strip()
 if 'UNKNOWN' in last or '?' in v: action='Resolve ambiguous wording against the label and accession ledger before choosing an area.'
 elif re.search(r'CAVE|SINKHOLE|CAVERN|FISSURE|GROTTE|CAVERNE|CUEVA',v):action='Check sensitivity and release rules. Compare the excavation report and chamber plan with the field register.'
 elif 'QUARR' in last or 'MINE' in last:action='Compare historic quarry or mine plans with contemporary topographic sheets and survey bounds.'
 elif re.search(r'\b(MI|MILE|KM|MILES|NORTH|WEST|EAST|SOUTH|SW|NW|SE|NE)\b',last):action='Locate the period landmark on a dated map. Test route versus straight distance and direction.'
 elif re.search(r'\d',last):action='Crosswalk the station number to original field lists and published locality maps.'
 else:action='Compare historic and modern gazetteers with the collecting register and formation outcrop.'
 return last+'. '+action
def smart(w):
 return ' / '.join(f'{k} ({n})' for k,n in w.most_common(4) if k)
def profile(a):
 return join(*(smart(a.get(k,Counter())) for k in ['formation','recordedBy','year','fieldNumber']))
def priority(a):
 if a['types'] or a['idflag'] or a['conflict']:return '1  Identity or type'
 if a['n']>=100:return '2  Large series'
 if a['sensitive']:return '3  Access check'
 return '4  Locality'
def job(d,c):
 if c:return c['next']
 return lead(d['verbatimLocality'],d)
def assemble(work):
 global look
 check()
 src,rules,look=read()
 # A public link on another station could reveal the identical held centre.
 held_centres={(c['lat'],c['lon']) for c in rules.values() if c.get('suppress') and c.get('lat') is not None}
 shared=[]
 for case,c in rules.items():
  if (c.get('lat'),c.get('lon')) in held_centres and not c.get('suppress'):
   c['suppress']=True
   c['reason']+=' Internal map held because this representative centre also serves a suppressed record.'
   shared.append((case,c['name'],'Shared centre with map suppression'))
 save(RES/'shared_centre_holds.csv',['caseID','area','reason'],shared)
 a=json.loads((RES/'assessment.json').read_bytes())
 collisions=set(a['catalogue_collisions'])
 g={};index={};assoc=Counter();ids=Counter();notehits=defaultdict(set);counts=Counter();parents=defaultdict(set)
 review=['Catalogue Number','Scientific Name','Type Status','Review Outcome','Confidence','Geographic Resolution','Original Locality','Interpreted Locality','Recommended Latitude','Recommended Longitude','Recommended Uncertainty (m)','Original Latitude','Original Longitude','Original Uncertainty (m)','Coordinate Displacement (m)','Google Maps','Collection Atlas','GBIF Record','Primary Georeferencing Reference','Additional References','Georeferencing Method','Georeferencing Remarks','Locality Registry ID','Parent Locality ID','Manual Review Required','Source Row','gbifID','occurrenceID','Investigation ID','Review Stage','Research Note','Specimen Evidence','Identity Check','Atlas Target','Release Review','Recorded By','Event Date','Field Number','Formation','Member','Bed','Source Identification','Accepted Scientific Name','Class','Order','Family','Genus','Country Code','State or Province','County','Preparations','Earliest Period','Earliest Epoch','Earliest Age','GBIF Issues','Review Date','Mixed Context Check','Research Source IDs','Evidence Scope']
 dw='occurrenceID catalogNumber institutionCode collectionCode scientificName typeStatus recordedBy eventDate fieldNumber locationID verbatimLocality locality country countryCode stateProvince county decimalLatitude decimalLongitude geodeticDatum coordinateUncertaintyInMeters coordinatePrecision verbatimCoordinates verbatimCoordinateSystem verbatimSRS georeferencedBy georeferencedDate georeferenceProtocol georeferenceSources georeferenceRemarks georeferenceVerificationStatus locationRemarks informationWithheld dataGeneralizations'.split()
 dwextra='gbifID sourceRow originalLocationID originalLocality originalDecimalLatitude originalDecimalLongitude originalCoordinateUncertaintyInMeters originalGeoreferenceVerificationStatus researchStatus researchConfidence researchResolution researchCase institutionalReview releaseReview'.split()
 change=['sourceRow','gbifID','catalogNumber','registryID','caseID','stage','outcome','originalLat','originalLon','originalRadius','proposedLat','proposedLon','proposedRadius','displacementM','identifierAudit','specimenEvidence','sourceIDs','date']
 ledger=['sourceRow','gbifID','occurrenceID','catalogNumber','localityID','caseID','stage','outcome','identityCheck','type','releaseReview','reviewDate']
 files=[op('Georeferencing_Review'),op('Darwin_Core_Recommendations'),op('Change_Log'),RES/'specimen_review_ledger.csv']
 paths=[];total=0;stats=defaultdict(Counter);unc=[];bygroup=Counter();typerec=[];missing=[]
 atlas='https://ericlaslo.com/birds/atlas/?layer=paleontology'
 with ExitStack() as stack:
  ww=[]
  for f,head in zip(files,[review,dw+dwextra,change,ledger]):
   f2=f.with_suffix('.part');paths.append((f2,f))
   w=csv.writer(stack.enter_context(f2.open('w',encoding='utf-8-sig',newline='')));w.writerow(head);ww.append(w)
  for i,d in enumerate(rows(),2):
   total+=1
   v=d['verbatimLocality'];cat=d['catalogNumber'];gb=d['gbifID'];occ=d['occurrenceID'];typ=d['typeStatus'];old=[d[x] for x in ['decimalLatitude','decimalLongitude','coordinateUncertaintyInMeters']]
   hits=[c for c in look.get(v,[]) if matches(d,c)]
   assert len(hits)<=1,(cat,v,[c['id'] for c in hits])
   c=hits[0] if hits else {};st=c.get('status','pending');rid=c.get('id','');lid=group(d,c);pname=c.get('parent','');pid=tag('P',pname) if pname else ''
   if pid:parents[pname].add(lid)
   if rid:ids[rid]+=1;assoc[lid,rid]+=1
   rec=st in ('new','parent')
   reviewed=st not in ('pending','partial')
   stage='Reviewed and resolved' if rec else 'Reviewed but unresolved' if reviewed else 'Awaiting review'
   if rec:
    assert not old[0] and not (d['informationWithheld'] or d['dataGeneralizations'])
    assert d['countryCode']!='US' or (24<c['lat']<50 and -126<c['lon']< -65) or (d['stateProvince']=='Alaska' and 51<c['lat']<72 and (c['lon']<-129 or c['lon']>170)),(v,d['countryCode'])
    unc.append(c['radius'])
   elif old[0]:assert st=='unverified'
   alias=occ.split(':')[-1];diff=alias!=cat
   bad=diff and alias.replace(' ','')!=cat.replace(' ','')
   problem=join('Repeated catalogue number' if cat.strip() in collisions else '',('Different URN suffix '+alias if bad else 'Spacing in URN suffix') if diff else '')
   fast=cat.strip() not in collisions or (cat=='1159' and gb=='1271968507')
   target=atlas+'&'+urlencode({'record':cat}) if fast else atlas
   release='Suppress map and spatial export' if c.get('suppress') or st=='restricted' else 'Institutional review before release' if rec else 'No recommended point'
   sensitivity=bool(re.search(r'CAVE|CAVERN|SINKHOLE|GROTTE|FISSURE|CUEVA|BURIAL|ROCKSHELTER|ARCHAEOLOG',v))
   typnote=c.get('notes',{}).get(cat,'')
   if typnote:notehits[rid].add(cat)
   if c.get('include'):typnote=join(typnote,c.get('science',''))
   specnote=typnote
   scientific=c.get('science','') if not c.get('include') else ''
   reason=c.get('reason','')
   context=join('Check acquisition versus collection' if re.search('PURCHASE|GIFT|EXCHANGE|COLLECTION|DEALER',d['recordedBy']) else '','Check cast origin' if 'cast: YES' in d['preparations'] else '','GBIF date flag' if 'RECORDED_DATE' in d['issue'] else '','Locality absent or unknown' if v in ('','UNKNOWN') else '')
   if not c:reason=lead(v,d)
   refs=c.get('refs',[]);primary=src[refs[0]]['url'] if refs else ''
   datefield=DAY if c else ''
   if lid not in g:
    g[lid]=dict(n=0,types=0,idflag=False,conflict=False,sensitive=False,v=v,first=cat,groups=[],pid=pid,task=job(d,c),admin=join(d['countryCode'],d['stateProvince'],d['county']),c=c,**{k:Counter() for k in ['recordedBy','formation','year','fieldNumber']})
   z=g[lid];assert z['v']==v and z['pid']==pid,(v,z['pid'],pid)
   if rid and rid not in z['groups']:z['groups'].append(rid)
   if c and not c.get('include'):z['c']=c
   assert all(c.get(m)==z['c'].get(m) for m in ['lat','lon','radius','status']),(v,rid)
   z['n']+=1;z['types']+=bool(typ);z['idflag']|=bad or cat in collisions;z['sensitive']|=sensitivity or bool(c.get('suppress')) or st=='restricted';z['conflict']|=st in ('conflict','unverified')
   for k in ['recordedBy','formation','year','fieldNumber']:
    if d[k]:z[k][d[k]]+=1
   conf=c.get('confidence','');res=c.get('resolution','')
   outcome=status[st];new=[c.get(k) for k in ['lat','lon','radius']]
   counts[stage]+=1;counts['types mapped']+=bool(typ and rec);counts['original pair']+=bool(old[0]);counts['independent research']+=bool(c);counts['reviewed']+=reviewed;counts['atlas deep']+=fast;counts['id flag']+=bad;counts['mapped release hold']+=rec and bool(c.get('suppress'));counts['notes']+=bool(specnote)
   for lab,val in [('outcome',outcome),('confidence',conf or 'Unassessed'),('resolution',res or 'Unassessed'),('batch',c.get('batch','Pending'))]:stats[lab][val]+=1
   extra=[d[k] for k in 'recordedBy eventDate fieldNumber formation member bed verbatimScientificName acceptedScientificName class order family genus countryCode stateProvince county preparations earliestPeriodOrLowestSystem earliestEpochOrLowestSeries earliestAgeOrLowestStage issue'.split()]
   vr=[cat,d['scientificName'],typ,outcome,conf,res,v,c.get('name',''),*new,*old,'',urlmap(c),target,'https://www.gbif.org/occurrence/'+gb,primary,', '.join(refs[1:]),c.get('method',''),reason,lid,pid,'Yes',i,gb,occ,rid,stage,scientific,specnote,problem,'Specimen' if fast else 'Collection only',release,*extra,datefield,context,codes(c),'Record-specific review' if specnote else 'Shared locality' if c else 'Inventory only']
   assert len(vr)==len(review)
   ww[0].writerow(vr)
   raw={k:d.get(k,'') for k in dw[:9]+['verbatimLocality','country','countryCode','stateProvince','county','informationWithheld','dataGeneralizations']}
   if rec:
    raw.update(locationID=lid,locality=c['name'],decimalLatitude=new[0],decimalLongitude=new[1],geodeticDatum='EPSG:4326',coordinateUncertaintyInMeters=new[2],georeferencedDate=DAY,georeferencedBy='Independent research project (Codex-assisted)',georeferenceProtocol='GBIF point-radius. '+c['method'],georeferenceSources=' | '.join(src[k]['url'] for k in refs),georeferenceRemarks=join(reason,c['budget'],release),locationRemarks='Original station wording in verbatimLocality. '+outcome)
   ww[1].writerow([raw.get(k,'') for k in dw]+[gb,i,d['locationID'],d['locality'],*old,d['georeferenceVerificationStatus'],outcome,conf,res,rid,'Required',release])
   ww[2].writerow([i,gb,cat,lid,rid,stage,outcome,*old,*new,'',problem,specnote,codes(c),datefield])
   ww[3].writerow([i,gb,occ,cat,lid,rid,stage,outcome,problem,typ,release,datefield])
   if typ or specnote:typerec.append([gb,cat,typ,v,lid,rid,stage,problem,specnote,codes(c)])
   if not fast:missing.append([gb,cat,occ,target])
 assert total==84309 and sum(q['n'] for q in g.values())==total
 for rid,c in rules.items():
  assert ids[rid],('Unmatched rule',rid,c['match'])
  assert set(c.get('notes',{}))==notehits[rid],('Review note key',rid,set(c.get('notes',{}))-notehits[rid])
  for label in c['match']:assert any(label==z['v'] and rid in z['groups'] for z in g.values()),(rid,label)
 for t,f in paths:t.replace(f)
 save(RES/'priority_specimens.csv',['gbifID','catalogNumber','typeStatus','verbatimLocality','localityID','caseID','stage','identity','literatureNote','sources'],typerec)
 save(RES/'atlas_collection_fallback.csv',['gbifID','catalogNumber','occurrenceID','atlasURL'],missing)
 return tables(work,src,rules,g,parents,assoc,counts,stats,unc,a)
def tables(work,src,rules,g,parents,assoc,counts,stats,unc,a):
 reg=[];ev=[];queue=[];sources=[];bud=[];variants=[];alt=[];newpoints=[];regions=[];case_rows=[];hist=set()
 for k,s in src.items():sources.append([k,*[s.get(n,'') for n in 'title author year url doi locator claim kind rights'.split()],DAY])
 for pid,lids in parents.items():
  regions.append([tag('P',pid),pid,len(lids),sum(g[l]['n'] for l in lids),', '.join(sorted(lids))])
 for idd,z in sorted(g.items(),key=lambda item:-item[1]['n']):
  c=z['c'];v=z['v'];name=c.get('name','');st=c.get('status','pending')
  al=c.get('aliases','')
  if al:hist.add(al)
  if st!='pending' and (len(z['groups'])>1 or c.get('include')):rep='See linked case IDs for lot-specific exceptions.'
  else:rep=''
  refs=list(dict.fromkeys(s for rid in z['groups'] for s in rules[rid]['refs']))
  safe=not c.get('suppress') and c.get('lat') is not None
  zz='Awaiting review' if st=='pending' else 'Under investigation' if st=='partial' else 'Reviewed and resolved' if c.get('lat') is not None else 'Reviewed but unresolved'
  xyz=[c.get(k) for k in ('lat','lon','radius')]
  reg.append([idd,z['pid'],name,al,v,z['admin'],c.get('resolution',''),z['n'],z['types'],*xyz,c.get('confidence',''),zz,urlmap(c),src[refs[0]]['url'] if refs else '',', '.join(refs),c.get('method',''),join(c.get('reason',''),rep),c.get('budget',''),c.get('alternatives',''),profile(z),', '.join(z['groups']),c.get('parent',''),normalize(v),len(z['formation']),len(z['recordedBy']),len(z['fieldNumber']),'Map eligible' if safe else 'Map suppressed' if c else 'Awaiting screening',status[st]])
  variants.append([idd,z['pid'],v,normalize(v),name,al,'Literal station retained. Search key only.' if not c else codes(c)])
  if safe:newpoints.append(dict(type='Feature',id=idd,geometry=dict(type='Point',coordinates=[xyz[1],xyz[0]]),properties=dict(localityID=idd,parentID=z['pid'],name=name,sourceLocality=v,recordCount=z['n'],radiusM=xyz[2],resolution=c['resolution'],confidence=c['confidence'],scope=status[st],sourceIDs=refs,release='For internal review only')))
  if zz!='Reviewed and resolved' or z['types'] or z['idflag'] or z['sensitive'] or (xyz[2] or 0)>=5000 or c.get('confidence')=='Low' or c.get('alternatives'):
   queue.append([priority(z),idd,z['n'],z['types'],v,status[st],join('Verify identifier' if z['idflag'] else '', 'Access review' if z['sensitive'] else '', c.get('alternatives','') or 'Independent evidence needed'),z['task'],z['first'],z['admin'],profile(z),', '.join(refs),zz])
  for rid in z['groups']:
   r=rules[rid];num=assoc[idd,rid]
   scope='See specimen ledger' if not r.get('include') else ', '.join(r['include'])
   for ref in r['refs']:
    s=src[ref]
    ev.append([idd,rid,ref,num,scope,v,s['claim'],r['reason'],s['locator'],r['batch']])
   bud.append([idd,rid,v,num,r['method'],r['budget'],r['radius'],codes(r),r['confidence'],status[r['status']],scope,r['lat'],r['lon']])
   alt.append([idd,rid,v,r['name'],r.get('alternatives',''),r['reason'],r['next'],codes(r)])
   case_rows.append([rid,idd,v,num,r['name'],r['status'],r['science'],r['reason'],r['next'],codes(r),r['batch'],DAY])
 queue.sort(key=lambda r:(r[0],r[-1]=='Reviewed and resolved',-r[2],r[1]))
 unique_locs=Counter(r[13] for r in reg)
 files=[
 ('Locality_Registry',['Locality ID','Parent ID','Interpreted locality','Historical aliases','Verbatim locality','Source geography','Resolution','Specimens','Types','Latitude','Longitude','Radius (m)','Confidence','Research status','Google Maps','Primary evidence','Source IDs','Method','Reconstruction','Extent and budget','Alternatives','Collection context','Investigation IDs','Parent locality','Search key','Formation strings','Recorder strings','Field numbers','Map treatment','Review outcome'],reg),
 ('Research_Sources',['Source ID','Title','Author or agency','Publication year','Source URL','DOI','Page or figure','Supporting claim','Source type and limitations','Rights','Accessed'],sources),
 ('Evidence_Associations',['Locality ID','Investigation ID','Source ID','Records','Catalogue scope','Verbatim locality','Source claim','Application to site or series','Locator','Batch'],ev),
 ('Uncertainty_Analysis',['Locality ID','Investigation ID','Verbatim locality','Records','Method','Extent, components and assumptions','Radius (m)','Source IDs','Confidence','Outcome','Catalogue scope','Latitude','Longitude'],bud),
 ('Unresolved_and_Priority_Review',['Priority','Locality ID','Records','Types','Verbatim locality','Outcome','Problem or reason for review','Next research step','Example catalogue','Source geography','Collection context','Source IDs','Review stage'],queue)]
 for name,head,body in files:save(op(name),head,body)
 save(RES/'parent_localities.csv',['parentID','name','children','records','childIDs'],regions)
 save(RES/'locality_aliases.csv',['registryID','parentID','original','searchKey','interpretation','aliases','basis'],variants)
 save(RES/'candidate_locations.csv',['registryID','caseID','original','candidate','alternatives','decision','next','sources'],alt)
 save(RES/'investigations.csv',['caseID','registryID','original','records','interpretation','outcome','science','reason','next','sourceIDs','batch','date'],case_rows)
 write(op('Georeferences','geojson'),json.dumps(dict(type='FeatureCollection',name='CM VP review areas, internal only',features=newpoints),ensure_ascii=False))
 n=a['rows'];assert sum(stats['outcome'].values())==n and len(unc)==counts['Reviewed and resolved']
 assert sum(assoc.values())==counts['independent research']
 counts.setdefault('Awaiting review',0)
 m=dict(snapshot=HASH,date=DAY,total=n,assessed=n,fullyReviewed=counts['reviewed'],assignments=n,counts=counts,distributions=stats,registryRows=len(reg),registryStatuses=unique_locs,investigatedLabels=len({r[4] for r in reg if r[4] and r[13]!='Awaiting review'}),investigations=len(rules),parentAreas=len(parents),multipleChildren=sum(1 for k in parents if len(parents[k])>1),historicalAliasSets=len(hist),sources=len(src),citedURLs=len(set(s['url'] for s in src.values())),sourceIDs=list(src),openLeads=len(queue),mappedAreas=len(set((r[9],r[10],r[11]) for r in reg if r[9] is not None)),proposedConfidence={k:sum(r[7] for r in reg if r[9] is not None and r[12]==k) for k in stats['confidence']},mappedFeatures=len(newpoints),exportedOccurrences=sum(x['properties']['recordCount'] for x in newpoints),medianRadiusM=statistics.median(unc),minimumRadiusM=min(unc),maximumRadiusM=max(unc),meanRadiusM=round(statistics.mean(unc),2),thresholds={str(q):sum(t<=q for t in unc) for q in [25,100,500,1000,5000,10000]},quality='Awaiting workbook reconciliation',outputs='Review and reference files written. Workbook pending.')
 dump(RES/'progress_manifest.json',m)
 print('SUMMARY',json.dumps({k:v for k,v in m.items() if k!='sourceIDs'}))
 return m
if __name__=='__main__':assemble(None)
