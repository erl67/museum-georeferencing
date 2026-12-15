"""Stream the full scientific tables into the formatted Artifact Tool workbook."""
from assess import *
from xml.sax.saxutils import escape
from functools import lru_cache
import zipfile,shutil,tempfile,math
from lxml import etree as et
from urllib.parse import urlparse
from collections import Counter
S='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PK='http://schemas.openxmlformats.org/package/2006/relationships'
N=lambda k:'{'+S+'}'+k
def col(i):
 c=''
 while i:
  i,j=divmod(i-1,26);c=chr(65+j)+c
 return c
def clean(v):
 return escape(re.sub(r'_([xX][0-9a-fA-F]{4}_)',r'_x005F_\1',v)).replace('\r','&#13;')
def literal(addr,s,v):
 assert len(v)<=32767
 return f'<c r="{addr}" s="{s}" t="inlineStr"><is><t xml:space="preserve">{clean(v)}</t></is></c>'
def numeric(addr,s,v):
 return f'<c r="{addr}" s="{s}"><v>{v}</v></c>'
def prepare_raw(work):
 from layout import integer_token
 check()
 out=work/'source_rows.xml'
 n=0;maxlen=co.Counter();risk=co.Counter();mismatch=[];bad=[]
 with F.open(encoding='utf-8-sig',newline='') as f, out.open('w',encoding='utf-8',newline='') as h:
  rr=csv.reader(f,strict=True);head=next(rr);cc=[col(i+1) for i in range(len(head))]
  keys={k:head.index(k) for k in ['catalogNumber','occurrenceID','gbifID','verbatimLocality','typeStatus']}
  for x,row in enumerate(rr,2):
   n+=1;cells=[];assert len(row)==len(head)
   for i,v in enumerate(row):
    if not v:continue
    if v[0] in '=+-@' and not re.fullmatch(r'-?[0-9]+([.][0-9]+)?',v):risk[head[i]]+=1
    assert not re.search('[\x00-\x08\x0b\x0c\x0e-\x1f]',v)
    if len(v)>maxlen[i]:maxlen[i]=len(v)
    addr=cc[i]+str(x)
    if i==keys['catalogNumber']:
     cell=numeric(addr,'RAWCATSTYLE',v) if integer_token(v) else literal(addr,'RAWCATSTYLE',v)
    else:
     cell=literal(addr,'RAWSTYLE',v)
    cells.append(cell)
   a=row[keys['catalogNumber']];b=row[keys['occurrenceID']].rsplit(':',1)[-1]
   if a!=b:mismatch.append([x,*[row[k] for k in keys.values()],'spacing' if a.replace(' ','')==b.replace(' ','') else 'substantive'])
   h.write(f'<row r="{x}">'+''.join(cells)+'</row>\n')
 assert n==84309
 save(RES/'identifier_audit.csv',['sourceRow',*keys,'comparison'],mismatch)
 print('Safe literal strings. Potentially formula-like input by column',risk,'Longest field',max(maxlen.values()),'ID suffix differences',Counter(l[-1] for l in mismatch))
 raw_widths={'gbifID':14,'catalogNumber':14,'occurrenceID':28,'verbatimLocality':34,'scientificName':28}
 dump(work/'raw.json',{'hash':HASH,'rows':n,'bytes':out.stat().st_size,'header':head,
  'sample':[[v for v in d.values()] for d in __import__('itertools').islice(rows(),3)],
  'width':[raw_widths.get(k,max(11,min(23,max(len(k)+2,maxlen[i]+2)))) for i,k in enumerate(head)]})
 print('Source prepared',n,out.stat().st_size)
def linkval(v,j,ix,row):
 if not v:return ('','')
 if ix==1:label={16:'Google Maps',17:('Atlas' if row[33]=='Specimen' else 'Atlas collection'),18:'GBIF',19:'Primary source'}[j]
 elif ix==2:label={15:'Google Maps',16:'Evidence'}[j]
 elif ix==3:
  label='Open source' if j==5 else 'DOI'
  if j==6 and not v.startswith('http'):
   if not v.startswith('10.'):return (v,'')
   v='https://doi.org/'+v
 else:raise ValueError
 assert v.startswith(('http://','https://')) and '"' not in v and '\n' not in v,v
 return label,v
