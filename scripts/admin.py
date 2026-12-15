from measure import *
from shapely import STRtree
states=dict(zip('30 56 49 46 31 24 39 42 28 51 54 08 47 21 19 20 06 41 34 35 48 38 40 18'.split(),'Montana|Wyoming|Utah|South Dakota|Nebraska|Maryland|Ohio|Pennsylvania|Mississippi|Virginia|West Virginia|Colorado|Tennessee|Kentucky|Iowa|Kansas|California|Oregon|New Jersey|New Mexico|Texas|North Dakota|Oklahoma|Indiana'.split('|')))
states.update(dict(zip('01 02 04 05 09 10 12 13 15 16 17 22 23 25 26 27 29 32 33 36 37 44 45 50 53 55'.split(),'Alabama|Alaska|Arizona|Arkansas|Connecticut|Delaware|Florida|Georgia|Hawaii|Idaho|Illinois|Louisiana|Maine|Massachusetts|Michigan|Minnesota|Missouri|Nevada|New Hampshire|New York|North Carolina|Rhode Island|South Carolina|Vermont|Washington|Wisconsin'.split('|'))))
def files():
 for p in sorted((BASE/'evidence/geographic_sources').glob('counties*.json')):
  for f in json.loads(p.read_bytes())['features']:
   t=f['properties']
   yield shape(f['geometry']),states[t['STATE']],t['NAME'],t['GEOID']
