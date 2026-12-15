from pathlib import Path
import urllib.request as req,urllib.parse as par,json,sys,hashlib
r=Path(__file__).resolve().parents[1]
base='https://gis.blm.gov/arcgis/rest/services/Cadastral/BLM_Natl_PLSS_CadNSDI/MapServer/'
tiger='https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Places_CouSub_ConCity_SubMCD/MapServer/'
def fetch(url,fn,params={}):
 if params:url+='?'+par.urlencode(params)
 p=r/'evidence'/fn
 if not p.exists():
  raw=req.urlopen(url,timeout=45).read()
  if fn.endswith('.json'):
   d=json.loads(raw)
   if 'error' in d:raise Exception(d['error'])
   assert 'features' not in d or d['features'],raw[:280]
  elif fn.endswith('.pdf'):assert raw.startswith(b'%PDF')
  p.write_bytes(raw)
  p.with_suffix(p.suffix+'.source.txt').write_text(url+'\n'+hashlib.sha256(raw).hexdigest()+'\n',encoding='utf8')
 print(fn,p.stat().st_size)
 if fn.endswith('.json'):return json.loads(p.read_bytes())
if __name__=='__main__':
 for url,fn in [('https://www.app.pan.pl/archive/published/app67/app009012021.pdf','publications/Hanneman_2022.pdf'),(base+'?f=json','geographic_sources/BLM_layers.json'),(tiger+'?f=json','geographic_sources/TIGER_layers.json')]:
  try:
   j=fetch(url,fn)
   if j:print([(x['id'],x['name']) for x in j['layers'][:14]])
  except Exception as e:print(str(e)[:200])