def xml(b):return et.tostring(b,encoding='UTF-8',xml_declaration=True)
def assemble(work):
 from review import op
 from layout import names,cell_value,row_height
 d=json.loads((work/'layout.json').read_bytes())
 assert d['m']==json.loads((RES/'progress_manifest.json').read_bytes())
 source=work/'format.xlsx'
 pending=work/'combined.tmp'
 with zipfile.ZipFile(source) as zin,zipfile.ZipFile(pending,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=3,allowZip64=True) as z:
  for fname in zin.namelist():
   if not re.fullmatch(r'xl/worksheets/sheet[2-9]\.xml',fname):
    z.writestr(fname,zin.read(fname))
  for t in d['sheets']:
   ix=t['i'];n=t['rows'];name=f'xl/worksheets/sheet{ix+1}.xml'; sh=et.fromstring(zin.read(name))
   cellgrid=sh.find(N('sheetData'));ncol=len(t['widths']);nrow=cellgrid[0]
   fields=t['fields'];letters=[col(j+1) for j in range(ncol)]
   styles={c.get('r')[:-1]:c.get('s','0') for c in cellgrid[1]}
   st=[styles[x] for x in letters]
   headstyles=[c.get('s','0') for c in nrow]
   assert len(st)==len(headstyles)==ncol,(ix,len(st),len(headstyles),ncol)
   edge=f'{letters[-1]}{n}';frz=2 if ix in (1,2,4,5,6) else 1
   pane=sh.find('.//'+N('pane'));pane.set('xSplit',str(frz));pane.set('topLeftCell',letters[frz]+'2');pane.set('activePane','bottomRight')
   view=sh.find('.//'+N('sheetView'));view.set('zoomScale','90' if ncol>10 else '100')
   sh.find(N('sheetFormatPr')).set('defaultRowHeight',str(t['defaultRowHeight']))
   for dim in sh.findall(N('dimension')):sh.remove(dim)
   sh.insert(sh.index(sh.find(N('sheetViews'))),et.Element(N('dimension'),ref='A1:'+edge))
   for r in list(cellgrid):cellgrid.remove(r)
   cellgrid.text='DATABODYMARKER'
   at=sh.index(cellgrid)+1
   sh.insert(at,et.Element(N('autoFilter'),ref='A1:'+edge));at+=1
   for cf in sh.findall(N('conditionalFormatting')):
    mark='D' if ix==1 else 'F';cf.set('sqref',mark+'2:'+mark+str(n))
    for fr in cf:
     for x in list(fr):fr.remove(x)
     fr.set('type','expression');fr.attrib.pop('operator',None)
     target=fr.attrib.pop('text')
     et.SubElement(fr,N('formula')).text=f'NOT(ISERROR(SEARCH("{target}",{mark}2)))'
    at+=1
   # Substantive URLs get native relationships. Computed specimen links are formulas to avoid Excel's per-sheet link cap.
   links=et.Element(N('hyperlinks'),nsmap={'r':R});links.text='LINKBODYMARKER';sh.insert(at,links)
   xb=xml(sh).replace(b'<x:worksheet ',b'<x:worksheet xmlns="'+S.encode()+b'" ',1)
   prefix,suffix=xb.split(b'DATABODYMARKER')
   targets={};refs=[]
   rel=et.Element('{'+PK+'}Relationships',nsmap={None:PK})
   linkcols={int(v) for v in t['links']}
   formats={int(j):mode for j,mode in t['formats'].items()}
   with z.open(name,'w') as w:
    w.write(prefix)
    hh=t['headerHeight']
    head=''.join(literal(letters[j]+'1',headstyles[j],v) for j,v in enumerate(fields))
    w.write(f'<row r="1" ht="{hh}" customHeight="1">{head}</row>\n'.encode())
    if ix==7:
     cat_idx=fields.index('catalogNumber')
     text_styles=set(st[:cat_idx]+st[cat_idx+1:])
     assert len(text_styles)==1 and st[cat_idx] not in text_styles
     text_style=text_styles.pop().encode()
     cat_style=st[cat_idx].encode()
     with (work/'source_rows.xml').open('rb') as raw:
      for line in raw:
       line=line.replace(b' s="RAWSTYLE" t="inlineStr"><is>',b' s="'+text_style+b'" t="inlineStr"><is>')
       line=line.replace(b' s="RAWCATSTYLE" t="inlineStr"><is>',b' s="'+cat_style+b'" t="inlineStr"><is>')
       w.write(line.replace(b' s="RAWCATSTYLE"><v>',b' s="'+cat_style+b'"><v>'))
    else:
     src=op(names[ix]) if ix!=8 else work/'dictionary.csv'
     with src.open(encoding='utf-8-sig',newline='') as inp:
      rr=csv.reader(inp);assert next(rr)==fields
      for pos,row in enumerate(rr,2):
       assert len(row)==ncol,(pos,len(row))
       cells=[]
       for j,v in enumerate(row,1):
        if not v:continue
        addr=letters[j-1]+str(pos);style=st[j-1]
        if (value:=cell_value(v,formats.get(j))) is not None:
         cells.append(numeric(addr,style,value))
        elif j in linkcols:
         label,url=linkval(v,j,ix,row)
         if ix==1 and (j in (16,17,18) or (j==19 and len(url)<250)):
          assert len(url)<255
          f='HYPERLINK("'+url+'","'+label+'")'
          cells.append(f'<c r="{addr}" s="{style}" t="str"><f>{escape(f)}</f><v>{label}</v></c>')
         else:
          if url:
           if url not in targets:
            rid='rId'+str(len(targets)+1);targets[url]=rid
            et.SubElement(rel,'{'+PK+'}Relationship',Id=rid,Type=R+'/hyperlink',Target=url,TargetMode='External')
           refs.append(f'<x:hyperlink ref="{addr}" r:id="{targets[url]}"/>')
          cells.append(literal(addr,style,label))
        else:
         cells.append(literal(addr,style,v))
       h=row_height(row,t)
       height=f' ht="{h}" customHeight="1"' if h!=t['defaultRowHeight'] else ''
       w.write((f'<row r="{pos}"{height}>'+''.join(cells)+'</row>\n').encode())
      assert pos==n,(ix,pos,n)
    if refs:
     assert len(refs)<65530
     suffix=suffix.replace(b'LINKBODYMARKER',''.join(refs).encode())
    else:suffix=re.sub(rb'<x:hyperlinks[^>]*>LINKBODYMARKER</x:hyperlinks>',b'',suffix)
    assert b'BODYMARKER' not in suffix
    w.write(suffix)
   if refs:z.writestr(f'xl/worksheets/_rels/sheet{ix+1}.xml.rels',xml(rel))
   print('Written',ix+1,t['tab'],n,'rows including header, fixed links',len(refs),flush=True)
 os.replace(pending,work/'review.xlsx')
if __name__=='__main__':
 w=Path(sys.argv[1])
 if '--original' in sys.argv:prepare_raw(w)
 else:assemble(w)
