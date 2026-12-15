"""Display only approved-for-internal-map point-radius estimates as geodesic circles."""
from review import *
import pyproj
import numpy as np
import shapely as sh
from collections import defaultdict
from shapely.geometry import Polygon,Point
def outlines():
 check()
 m=json.loads((RES/'progress_manifest.json').read_bytes())
 points=json.loads(op('Georeferences','geojson').read_bytes())['features']
 by_id={p['id']:p for p in points}
 assert len(points)==len(by_id)==m['mappedFeatures']
 groups=defaultdict(list);count=0;held=set()
 with op('Locality_Registry').open(encoding='utf-8-sig',newline='') as f:
  for r in csv.DictReader(f):
   k=r['Locality ID']
   if not r['Google Maps']:
    assert k not in by_id
    if r['Latitude']:held.add((float(r['Longitude']),float(r['Latitude'])))
    continue
   o=by_id[k];xy=o['geometry']['coordinates'];radius=o['properties']['radiusM']
   assert radius==float(r['Radius (m)'])>0 and xy==[float(r['Longitude']),float(r['Latitude'])]
   groups[(*xy,radius)].append(k);count+=int(r['Specimens'])
 assert count==m['exportedOccurrences'] and not held.intersection((x,y) for x,y,r in groups)
 geod=pyproj.Geod(ellps='WGS84');out=[];largest=0.;vmax=0.;pairs=[]
 for (x,y,r),ids in sorted(groups.items()):
  # Counterclockwise azimuths. The circle is an explanatory overlay, not a feature footprint.
  n=360
  xx,yy,_=geod.fwd(np.full(n,x),np.full(n,y),-np.arange(n,dtype=float),np.full(n,r,dtype=float))
  coords=np.column_stack((np.round(xx,7),np.round(yy,7))).tolist();coords.append(coords[0])
  g=Polygon(coords)
  assert g.is_valid and g.exterior.is_ccw and g.contains(Point(x,y))
  arr=np.array(coords)
  for a in (arr[:-1],(arr[:-1]+arr[1:])/2):
   distance=geod.inv(np.full(n,x),np.full(n,y),a[:,0],a[:,1])[2]
   delta=float(abs(distance-r).max());largest=max(largest,delta)
   if np.array_equal(a,arr[:-1]):vmax=max(delta,vmax)
   assert delta<max(.02,r*.0001),(delta,x,y,r)
  k='U-'+hashlib.sha256(json.dumps([x,y,r]).encode()).hexdigest()[:12].upper()
  ids=sorted(ids)
  total=sum(by_id[j]['properties']['recordCount'] for j in ids)
  out.append(dict(type='Feature',id=k,geometry=dict(type='Polygon',coordinates=[coords]),properties=dict(radiusM=r,centreLongitude=x,centreLatitude=y,interpretedUnits=len(ids),records=total,localityIDs=ids,use='Internal only. Approximate uncertainty circle. Not a surveyed boundary.')))
  pairs.extend([k,j,by_id[j]['properties']['recordCount'],r] for j in ids)
 assert len(set(f['id'] for f in out))==len(out) and sum(t['properties']['records'] for t in out)==count
 save(RES/'circle_index.csv',['circleID','localityID','records','radiusM'],pairs)
 shapeout=op('Uncertainty_Circles','geojson')
 write(shapeout,json.dumps(dict(type='FeatureCollection',name='CM VP horizontal uncertainties, internal visualization only',features=out),ensure_ascii=False))
 readback=json.loads(shapeout.read_bytes())
 assert readback['features']==out
 # Independent repeat of the map fit based on the preserved nine paired controls.
 site=next(c for c in json.loads((B/'east.json').read_text(encoding='utf-8-sig'))['cases'] if c['name'].startswith('Red Hot'))
 a=np.array(re.findall(r'(\d+),(\d+)→(\d+),(\d+)',site['budget']),dtype=float)
 assert a.shape==(9,4)
 ctrl=np.c_[a[:,:2],np.ones(9)];observed=a[:,2:]
 transform,_,rank,_=np.linalg.lstsq(ctrl,observed,rcond=None);assert rank==3
 residual=np.linalg.norm(ctrl@transform-observed,axis=1)*24000*.0254/(4*72)
 target=([366,800,1]@transform+[2600,520])/4
 rms=float(np.sqrt(np.mean(residual**2)));maximum=float(residual.max())
 assert np.allclose(target,[830.98,333.35],atol=.01) and abs(rms-11.7)<.05 and abs(maximum-19.7)<.05
 results=dict(features=len(out),recordCount=count,registryIDs=len(points),omittedCentres=len(held),mapHoldOverlap=0,verticesPerRing=n,maxRadiusDeviationAtVerticesM=round(vmax,4),maxRadiusDeviationIncludingMidpointsM=round(largest,4),redHotFit=dict(controlPairs=9,source='E17',target='E18',mapScale=24000,pxPerPt=4,RMSm=rms,maxResidualM=maximum,transferredSymbolPt=target.tolist(),limitation='Control transcription and the parcel assumption require independent field or archival verification.'))
 print(json.dumps(results,indent=1))
 dump(RES/'spatial_verification.json',results)
if __name__=='__main__':outlines()