def assess():
 areas=list(files());geoms=[r[0] for r in areas];ix=STRtree(geoms)
 euro=[(shape(ft['geometry']),ft['properties']) for ft in json.loads((BASE/'evidence/geographic_sources/eurostat.json').read_bytes())['features']]
 world=[(shape(ft['geometry']),ft['properties']) for ft in json.loads((BASE/'evidence/geographic_sources/ne_world.json').read_bytes())['features']]
 sites={}
 for x in csv.DictReader((OUT/(F.stem+'_Locality_Registry.csv')).open(encoding='utf-8-sig')):
  if not x['Latitude']:continue
  lat,lon=float(x['Latitude']),float(x['Longitude'])
  found=ix.query(Point(lon,lat),predicate='intersects')
  county=' / '.join(areas[i][2] for i in found)
  states_=' / '.join(areas[i][1] for i in found)
  expected=x['Source geography'].split(' • ')
  ok='Outside coverage'
  if expected[0]=='US':
   stated=expected[1] if len(expected)>1 else ''
   implied={'THOUSAND CREEK':'Nevada','WHITE COMB, UALP 6':'Arizona','RED DESERT AREA':'Wyoming','HOBACK BASIN':'Wyoming'}.get(x['Verbatim locality'].split(' | ')[-1])
   ok='In state' if stated and stated in states_.split(' / ') else ('In inferred state' if not stated and implied in states_.split(' / ') else 'CHECK')
   if ok=='CHECK' and x['Verbatim locality']=='USA | MARYLAND | CALVERT CLIFFS, CHESAPEAKE BAY' and stated=='Maryland':
    from shapely.ops import nearest_points
    pt=Point(lon,lat)
    land=next(poly for poly,_,_,code in areas if code=='24009')
    a0,a1=nearest_points(pt,land)
    gap=geo((a0.x,a0.y),(a1.x,a1.y))
    fix=geo((lon,lat),(-76.5141201,38.5251223))
    if gap<50 and fix<25 and float(x['Radius (m)'])>gap+fix:
     ok='Cliff on generalized shore'
     states_='Maryland, GNIS 591804'
     county=f'Calvert County, {gap:.1f} m to generalized shore and {fix:.1f} m to GNIS cliff'
  if expected[0] in ('DE','IT','ES','FR','CH','CZ','AT','PL','MT','EE','BE','GR','HU','IE','NL'):
   regions=[pr for poly,pr in euro if poly.covers(Point(lon,lat))]
   states_=' / '.join(pr['NAME_LATN'] for pr in regions);county=' / '.join(pr['NUTS_ID'] for pr in regions)
   ok='In country, NUTS2 check' if ('EL' if expected[0]=='GR' else expected[0]) in [pr['CNTR_CODE'] for pr in regions] else 'CHECK'
  if expected[0]=='CA' and 'SAINT ELZEAR' in x['Verbatim locality']:
   ok='Within provincial plan bounds' if (48+13/60<=lat<=48+19/60 and -65-25/60<=lon<=-65-17/60) else 'CHECK'
   states_='Québec, J2 (bounds)';county='Bonaventure area'
  if expected[0]=='ES' and 'Soria' in expected:
   if not poly('Soria').covers(Point(lon,lat)):ok='CHECK'
   county+=' / ES417 Soria'
  if expected[0]=='BR' and 'RIACHO DOCE' in x['Verbatim locality'].upper():
   ok='In Maceió, IBGE' if poly('maceio').covers(Point(lon,lat)) else 'CHECK'
   states_='Alagoas';county='Maceió'
  if expected[0]=='AQ':
   polar={'FALSE ISLAND NORTH':(-63.925,-57.34167),'VEGA ISLAND: SANDWICH BLUFF':(-63.83333,-57.55),'WEST CAPE LAMB':(-63.9,-57.61667),'COCKBURN ISLAND PLESIOSAUR':(-64.2,-56.85)}
   y0,x0=polar[x['Verbatim locality'].split(' | ')[-1]]
   gap=geo((lon,lat),(x0,y0))
   ok='Antarctic gazetteer' if gap<5000 and gap<=float(x['Radius (m)']) else 'CHECK'
   states_='Antarctic Peninsula islands (D190, D192)'
   county='Gazetteer separation '+str(round(gap))+' m'
  if ok=='Outside coverage' or not expected[0]:
   codes=[q['iso'] for z,q in world if z.covers(Point(lon,lat))]
   target=expected[0] or ('CZ' if 'WEISSENBERG' in x['Verbatim locality'] else 'US' if x['Verbatim locality'] in ('','UNKNOWN','SAGE CREEK','PIRIOLE 2, V3425') else '')
   ok='Natural Earth country' if target in codes else 'CHECK'
   if not states_:states_=' / '.join(codes)
   if target=='US' and not found.size:ok='CHECK'
   implied={'PIRIOLE 2, V3425':'California','SAGE CREEK':'Montana'}.get(x['Verbatim locality'])
   if implied and implied not in states_.split(' / '):ok='CHECK'
  key=(x['Locality ID'],x['Verbatim locality'],x['Specimens'],lat,lon,expected[0],expected[1] if len(expected)>1 else '',states_,county,ok)
  sites[key]=x['Interpreted locality']
 save(RES/'jurisdiction_checks.csv',['ID','locality','rows','lat','lon','country','stated','regionByPolygon','countyOrNUTS2','result','interpreted'],[(*k,v) for k,v in sites.items()])
 print('STATES',co.Counter(k[-1] for k in sites))
 print('CHECK',[(k[1],k[6:9])for k in sites if k[-1]=='CHECK'][:16])
 print('Geography',sorted(set((k[6],k[8]) for k in sites))[:55])
 controls=[]
 for p in (BASE/'evidence/geographic_sources').glob('verify_*.json'):
  g=poly(p.stem)
  pts=sorted(set((k[3],k[4]) for k in sites if g.distance(Point(k[4],k[3]))<.025))
  for y,x in pts:
   ll=g.bounds
   ds=[geo((x,y),(a,b)) for a in (ll[0],ll[2]) for b in (ll[1],ll[3])]
   controls.append([p.stem[7:],y,x,round(max(ds),1),g.covers(Point(x,y)),', '.join(f'{v:.6f}' for v in ll)])
 save(RES/'independent_section_checks.csv',['BLM section','nearby proposal latitude','longitude','farthest box corner m','centre within section','bounds W S E N'],controls)
 print('Survey checks',[(k[0],k[1],k[3]) for k in controls][:20])
if __name__=='__main__':assess()
