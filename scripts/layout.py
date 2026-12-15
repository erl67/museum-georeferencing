"""Map final CSVs to nine working sheets. Large row blocks are written as sparse XML."""
from review import *
tabs=['Summary','Specimen Review','Locality Registry','Research Sources','Evidence Associations','Uncertainty Analysis','Unresolved and Priority Review','Original Data','Methodology and Data Dictionary']
names=['','Georeferencing_Review','Locality_Registry','Research_Sources','Evidence_Associations','Uncertainty_Analysis','Unresolved_and_Priority_Review','raw','dictionary']
widths=[[],[17,37,16,33,18,25,51,46,17,17,21,16,16,17,20,18,20,14,23,26,42,77,23,23,18,13,17,34,23,29,70,64,31,18,33,34,21,26,26,26,32,36,36,22,22,23,23,14,23,24,65,22,21,20,48,16,31,27,28],
 [23,22,49,34,50,30,27,13,10,16,17,17,18,28,16,19,28,41,77,78,55,57,37,40,44,15,15,15,22,34],
 [15,57,37,16,16,20,44,73,40,36,16],[22,22,14,13,24,45,66,70,42,17],
 [23,22,46,13,36,90,16,24,20,34,28,17,17],
 [25,22,11,10,49,32,57,63,17,32,59,24,25],[],[27,37,92]]
number={1:[9,10,11,12,13,14,15,26],2:[8,9,10,11,12,26,27,28],4:[4],5:[4,7,12,13],6:[3,4]}
degrees={1:[9,10,12,13],2:[10,11],5:[12,13]}
links={1:{16:'Google Maps',17:'Atlas',18:'GBIF',19:'Primary source'},2:{15:'Google Maps',16:'Evidence'},3:{5:'Open source',6:'DOI'}}
def dictionary(m):
 out=[['Topic','Field or term','Interpretation and use']]
 def add(a,b,c):out.append([a,b,c])
 add('Scope','Internal review, 14 December 2026','All occurrences have a geographic decision. Filter by Review Stage and Confidence. Confirm the radius, evidence and access constraints before using any point. “Resolved” means resolved at the stated geographic scale.')
 add('Identity','Source Row','One-based CSV record number including the header. This is also the original Excel row before sorting. Use gbifID and occurrenceID as durable keys.')
 add('Original Data','All 231 source fields','Preserved as lexical text including dates, decimal strings, case and zeros. Header and order match the supplied file. GBIF taxon interpretation can differ from Source Identification.')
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
  meta['sheets'].append(dict(tab=title,i=i,source=names[i],widths=widths[i],sample=sample,rows=n,number=number.get(i,[]),degrees=degrees.get(i,[]),links=links.get(i,{})))
 dump(w/'layout.json',meta)
if __name__=='__main__':prep(Path(sys.argv[1]))
