"""Map final CSVs to nine working sheets. Large row blocks are written as sparse XML."""
from review import *
from textwrap import wrap
from functools import lru_cache
tabs=['Summary','Specimen Review','Locality Registry','Research Sources','Evidence Associations','Uncertainty Analysis','Unresolved and Priority Review','Original Data','Methodology and Data Dictionary']
names=['','Georeferencing_Review','Locality_Registry','Research_Sources','Evidence_Associations','Uncertainty_Analysis','Unresolved_and_Priority_Review','raw','dictionary']
widths=[[],[13,29,10,29,14,20,35,35,16,16,17,13,13,16,16,13,16,12,19,19,29,39,17,17,15,10,13,29,17,24,36,36,23,15,25,24,13,16,19,16,18,28,29,12,15,16,15,10,15,17,31,13,13,12,35,13,23,22,20],
 [16,16,35,26,35,21,21,12,9,12,12,12,14,23,13,16,20,30,40,43,35,36,19,30,32,13,13,12,17,29],
 [11,42,30,14,13,10,34,44,31,30,13],[16,16,11,11,20,32,40,40,33,14],
 [16,16,34,11,31,50,12,20,14,29,22,12,12],
 [19,16,10,9,34,30,38,38,14,21,36,20,23],[],[20,29,70]]
number={1:[9,10,11,12,13,14,15,26],2:[8,9,10,11,12,26,27,28],4:[4],5:[4,7,12,13],6:[3,4]}
degrees={1:[9,10,12,13],2:[10,11],5:[12,13]}
links={1:{16:'Google Maps',17:'Atlas',18:'GBIF',19:'Primary source'},2:{15:'Google Maps',16:'Evidence'},3:{5:'Open source',6:'DOI'}}
integer_fields={'Catalogue Number','catalogNumber','Catalogue scope','Example catalogue','Publication year'}
date_fields={'Event Date','Review Date','Accessed'}
body_height=14
header_heights={1:38,2:28,3:28,4:28,5:28,6:28,7:38,8:22}
wrap_limits={1:{2:2,4:2,5:2,6:2,7:2,8:2},2:{3:2,4:2,5:2,7:2,18:2,19:2,20:2,21:2,22:2,24:2,30:2},
             3:{2:3,3:2,7:3,8:3,9:2,10:2},4:{6:2,7:3,8:3,9:3},5:{3:2,5:3,6:3,10:2},
             6:{5:2,6:2,7:3,8:3,11:2},8:{2:2,3:8}}
excel_epoch=date(1899,12,30)
first_excel_date=date(1900,3,1)  # Avoid Excel's fictitious 1900 leap day.

def integer_token(value):
 return re.fullmatch(r'0|[1-9][0-9]{0,14}',value) is not None

@lru_cache(maxsize=4096)
def date_serial(value):
 if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}',value):return None
 try:
  parsed=date.fromisoformat(value)
 except ValueError:
  return None
 if parsed<date(1900,1,1):return None
 return (parsed-excel_epoch).days-int(parsed<first_excel_date)

def cell_value(value,mode):
 """Return the Excel numeric payload when the source token can be preserved."""
 if mode=='integer' and integer_token(value):return value
 if mode=='date':
  serial=date_serial(value)
  return None if serial is None else str(serial)
 if mode=='number' and value:
  assert math.isfinite(float(value))
  return value
 return None

@lru_cache(maxsize=8192)
def line_count(value,width,limit):
 if not value:return 1
 # Working widths are measured in digits. Mixed-case prose usually fits more characters.
 chars=max(1,int(width*(1.09 if value.isupper() else 1.26))-1)
 lines=sum(max(1,len(wrap(line,width=chars))) for line in value.splitlines())
 return max(1,min(lines,limit))

def row_height(row,sheet):
 limits=sheet['wrapLimits']
 lines=max((line_count(row[int(j)-1],sheet['widths'][int(j)-1],cap) for j,cap in limits.items()),default=1)
 return body_height+12*(lines-1)

