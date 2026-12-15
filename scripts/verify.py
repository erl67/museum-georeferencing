"""Fail-closed checks on the actual saved file, every source cell, every landmark and record join."""
from review import *
from layout import names,tabs,cell_value,excel_epoch
from stream import col,N,R,et,zipfile
from xml.parsers import expat
from xml.sax.saxutils import unescape
from urllib.parse import parse_qs,urlsplit
from collections import Counter,defaultdict
from contextlib import contextmanager
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def lines(p):
 with p.open('r',encoding='utf-8-sig',newline='') as f:yield from csv.DictReader(f,strict=True)
def collect(n):return list(lines(op(n)))
def audit():
 check()
 m=json.loads((RES/'progress_manifest.json').read_bytes())
 a=json.loads((RES/'assessment.json').read_bytes())
 def by(seq,field):
  q=list(seq);d={x[field]:x for x in q};assert len(d)==len(q)
  return d
 reg=by(collect('Locality_Registry'),'Locality ID')
 parent=by(lines(RES/'parent_localities.csv'),'parentID')
 sources=by(collect('Research_Sources'),'Source ID')
 evidence=defaultdict(list)
 for x in collect('Evidence_Associations'):
  i=x['Locality ID'];j=x['Investigation ID'];k=x['Source ID']
  assert i in reg and j in reg[i]['Investigation IDs'].split(', ') and k in sources
  assert sources[k]['Supporting claim']==x['Source claim'] and x['Locator']==sources[k]['Page or figure']
  evidence[i,j].append(k)
 costs={(x['Locality ID'],x['Investigation ID']):x for x in collect('Uncertainty_Analysis')}
 assert set(costs)==set(evidence)
 pts=json.loads(op('Georeferences','geojson').read_bytes())['features']
 point=by(pts,'id')
 geo=by(lines(RES/'jurisdiction_checks.csv'),'ID')
 issues=[]
 for k,x in reg.items():
  if x['Parent ID']:
   p=parent[x['Parent ID']];assert k in p['childIDs'].split(', ') and p['name']==x['Parent locality']
  if x['Latitude']:
   assert k in geo and geo[k]['result'] in ['In state','In inferred state','In country, NUTS2 check','Within provincial plan bounds','In Maceió, IBGE','Natural Earth country','Antarctic gazetteer','Cliff on generalized shore'],(k,geo.get(k))
   assert (float(x['Latitude']),float(x['Longitude']))==(float(geo[k]['lat']),float(geo[k]['lon'])), k
   if len(x['Source geography'].split(' • '))>=3:issues.append([k,x['Source geography'],geo[k]['countyOrNUTS2']])
  if x['Google Maps']:
   assert x['Map treatment']=='Map eligible' and point[k]['geometry']['coordinates']==[float(x['Longitude']),float(x['Latitude'])]
   assert point[k]['properties']['recordCount']==int(x['Specimens']) and point[k]['properties']['radiusM']==float(x['Radius (m)'])
  else:assert k not in point
 places=lambda mapstate:{(q['Latitude'],q['Longitude']) for q in reg.values() if q['Latitude'] and bool(q['Google Maps'])==mapstate}
 assert not places(True).intersection(places(False)),'Cross-hold duplication of a map centre'
 for pid,p in parent.items():
  children=[r for r in reg.values() if r['Parent ID']==pid]
  assert int(p['children'])==len(children) and sum(int(c['Specimens']) for c in children)==int(p['records'])
 assert set(geo)=={k for k,x in reg.items() if x['Latitude']} and set(point)=={k for k,x in reg.items() if x['Google Maps']}
 geos=Counter();sites=Counter();types=Counter();typesByStage=Counter();scope=Counter();dupes=Counter();casecounts=Counter();points=Counter();status=Counter();conf=Counter();res=Counter();nonblank=Counter();ids=set();n=0;radii=[];admin=defaultdict(set);redflags=[]
 for i,(o,r,d,c,l) in enumerate(zip(rows(),lines(op('Georeferencing_Review')),lines(op('Darwin_Core_Recommendations')),lines(op('Change_Log')),lines(RES/'specimen_review_ledger.csv'),strict=True),2):
  n+=1;g=o['gbifID'];cat=o['catalogNumber'];lid=r['Locality Registry ID'];j=r['Investigation ID'];u=reg[lid]
  assert g not in ids;ids.add(g)
  assert g==r['gbifID']==d['gbifID']==c['gbifID']==l['gbifID']
  assert cat==r['Catalogue Number']==d['catalogNumber']==c['catalogNumber']==l['catalogNumber']
  assert o['occurrenceID']==r['occurrenceID']==d['occurrenceID']==l['occurrenceID']
  assert str(i)==r['Source Row']==d['sourceRow']==c['sourceRow']==l['sourceRow']
  assert o['verbatimLocality']==r['Original Locality']==d['verbatimLocality']==u['Verbatim locality']
  assert o['scientificName']==r['Scientific Name']==d['scientificName'] and o['typeStatus']==r['Type Status']==d['typeStatus']
  assert lid==l['localityID']==c['registryID'] and r['Parent Locality ID']==u['Parent ID']
  assert j==l['caseID']==c['caseID']==d['researchCase']
  assert r['Review Outcome']==d['researchStatus']==c['outcome']==l['outcome']==u['Review outcome']
  s=r['Review Stage'];assert s==l['stage']==c['stage']
  status[s]+=1;scope[r['Review Outcome']]+=1;sites[lid]+=1;conf[r['Confidence'] or 'Unassessed']+=1;res[r['Geographic Resolution'] or 'Unassessed']+=1
  if o['typeStatus']:types[lid]+=1;typesByStage[s]+=1
  assert r['GBIF Record']=='https://www.gbif.org/occurrence/'+g
  atlas=urlsplit(r['Collection Atlas']);q=parse_qs(atlas.query)
  assert atlas.netloc=='ericlaslo.com' and atlas.path=='/birds/atlas/' and q['layer']==['paleontology']
  if cat.strip() in a['catalogue_collisions'] and (cat,g)!=('1159','1271968507'):
   assert 'record' not in q and r['Atlas Target']=='Collection only';nonblank['atlasFallback']+=1
  else:assert q['record']==[cat] and r['Atlas Target']=='Specimen'
  if j:
   casecounts[lid,j]+=1;refs=evidence[lid,j];assert refs
   urls=[sources[k]['Source URL'] for k in refs]
   assert urls[0]==r['Primary Georeferencing Reference'] and ', '.join(refs)==r['Research Source IDs']
   nonblank['researchReferences']+=1
   if s!='Awaiting review':nonblank['reviewedWithEvidence']+=1
  else:assert s=='Awaiting review' and not r['Primary Georeferencing Reference']
  old=[o['decimalLatitude'],o['decimalLongitude'],o['coordinateUncertaintyInMeters']]
  assert old==[r['Original Latitude'],r['Original Longitude'],r['Original Uncertainty (m)']]==[d['originalDecimalLatitude'],d['originalDecimalLongitude'],d['originalCoordinateUncertaintyInMeters']]==[c['originalLat'],c['originalLon'],c['originalRadius']]
  z=[r['Recommended Latitude'],r['Recommended Longitude'],r['Recommended Uncertainty (m)']]
  assert z==[d['decimalLatitude'],d['decimalLongitude'],d['coordinateUncertaintyInMeters']]==[c['proposedLat'],c['proposedLon'],c['proposedRadius']]==[u['Latitude'],u['Longitude'],u['Radius (m)']]
  assert not (old[0] and z[0]) and not c['displacementM'] and not r['Coordinate Displacement (m)']
  if old[0]:nonblank['sourcePairs']+=1;assert cat=='76867'
  assert d['informationWithheld']==o['informationWithheld'] and d['dataGeneralizations']==o['dataGeneralizations']
  assert r['Google Maps']==u['Google Maps']
  if s=='Reviewed and resolved':
   assert j and d['geodeticDatum']=='EPSG:4326' and d['locationID']==lid and d['georeferenceSources']==' | '.join(urls)
   assert not o['informationWithheld'] and not o['dataGeneralizations']
   budget=costs[lid,j];assert z==[budget['Latitude'],budget['Longitude'],budget['Radius (m)']] and budget['Extent, components and assumptions']
   lat,lon,rad=map(float,z);assert -90<=lat<=90 and -180<=lon<=180 and rad>0 and math.isfinite(rad)
   radii.append(rad);geos[lat,lon,rad]+=1;points[lat,lon]+=1
   admin[lid].add((o['countryCode'],o['stateProvince'],o['county']))
   if lid in point:
    assert r['Google Maps']=='https://www.google.com/maps/search/?api=1&query='+','.join(z[:2]) and 'Suppress' not in r['Release Review']
    nonblank['mapURLs']+=1
   else:assert not r['Google Maps'] and 'Suppress' in r['Release Review']
   if r['Confidence']=='Low':nonblank['lowConfidenceProposals']+=1
  else:assert not any(z) and not r['Google Maps'] and not d['geodeticDatum']
 assert not [lid for lid in admin if len(admin[lid])>1],[(lid,admin[lid]) for lid in admin if len(admin[lid])>1][:15]
 assert n==84309 and len(ids)==m['total'] and status=={k:m['counts'][k] for k in status}
 assert len(radii)==m['counts']['Reviewed and resolved'] and nonblank['mapURLs']==m['exportedOccurrences']
 assert nonblank['reviewedWithEvidence']==m['fullyReviewed'] and nonblank['sourcePairs']==1
 assert conf==m['distributions']['confidence'] and res==m['distributions']['resolution'] and scope==m['distributions']['outcome']
 assert typesByStage['Reviewed and resolved']==m['counts']['types mapped'] and sum(typesByStage.values())==491
 assert all(sites[k]==int(x['Specimens']) and types[k]==int(x['Types']) for k,x in reg.items())
 assert len(sites)==len(reg)==m['registryRows'] and len(geos)==m['mappedAreas']
 assert set(evidence)==set(casecounts) and all(int(costs[k]['Records'])==v for k,v in casecounts.items())
 assert statistics.median(radii)==m['medianRadiusM'] and all(sum(r<=int(t) for r in radii)==v for t,v in m['thresholds'].items())
 assert set(k for k,x in reg.items() if x['Research status']!='Reviewed and resolved')<={r['Locality ID'] for r in collect('Unresolved_and_Priority_Review')}
 print('Validated records, evidence, coordinates, parents and map treatment.',status,nonblank,typesByStage,'County checks',issues[:24],flush=True)
 return dict(records=n,stages=status,typed=typesByStage,checks=nonblank,uniqueCentres=len(points),distinctRadiiAndCentres=len(geos),mappedJurisdictions=len(geo),mappedWithCountyField=issues,features=len(pts),evidencePairs=len(evidence),largestGroups=[dict(label=reg[k]['Verbatim locality'],records=v) for k,v in sites.most_common(10)])

