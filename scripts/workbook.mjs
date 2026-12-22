import fs from "node:fs/promises";
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const root=path.dirname(fileURLToPath(import.meta.url));
const {a,m,tabs,sheets}=JSON.parse(await fs.readFile(path.join(root,'layout.json'),'utf8'));
const wb=Workbook.create(), T=tabs.map(t=>wb.worksheets.add(t)), s=T[0];
const font='Helvetica Neue', ink='#203544', muted='#4D626D', teal='#126A6A', rule='#97B9B6', paper='#E7F2F1', grey='#F2F2F2', note='#8C4117';
const body={name:font,size:10,color:ink};
const native=(v)=>typeof v==='string'&&v.startsWith('=')?"'"+v:v;
const one=(r,v)=>s.getRange(r).values=[[v]];
s.showGridLines=false;s.tabColor=teal;
let rr=s.getRange("A1:I70");rr.format.font=body;rr.format.verticalAlignment='center';rr.format.rowHeight=14;
[2.83203125,34,12,11,3,25,16,16,12].forEach((w,i)=>s.getCell(0,i).format.columnWidth=w);
s.getRange('B2:I2').format.borders={bottom:{style:'thin',color:rule}};
one('B2','Carnegie Museum of Natural History   /   Vertebrate Paleontology');
s.getRange('B2').format.font={...body,size:14,bold:true};s.getRange('B2').format.rowHeight=21;
one('B3','Summary');one('F3','Independent review   /   14 December 2026');s.getRange('B3:I3').format.font={...body,color:muted};
function band(i,txt,side=''){
 s.getRange('A'+i).format.font=body;
 one('B'+i,txt);if(side)one('F'+i,side);
 let r=s.getRange('B'+i+':I'+i);r.format.fill=paper;r.format.font={...body,color:teal,bold:true};r.format.rowHeight=17;
}
const c=m.counts,d=m.distributions;
band(5,'Geographic review of all occurrences');
one('B6','A proposed point represents the area described in its uncertainty budget. Release requires institutional review.');
s.getRange('B6').format.font={...body,color:note,italic:true};
const head=(ref,vs)=>{let z=s.getRange(ref);z.values=[vs];z.format.fill=grey;z.format.font={...body,bold:true};z.format.horizontalAlignment='center';z.format.rowHeight=14;};
head('B8:D8',['Review stage','Records','Share']);
let overview=[['Resolved at stated scale',c['Reviewed and resolved']],['Reviewed but unresolved',c['Reviewed but unresolved']],['Awaiting review',c['Awaiting review']],['All occurrences',m.total],['Reviewed',m.fullyReviewed],['With original coordinates',1],['With recommended coordinates',c['Reviewed and resolved']],['Proposals at least moderate',['Moderate','High','Very high'].reduce((t,k)=>t+(m.proposedConfidence[k]||0),0)],['Proposals withheld from maps',c['mapped release hold']],['Parent area only',d.outcome['Georeferenced to parent locality']||0],['Restricted without a point',d.outcome['Restricted or sensitive locality']||0],['Corrected positions',0],['Refined positions',0],['Improved paired radii',0],['Unchanged points endorsed',0],['Types with proposed areas',c['types mapped']]];
function line(i,left,n,percent=true){
 s.getRange('B'+i+':C'+i).values=[[left,n]];
 if(percent)s.getRange('D'+i).formulas=[['=IFERROR(C'+i+'/$C$12,"n.a.")']];
}
overview.forEach(([l,n],i)=>line(i+9,l,n));
s.getRange('C12').formulas=[['=SUM(C9:C11)']];s.getRange('C13').formulas=[['=SUM(C9:C10)']];
s.getRange('B12:D12').format.borders={top:{style:'thin',color:rule}};
s.getRange('B12:D13').format.font={...body,bold:true};
let ch=s.charts.add('bar',s.getRange('B8:C11'));
ch.setPosition('F8','I22');ch.hasLegend=false;ch.title='Review status by occurrence';
ch.titleTextStyle.fontSize=12;ch.titleTextStyle.typeface=font;ch.series.items[0].fill=teal;
ch.apply({barOptions:{direction:'bar',grouping:'clustered'},xAxis:{majorGridlines:null},yAxis:{majorGridlines:null}});
ch.xAxis={axisType:'textAxis',textStyle:{typeface:font,fontSize:11}};ch.yAxis={numberFormatCode:'#,##0',numberFormatSourceLinked:false,textStyle:{typeface:font,fontSize:10}};
one('F23','Shares use all 84,309 occurrences, including 491 labelled holotype.');
one('F24','Read type counts separately. Some rows represent counterparts.');
s.getRange('F23:F24').format.font={...body,color:muted,italic:true};
band(26,'Uncertainty in metres','Locality and source coverage');
let i=27;
for(const [k,n] of Object.entries(m.thresholds))line(i++,'Within '+Number(k).toLocaleString('en-US')+' m',n);
for(const [label,n] of [['Median recommendation',m.medianRadiusM],['Minimum recommendation',m.minimumRadiusM],['Maximum recommendation',m.maximumRadiusM],['Median original','No radii'],['Paired radii',0]])line(i++,label,n,false);
const right=(i,k,n)=>{one('F'+i,k);one('I'+i,n)};
[['Verbatim labels excluding blanks',a.distinct.verbatimLocality],['Search keys after normalization',3454],['Initial investigation units',a.candidates],['Current locality interpretations',m.registryRows],['Distinct labels investigated',m.investigatedLabels],['Resolved interpretations',m.registryStatuses['Reviewed and resolved']],['Distinct proposed point and radius sets',m.mappedAreas],['Parent groups with multiple children',m.multipleChildren],['Sources including standards and routing',m.sources],['Rows with specimen-specific notes',c.notes],['Map-eligible occurrences',m.exportedOccurrences]].forEach(([k,n],j)=>right(27+j,k,n));
band(39,'Confidence in the interpretation','Geographic resolution');
let j=40;
for (const k of ['Very high','High','Moderate','Low','Insufficient evidence','Unassessed'])line(j++,k,d.confidence[k]||0);
Object.entries(m.resolutionSummary || d.resolution).forEach(([k,n],j)=>right(40+j,k,n));
s.getRange('C9:C48').setNumberFormat('#,##0');s.getRange('D9:D48').setNumberFormat('0.000%');s.getRange('I27:I50').setNumberFormat('#,##0');
s.getRange('C9:D48').format.horizontalAlignment='right';s.getRange('I27:I50').format.horizontalAlignment='right';
band(51,'Findings and limits');
let b=52;
for(const t of ['Twin Buttes covers separate Paleocene and Eocene series. The Shotgun sandstone lies west of the photographed hills.','The published bat type matches CM 54093. The supplied occurrence identifier ends in 54092.','Only CM 76867 has source coordinates. Without a verified recovery point there is no paired displacement or uncertainty comparison.','The 13 repeated catalogue strings require identifier checks. The 173 blank or wholly unknown localities have separate work units.','At Cerin, five holotype rows represent three fish. Eastman pairs the two sets of impressions in QA12, pages 366 and 384.','Filter by Review Stage and Locality Registry ID. Look up source IDs and budgets before using any estimate.']){one('B'+b,t);b++}
band(58,'Input snapshot');
one('B59',a.rows.toLocaleString('en-US')+' records and '+a.cols+' fields in CM_Vertebrate_Paleontology.csv, '+a.bytes.toLocaleString('en-US')+' bytes, UTF-8 with BOM.');one('B60','Modified '+a.modified+' (UTC). Assessment and research checkpoint dated 14 December 2026.');
one('B61','SHA-256   '+a.sha256);
if(m.reconciliation){
 one('F3','Internal reconciliation   /   '+m.reconciliation);
 one('B5','Reconciliation progress');
 one('B6','Only accepted estimates appear in the recommendation columns. Filter by Review Stage to find open cases.');
 one('B9','Accepted at stated scale');one('B10','Reviewed, still open');one('B13','Geographic decisions recorded');
 [['New relative to G',c['new G']],['Centre or radius changed from G',c['changed G']],['Same centre and radius as G',c['unchanged G']],
  ['Provisional positions',m.dispositions.provisional||0],['Reviewed without a point',m.dispositions.unresolved||0],
  ['Disputed after review',c['disputed reviewed']],['Earlier outside, now accepted',m.cohorts['Earlier outside'].accepted||0],
  ['Accepted type rows',c['types mapped']]].forEach(([k,n],i)=>line(17+i,k,n));
 one('F30','Decision groups');one('F31','Labels examined in this review');
 right(34,'Pairs with multiple decisions',m.splitPairs);
 right(35,'Sources used in this review',m.usedSources);
 one('F37','Rows in internal map groups');
 one('F39','Resolution of accepted estimates');
 ['The review covers both prior audits. Shared evidence counts once. Prior positions appear to the right in Specimen Review.',
  'G refers to the independent audit. A0 and A2 are the first and last transferred Atlas versions.',
  m.pendingPairs ? 'A blank recommendation can mean pending, provisional or unresolved.' : 'Every occurrence has a geographic decision. Blank recommendations are provisional or unresolved.',
  'Use Decision ID to join the tables. A catalogue number alone cannot identify a specimen.',
  'The internal map uses one symbol per accepted decision group. A shared symbol does not identify a single collecting station.',
  'Internal research only. Import and release require separate review and authorization.'].forEach((t,j)=>one('B'+(52+j),t));
 one('B60','Original file modified '+a.modified+' (UTC). Review version '+m.reconciliation+'.');
}
for(let z of sheets){
 let t=T[z.i];t.showGridLines=true;
 const nc=z.widths.length, nr=z.sample.length;
 const base=t.getRangeByIndexes(0,0,nr,nc);
 base.values=z.sample.map((row,ri)=>row.map((v,j)=>{
 if(!ri)return v;
 if(z.links[j+1])return v?z.links[j+1]:null;
 if(z.i===7&&typeof v==='string'&&/^\d{4}-\d\d-/.test(v))return "'"+v;
 return native(v);}));
 base.format.font=body;base.format.verticalAlignment='top';base.format.wrapText=true;
 for(let [ii,w] of z.widths.entries()){
  t.getCell(0,ii).format.columnWidth=w;
  let bodycol=t.getRangeByIndexes(1,ii,nr-1,1);
  const mode=z.formats[ii+1];
  if(mode==='number'){bodycol.setNumberFormat(z.degrees.includes(ii+1)?'0.000000':'#,##0');bodycol.format.horizontalAlignment='right'}
  if(mode==='date')bodycol.setNumberFormat('yyyy-mm-dd');
  if(mode==='integer'){bodycol.setNumberFormat('0');bodycol.format.horizontalAlignment='left'}
  if(z.links[ii+1])bodycol.format.font={...body,color:'#115F91',underline:'single'};
  if(z.i===1&&ii>=8&&ii<=10)bodycol.format.fill='#EFF8F6';
  if(z.i===1&&ii>=11&&ii<=13)bodycol.format.fill='#F4F5F6';
  if(!mode&&(z.i===7||z.i===1&&[26,27].includes(ii)))bodycol.setNumberFormat('@');
 }
 let h=t.getRangeByIndexes(0,0,1,nc);h.format.fill=grey;h.format.font={...body,bold:true};
 h.format.horizontalAlignment='center';h.format.verticalAlignment='center';h.format.wrapText=true;h.format.rowHeight=z.headerHeight;
 if(z.i===1){t.getRange('I1:K1').format.fill='#CDE8E3';t.getRange('L1:N1').format.fill='#E0E6EA';t.tabColor=teal}
 for(let ri=1;ri<nr;ri++)t.getCell(ri,0).format.rowHeight=z.sampleHeights[ri-1];
 if([1,6].includes(z.i)){
  const id=z.i===1?'D':'F';
  for(const [word,fill] of m.reconciliation ? [['Accepted','#DAF1E3'],['Awaiting','#F1F3F4'],['Provisional','#FFF0C5'],['without position','#FFE2CA']] : [['parent locality','#FFF0C5'],['Newly','#DAF1E3'],['Restricted','#E1E6E9'],['not independently','#FFE2CA'],['Conflicting','#FFD7BA'],['Insufficient','#F9DBDB'],['in progress','#DCEBF8'],['Not yet','#F1F3F4']]){
    t.getRange(id+'2:'+id+nr).conditionalFormats.add('containsText',{text:word,format:{fill}});
  }
 }
 t.freezePanes.freezeRows(1);
}
wb.recalculate();
console.log((await wb.inspect({kind:'table',range:'Summary!B8:D13',include:'values,formulas',tableMaxRows:7,tableMaxCols:3})).ndjson.slice(0,800));
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:20},summary:'error scan'})).ndjson.slice(0,370));
for(let [i,range] of ['A1:I61','A1:K5','A1:G5','A1:F5','A1:H5','A1:G5','A1:I5','U1:AA5','A1:C5'].entries()){
 let img=await wb.render({sheetName:tabs[i],range,scale:1,format:'png'});await fs.writeFile(path.join(root,'tab'+i+'.png'),new Uint8Array(await img.arrayBuffer()));
}
await (await SpreadsheetFile.exportXlsx(wb)).save(path.join(root,'format.xlsx'));
