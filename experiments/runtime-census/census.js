'use strict';
function storageProbe(name){const store=globalThis[name];if(!store)return null;const key='census-'+Math.random().toString(36).slice(2);try{store.setItem(key,'42');return store.getItem(key)==='42';}finally{store.removeItem(key);}}
const probes={
 javascript:()=>6*7===42,
 dom:()=>{const e=document.createElement('span');e.textContent='test';return e.textContent==='test';},
 localStorage:()=>storageProbe('localStorage'),
 sessionStorage:()=>storageProbe('sessionStorage'),
 wasm:async()=>{if(!globalThis.WebAssembly)return null;const m=await WebAssembly.instantiate(Uint8Array.from([0,97,115,109,1,0,0,0,1,5,1,96,0,1,127,3,2,1,0,7,5,1,1,102,0,0,10,6,1,4,0,65,42,11]));return m.instance.exports.f()===42;},
 crypto:async()=>{if(!globalThis.crypto?.subtle)return null;const d=await crypto.subtle.digest('SHA-256',new TextEncoder().encode('abc'));return Array.from(new Uint8Array(d),x=>x.toString(16).padStart(2,'0')).join('')==='ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad';},
 canvas:()=>{const c=document.createElement('canvas');c.width=c.height=1;const x=c.getContext('2d');if(!x)return null;x.fillStyle='#ff0000';x.fillRect(0,0,1,1);return x.getImageData(0,0,1,1).data[0]===255;},
 fetch:async()=>{if(!globalThis.fetch||!globalThis.AbortController)return null;const a=new AbortController();const t=setTimeout(()=>a.abort(),2000);try{const r=await fetch('fixture.txt',{cache:'no-store',redirect:'error',signal:a.signal});return r.ok&&(await r.text()).trim()==='census-fixture';}finally{clearTimeout(t);}},
 worker:()=>new Promise((resolve,reject)=>{if(!globalThis.Worker){resolve(null);return;}const w=new Worker('worker.js');const t=setTimeout(()=>{w.terminate();reject(new Error('timeout'));},1500);const done=v=>{clearTimeout(t);w.terminate();resolve(v);};w.onmessage=e=>done(e.data===42);w.onerror=()=>done(false);})
};
async function census(){const results={};for(const [id,probe] of Object.entries(probes)){try{const v=await probe();results[id]=v===null?'UNAVAILABLE':v?'PASS':'FAIL';}catch(e){results[id]=e.name==='SecurityError'?'SECURITY_ERROR':'ERROR';}}return {schema:1,results};}
document.getElementById('run').onclick=async()=>{const b=document.getElementById('run');b.disabled=true;try{document.getElementById('results').textContent=JSON.stringify(await census(),null,2);}finally{b.disabled=false;}};
