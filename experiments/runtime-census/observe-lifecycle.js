'use strict';
const assert=require('node:assert/strict');
const http=require('node:http');
const fs=require('node:fs');
const os=require('node:os');
const path=require('node:path');
const {chromium,firefox,webkit}=require('playwright');
const engine=process.argv[2]||'chromium';
const engines={chromium,firefox,webkit};
const receipt={engine,checks:[],status:'NOT_RUN'};
const server=http.createServer((req,res)=>{res.writeHead(200,{'Content-Type':'text/html','Cache-Control':'no-store'});res.end('<!doctype html><title>Synthetic lifecycle</title>');});
let profile,context;
async function durable(page,write=false){return page.evaluate(async write=>{const db=await new Promise((resolve,reject)=>{const r=indexedDB.open('census-fixture',1);r.onupgradeneeded=()=>r.result.createObjectStore('state');r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);});let value;try{value=await new Promise((resolve,reject)=>{const t=db.transaction('state',write?'readwrite':'readonly');const store=t.objectStore('state');const r=write?store.put('42','key'):store.get('key');t.oncomplete=()=>resolve(write?'42':r.result??null);t.onabort=()=>reject(t.error);t.onerror=()=>reject(t.error);});}finally{db.close();}const cache=await caches.open('census-fixture');const key=new URL('/synthetic',location.href);if(write)await cache.put(key,new Response('42'));const hit=await cache.match(key);return {indexedDB:value,cache:hit?await hit.text():null};},write);}
async function check(page,label){
 const observed=await page.evaluate(()=>({local:localStorage.getItem('census'),session:sessionStorage.getItem('census')}));
 Object.assign(observed,await durable(page));receipt.checks.push({label,observed});
}
(async()=>{try{
 assert.ok(Object.hasOwn(engines,engine));
 await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(0,'127.0.0.1',resolve);});
 const url='http://127.0.0.1:'+server.address().port;
 profile=fs.mkdtempSync(path.join(os.tmpdir(),'census-profile-'));
 const open=async()=>{context=await engines[engine].launchPersistentContext(profile,{headless:true,...(engine==='chromium'?{chromiumSandbox:true}:{})});const page=await context.newPage();await page.goto(url,{timeout:15000});return page;};
 let page=await open();
 await check(page,'fresh');
 await page.evaluate(()=>{localStorage.setItem('census','42');sessionStorage.setItem('census','42');});
 await durable(page,true);
 await page.reload();await check(page,'reload');
 await page.close();page=await context.newPage();await page.goto(url);await check(page,'new-tab');
 await context.close();context=null;page=await open();await check(page,'profile-reopen');
 await context.close();context=null;fs.rmSync(profile,{recursive:true,force:true});fs.mkdirSync(profile);
 page=await open();await check(page,'profile-disposal');
 receipt.status='OBSERVED';
 }catch(e){receipt.status='FAIL';receipt.failure=String(e.message).slice(0,1000);process.exitCode=1;}
 finally{
  const cleanupErrors=[];
  async function cleanup(stage,fn){try{await fn();}catch(e){cleanupErrors.push({stage,message:String(e?.message??e).slice(0,1000)});}}
  if(context)await cleanup('context-close',()=>context.close());
  if(profile)await cleanup('profile-disposal',()=>fs.rmSync(profile,{recursive:true,force:true}));
  await cleanup('server-close',()=>server.close());
  if(cleanupErrors.length){
   if(receipt.status!=='FAIL')receipt.failure='cleanup failed';
   receipt.status='FAIL';receipt.cleanupErrors=cleanupErrors;process.exitCode=1;
  }
  fs.writeFileSync(process.argv[3]||'lifecycle-receipt.json',JSON.stringify(receipt,null,2)+'\n');
 }
})().catch(e=>{console.error(e);process.exitCode=1;});
