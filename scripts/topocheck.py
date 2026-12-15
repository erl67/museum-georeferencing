from fetch import fetch,r
from pathlib import Path
import sys,pypdfium2 as pdf
from PIL import Image
w=Path(sys.argv[1])
tiles=[]
for name in ('Wileyville','Littleton'):
 p=f'historical_maps/WV_{name}_2014.pdf'
 fetch('https://prd-tnm.s3.amazonaws.com/StagedProducts/Maps/USTopo/PDF/WV/WV_'+name+'_20140214_TM_geo.pdf',p)
 pg=pdf.PdfDocument(r/'evidence'/p)[0];print(name,pg.get_size());im=pg.render(scale=1.5).to_pil()
 a,b=im.size;x0=int(a*.66) if name=='Wileyville' else 0
 tiles.append(im.crop((x0,round(b*.66),x0+int(a*.34),round(b*.935))))
o=Image.new('RGB',(sum(a.width for a in tiles),tiles[0].height),'white')
o.paste(tiles[0]);o.paste(tiles[1],(tiles[0].width,0));o.save(w/'ridge.png')
