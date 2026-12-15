from fetch import fetch,r
from pathlib import Path
import sys,pypdfium2 as pdf
p='historical_maps/Columbiana_1994.pdf'
fetch('https://prd-tnm.s3.amazonaws.com/StagedProducts/Maps/HistoricalTopo/PDF/OH/24000/OH_Columbiana_226427_1994_24000_geo.pdf',p)
pg=pdf.PdfDocument(r/'evidence'/p)[0]
print(pg.get_size())
im=pg.render(scale=1.5).to_pil();print(im.size);w,h=im.size
im.crop((int(w*.46),0,int(w*.95),round(h*.52))).resize((855,1060)).save(Path(sys.argv[1])/'coal.png')