def rowparts(z,name,table):
 parser=expat.ParserCreate(namespace_separator='|')
 prefix=b'';rest=b''
 with z.open(name) as f:
  while chunk:=f.read(1048576):
   parser.Parse(chunk,False)
   if not prefix:
    prefix,chunk=chunk.split(b'<x:sheetData>',1)
    assert b'state="frozen"' in prefix and b'xSplit="' in prefix
    assert f'defaultRowHeight="{table["defaultRowHeight"]}"'.encode() in prefix
   parts=(rest+chunk).split(b'</row>\n')
   rest=parts.pop()
   yield from parts
  parser.Parse(b'',True)
  assert b'<x:autoFilter ' in rest and b'BODYMARKER' not in rest
  yield rest
cells=re.compile(r'<c r="([A-Z]+)([0-9]+)" s="(\d+)"(?: t="([^"]+)")?>(?:<is><t xml:space="preserve">(.+?)</t></is>|(?:<f>(.+?)</f>)?<v>(.+?)</v>)</c>',re.S)
def decode(s):
 if '&' in s:s=unescape(s,{'&#13;':'\r'})
 if '_x005F_' in s:s=s.replace('_x005F_', '_')
 return s
def excel(work,book):
 data=json.loads((work/'layout.json').read_bytes());m=data['m']
 res={};tot=0;fcount=0;links=0
 with zipfile.ZipFile(book) as z:
  assert len(z.namelist())==len(set(z.namelist()))
  for name in z.namelist():
   if not re.fullmatch(r'xl/worksheets/sheet[2-9]\.xml',name):et.fromstring(z.read(name))
  assert [v.get('name') for v in et.fromstring(z.read('xl/workbook.xml')).find(N('sheets'))]==tabs
  st=et.fromstring(z.read('xl/styles.xml'))
  assert b'Helvetica Neue' in z.read('xl/styles.xml')
  xfs=st.find(N('cellXfs'))
  styles=len(xfs)
  number_formats={el.get('numFmtId'):el.get('formatCode') for el in st.iter(N('numFmt'))}
  summ=et.fromstring(z.read('xl/worksheets/sheet1.xml'))
  assert not summ.xpath('//*[@t="e"]')
  v={r.get('r'):r.findtext(N('v')) for r in summ.iter(N('c'))}
  for i,q in {9:m['counts']['Reviewed and resolved'],10:m['counts']['Reviewed but unresolved'],11:m['counts']['Awaiting review'],12:m['total'],13:m['fullyReviewed'],14:1,15:m['counts']['Reviewed and resolved'],16:sum(m['proposedConfidence'][k] for k in m['proposedConfidence'] if k in ('Very high','High','Moderate')),17:m['counts']['mapped release hold'],18:m['distributions']['outcome'].get('Georeferenced to parent locality',0),24:m['counts']['types mapped'],33:m['medianRadiusM']}.items():
   if m.get('reconciliation') and i in (17,18):
    q=m['counts']['new G' if i==17 else 'changed G']
   assert float(v['C'+str(i)])==q,(i,v['C'+str(i)],q)
  for i in [*range(9,25),*range(27,33),*range(40,46)]:assert abs(float(v['D'+str(i)])-float(v['C'+str(i)])/m['total'])<1e-10
  assert int(v['I30'])==m['registryRows'] and int(v['I37'])==m['exportedOccurrences']
  for t in data['sheets']:
   ix=t['i'];fname=f'xl/worksheets/sheet{ix+1}.xml'
   rel=f'xl/worksheets/_rels/sheet{ix+1}.xml.rels'
   targets={r.get('Id'):r.get('Target') for r in et.fromstring(z.read(rel))} if rel in z.namelist() else {}
   expected={};ct=0;fn=0;ncol=len(t['widths']);rows=rowparts(z,fname,t);cs={col(i+1):i for i in range(ncol)}
   format_columns={int(j):mode for j,mode in t['formats'].items()}
   numeric_fields=Counter()
   heights=Counter()
   csvpath=(work/'dictionary.csv' if ix==8 else F if ix==7 else op(names[ix]))
   with csvpath.open('r',encoding='utf-8-sig',newline='') as inp:
    for n,orig in enumerate(csv.reader(inp,strict=True),1):
     xml=next(rows).decode()
     assert xml.startswith('<row r="'+str(n)+'"') and len(orig)==ncol
     height=re.search(r' ht="(\d+)"',xml[:xml.index('>')])
     height=int(height[1]) if height else t['defaultRowHeight']
     if n==1:assert height==t['headerHeight']
     elif ix==7:assert height==t['defaultRowHeight']
     elif ix==1:assert height in (14,26)
     if n>1:heights[height]+=1
     cur=['']*ncol
     for c,no,sty,k,s,f,val in cells.findall(xml):
      assert no==str(n) and int(sty)<styles
      pos=cs[c];addr=c+no
      mode=format_columns.get(pos+1) if n>1 else None
      numeric_value=cell_value(orig[pos],mode)
      if k=='inlineStr':
       assert numeric_value is None,(ix,addr,orig[pos],mode)
       q=decode(s)
       if n>1 and str(pos+1) in t['links'] and orig[pos].startswith(('http:','https:','10.')):
        expected[addr]=orig[pos] if orig[pos].startswith('http') else 'https://doi.org/'+orig[pos];q=orig[pos]
      elif k=='str':
       assert n>1 and ix==1 and c in ('P','Q','R','S')
       a=re.fullmatch(r'HYPERLINK\("([^"]+)","([^"]+)"\)',decode(f));assert a and a.group(2)==val
       q=a.group(1);fn+=1
      else:
       assert not k and not f and numeric_value==val,(ix,addr,orig[pos],val,mode)
       if mode=='date':
        assert number_formats[xfs[int(sty)].get('numFmtId')]=='yyyy-mm-dd'
        serial=int(val)
        q=(excel_epoch+datetime.timedelta(days=serial+(serial<60))).isoformat()
       else:q=val
       numeric_fields[t['fields'][pos]]+=1
      assert not cur[pos];cur[pos]=q;ct+=1
     assert cur==orig,(ix,n,[(j,x[:50],y[:50]) for j,(x,y) in enumerate(zip(cur,orig)) if x!=y][:3])
    suffix=next(rows).decode()
    assert n==t['rows'] and next(rows,None) is None and f'ref="A1:{col(ncol)}{n}"' in suffix
    actual={addr:targets[k] for addr,k in re.findall('<x:hyperlink ref="([^"]+)" r:id="([^"]+)"',suffix)}
    assert actual==expected and len(actual)<65530
    if ix==1:assert fn+len(actual)==2*m['total']+m.get('externalMapLinks',m['exportedOccurrences'])+m['counts']['independent research']
    res[t['tab']]=dict(records=n-1,columns=ncol,populatedCells=ct,linkFormulas=fn,
                       nativeLinks=len(actual),numericCells=dict(numeric_fields),rowHeights=dict(heights))
    tot+=ct;fcount+=fn;links+=len(actual)
    print('Matched',t['tab'],n-1,'records',ct,'nonempty cells incl header',flush=True)
 return dict(summary='Summary count and share caches reconciled, chart XML parsed',tables=res,populatedCells=tot,linkFormulas=fcount,relationshipLinks=links)
