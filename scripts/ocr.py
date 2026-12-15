"""Targeted local inspection of public OCR. Does not duplicate volumes."""
import re,urllib.request as u,sys
for volume in sys.argv[1:]:
 url='https://archive.org/download/annalsofcarnegi'+volume+'carn/annalsofcarnegi'+volume+'carn_djvu.txt'
 try: doc=u.urlopen(url,timeout=32).read().decode('utf8')
 except Exception as e:print(e);continue
 t=re.sub(r'\s+',' ',doc)
 print(volume,len(t))
 hits=list(re.finditer(r'\bK[\-– ]6\b|\bBordermine\b|\bK6\b',t,re.I))
 print(len(hits))
 for m in hits[:12]:print(t[m.start()-115:m.end()+145])