def dictionary(m):
 out=[['Topic','Field or term','Interpretation and use']]
 def add(a,b,c):out.append([a,b,c])
 add('Scope','Internal review, 14 December 2026','All occurrences have a geographic decision. Filter by Review Stage and Confidence. Confirm the radius, evidence and access constraints before using any point. “Resolved” means resolved at the stated geographic scale.')
 add('Identity','Source Row','One-based CSV record number including the header. This is also the original Excel row before sorting. Use gbifID and occurrenceID as durable keys.')
 add('Original Data','All 231 source fields','Header, order and displayed values match the supplied file. Plain catalogue integers use numeric cells. Other source fields keep their text, including dates, decimal strings, case and zeros.')
 add('Working tables','Sorting and reading cells','Plain catalogue integers sort numerically. Suffixes, leading zeros and lists retain their text. Complete Excel-compatible dates sort as dates. Partial dates stay as supplied. Select a long cell and use the formula bar to read its full text.')
 add('Identifiers','Identity Check','Compares the final URN component with the catalogue string. Retains spacing differences and flags substantive differences. A catalogue collision does not justify fixing either record.')
 add('Navigation','Atlas Target','The Paleontology layer uses the exact catalogue string. The public route was tested with 181, 725 A, 76867 and 1159. A collection-level fallback is labelled. The Atlas supplies no geographic evidence.')
 add('Original','Original Locality','verbatimLocality verbatim, including separators and unknowns. The sole populated locality field remains in Original Data. Blank and bare UNKNOWN labels have independent IDs.')
 add('Review','Locality Registry ID','Links to an individual interpretation or unresolved work unit. Search keys collapse punctuation only for discovery. Parent ID links to a named containing area. See the parent name in Locality Registry.')
 add('Review','Investigation ID','Join locality ID and investigation ID to Evidence Associations and Uncertainty Analysis. A shared source may describe several stations. The review row identifies the applicable investigation.')
 add('Review','Review Outcome','Georeferenced to parent locality retains subsite distinctions. Newly georeferenced adds a supported site. Neither label asserts an exact recovery spot. Existing coordinates require independent support.')
 add('Review','Reviewed but unresolved','Insufficient evidence, restricted sites, contradictions and unverified existing points are reviewed outcomes with no spatial recommendation. Sensitive positions are omitted. See the queue for next steps.')
 add('Review','Awaiting review','Reserved for future work. At this checkpoint the count is zero. Unresolved decisions remain open to new evidence.')
 add('Review','Manual Review Required','All proposals require institutional review. A type flag, publication or high confidence rating does not imply curator verification.')
 add('Evidence','Research Note and Specimen Evidence','Separate literature context and lot-level statements. Keep the original identification, type and age unchanged. A reported paratype or alternative identification requires reconciliation.')
 add('Evidence','Confidence','Very high requires a uniquely tied primary record with independent spatial control. High indicates convergent place and contextual evidence. Moderate indicates a supported but conditional parent. Low means weak or conflicting attribution. Insufficient evidence cannot identify a defensible geography.')
 add('Evidence','Geographic Resolution','The supported spatial unit or most specific identified feature on hold. A named site can have high identity confidence but no usable point. Shared parent coordinates do not establish identical recovery sites.')
 add('Spatial','Recommended coordinates','Modern geographic latitude and longitude in decimal degrees, WGS 84, EPSG:4326. Geographic precision follows the radius in metres. Display decimals retain the calculation.')
 add('Spatial','Recommended Uncertainty (m)','A positive horizontal enclosing radius conditional on the stated interpretation. Combine extent, control and reconstruction allowances conservatively. No statistical probability is implied. See M1–M3 and the individual budgets.')
 add('Spatial','Displacement and original uncertainty','The sole original point has no recommendation. There are no paired rows, no computable displacement and no original radii. Blank is not zero.')
 add('Spatial','Release Review','No sensitive map links. GeoJSON has one feature per map-eligible interpretation, in longitude, latitude order. Broad positions held for release review may occur in the internal tables only.')
 add('Sources','Citations','Primary links open the first reference. Additional evidence uses source IDs. Source dates refer to publication and access, independently of event dates. See the research directory for original query parameters and checks.')
 add('Maintenance','Rebuild and extend','Add separate documented evidence in research/locality_investigations. Rebuild from the immutable source. See README and HANDOFF. Summary counts are a frozen research audit, linked shares and chart update from the adjacent counts.')
 add('Original Data','Source field guide','Darwin Core terminology follows M3. Unprefixed GBIF issues and taxon keys are source interpretations. See research/field_inventory.csv for blanks and research/distributions.csv for values.')
 add('Summary','Evidence threshold','Moderate or higher applies only to proposed areas with external support. Confidence can also describe an identified place on hold. Display eligibility and geographic support are separate.')
 add('Summary','How to count','All 84,309 original rows have a decision. Research depth varies. The earlier 16,776 open rows include the 149 partial investigations. Evidence references can include the original export.')
 add('Queue','Priority','1 includes type or identity checks. 2 covers large series of at least 100. 3 covers access screening. 4 covers other sites. Resolved groups can remain on this list to seek finer evidence.')
 add('Maintenance','Internal scope','This project is independent research. Do not publish these tables or synchronize them into other systems without individual source and collection review.')
 return out
def prep(w):
 m=json.loads((RES/'progress_manifest.json').read_bytes());a=json.loads((RES/'assessment.json').read_bytes())
 meta=dict(m=m,a={k:a[k] for k in ['rows','cols','sha256','bytes','modified','candidates','distinct']},tabs=[],sheets=[])
 raw=json.loads((w/'raw.json').read_bytes())
 assert raw['hash']==HASH and raw['bytes']==(w/'source_rows.xml').stat().st_size
 save(w/'dictionary.csv',dictionary(m)[0],dictionary(m)[1:])
 for i,title in enumerate(tabs):
  meta['tabs'].append(title)
  if not i:continue
  if i==7:
   sample=[raw['header'],*raw['sample']];widths[i]=raw['width'];n=raw['rows']+1
  else:
   src=op(names[i]) if i!=8 else w/'dictionary.csv'
   with src.open(encoding='utf-8-sig',newline='') as f:
    r=csv.reader(f);sample=list(itertools.islice(r,5));n=len(sample)+sum(1 for row in r)
   assert len(widths[i])==len(sample[0]),(i,len(widths[i]),len(sample[0]))
  formats={j:'number' for j in number.get(i,[])}
  for j,field in enumerate(sample[0],1):
   if field in integer_fields:formats[j]='integer'
   if i!=7 and field in date_fields:formats[j]='date'
  sheet=dict(tab=title,i=i,source=names[i],widths=widths[i],rows=n,formats=formats,
             degrees=degrees.get(i,[]),links=links.get(i,{}),wrapLimits=wrap_limits.get(i,{}),
             headerHeight=header_heights[i],defaultRowHeight=body_height,fields=sample[0])
  sheet['sample']=[sample[0]]+[
   [float(q) if (q:=cell_value(v,formats.get(j))) is not None else v or None
    for j,v in enumerate(row,1)] for row in sample[1:]]
  sheet['sampleHeights']=[row_height(row,sheet) for row in sample[1:]]
  meta['sheets'].append(sheet)
 dump(w/'layout.json',meta)
if __name__=='__main__':prep(Path(sys.argv[1]))