def run(work,install):
 path=work/'review.xlsx'
 m=json.loads((RES/'progress_manifest.json').read_bytes())
 layout=json.loads((work/'layout.json').read_bytes())['m']
 for k in ('quality','outputs','workbookSHA256'):m.pop(k,None);layout.pop(k,None)
 assert all(m[k]==v for k,v in layout.items())
 b=audit()
 b['workbook']=excel(work,path)
 b.update(date=DAY,inputSHA256=sha(F),workbookBytes=path.stat().st_size,workbookSHA256=sha(path),limitations='Geographic and documentary interpretation is provisional. No curator approval or exhaustive external URL retest. XML and values tested without a desktop Excel round trip.')
 assert b['inputSHA256']==HASH
 dump(work/'verification.json',b)
 if install:
  dest=op('Georeferencing_Review','xlsx');t=dest.with_suffix('.xlsx.part')
  shutil.copyfile(path,t);assert sha(t)==b['workbookSHA256']
  t.replace(dest);assert sha(dest)==b['workbookSHA256']
  dump(RES/'verification.json',b)
  m.update(quality='All CSV, workbook, link, ledger, input and geometry consistency tests passed. External interpretation and institutional review open.',outputs='Review workbook, CSV and GeoJSON generated and checked',workbookSHA256=b['workbookSHA256'])
  dump(RES/'progress_manifest.json',m)
 print('PASS',b['workbookSHA256'],b['workbookBytes'],'bytes',flush=True)
if __name__=='__main__':run(Path(sys.argv[1]),'--install' in sys.argv)
