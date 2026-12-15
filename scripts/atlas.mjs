import {chromium} from 'playwright';
const b=await chromium.launch({channel:"msedge",headless:true});
try{
const ctx=await b.newContext({serviceWorkers:'block'});
await ctx.route('**/*',route=>{let u=new URL(route.request().url());return u.hostname==="ericlaslo.com" && u.pathname.startsWith("/birds/atlas/")&&!u.pathname.includes("analytics")?route.continue():route.abort()});
const page=await ctx.newPage();
page.on('pageerror',e=>console.log(e.message.slice(0,90)));
for (let id of ['181','725 A','76867','1159']){
 const url=new URL('https://ericlaslo.com/birds/atlas/');
 url.searchParams.set('layer','paleontology');url.searchParams.set('record',id);
 await page.goto(url.toString(),{waitUntil:'domcontentloaded',timeout:35000});
 try{
 await page.locator('#details .record-layer').waitFor({timeout:25000});
 console.log(id,await page.locator('#detail-title').textContent(),await page.locator('#details .record-layer').textContent(),await page.locator('#details a[href*="gbif.org/occurrence/"]').evaluateAll(a=>a.map(x=>x.href)));
 }catch {console.log("No match",id,await page.locator('#notice').textContent(),await page.locator('input[type=checkbox]').evaluateAll(a=>a.map(x=>x.value).slice(0,30)));break}
}
}finally{await b.close()}
