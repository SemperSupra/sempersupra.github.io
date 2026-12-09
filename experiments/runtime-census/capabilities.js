/* BrowserParity public-safe runtime capability census v1.
   No probes at startup, no external hosts, no user/account/device identifiers,
   no permission prompts, service-worker registration, uploads, or result export.
*/
(function (global) {
  'use strict';
  const SCHEMA = 'browserparity.runtime-capabilities/v1';
  const GROUPS = Object.freeze([
    ['JavaScript & execution', [
      ['javascript','JavaScript execution','Promise','active'],
      ['promises','Promises','Promise'],
      ['async_functions','Async functions','Promise.resolve'],
      ['es_modules','ES module support','HTMLScriptElement.supports'],
      ['dynamic_import','Same-origin dynamic module import','Promise','active'],
      ['url_api','URL and URLSearchParams','URL'],
      ['structured_clone','Structured clone','structuredClone'],
      ['text_encoder','TextEncoder / UTF-8','TextEncoder'],
      ['web_crypto','SHA-256 Web Crypto','crypto.subtle.digest','active'],
      ['wasm_scalar','WebAssembly execution','WebAssembly.instantiate','active'],
      ['wasm_validate','WASM module validation','WebAssembly.validate'],
      ['wasm_simd','WASM SIMD workload','WebAssembly.validate','manual']
    ]],
    ['DOM, accessibility & CSS', [
      ['dom_elements','DOM element creation','document.createElement','active'],
      ['shadow_dom','Shadow DOM','Element.prototype.attachShadow','active'],
      ['custom_elements','Custom elements','customElements.define'],
      ['html_templates','HTML templates','HTMLTemplateElement'],
      ['mutation_observer','MutationObserver','MutationObserver'],
      ['resize_observer','ResizeObserver','ResizeObserver'],
      ['intersection_observer','IntersectionObserver','IntersectionObserver'],
      ['history_api','History API','history.pushState'],
      ['animation_frame','Animation frame scheduling','requestAnimationFrame'],
      ['css_grid','CSS grid layout','CSS.supports','css_grid'],
      ['css_container_queries','CSS container queries','CSS.supports','css_container'],
      ['css_has_selector','CSS :has() selector','CSS.supports','css_has'],
      ['pointer_events','PointerEvent','PointerEvent'],
      ['touch_events','TouchEvent','TouchEvent'],
      ['visual_viewport','VisualViewport API','visualViewport']
    ]],
    ['Network APIs & streams', [
      ['fetch_same_origin','Same-origin fetch fixture','fetch','active'],
      ['abort_controller','AbortController','AbortController'],
      ['request_response','Request/Response objects','Request'],
      ['readable_stream','ReadableStream data flow','ReadableStream','active'],
      ['writable_stream','WritableStream','WritableStream'],
      ['transform_stream','TransformStream','TransformStream'],
      ['compression_stream','CompressionStream roundtrip','CompressionStream','active'],
      ['decompression_stream','DecompressionStream','DecompressionStream'],
      ['text_decoder_stream','TextDecoderStream','TextDecoderStream'],
      ['websocket','WebSocket client API (no connection)','WebSocket'],
      ['event_source','EventSource / SSE API (no connection)','EventSource'],
      ['webrtc','WebRTC API (no connection)','RTCPeerConnection'],
      ['webtransport','WebTransport API (no connection)','WebTransport']
    ]],
    ['Workers & high-performance compute', [
      ['dedicated_worker','Dedicated Worker message test','Worker','active'],
      ['shared_worker','SharedWorker API (no worker started)','SharedWorker'],
      ['message_channel','MessageChannel','MessageChannel'],
      ['broadcast_channel','BroadcastChannel (no channel opened)','BroadcastChannel'],
      ['service_worker','ServiceWorker container (not registered)','navigator.serviceWorker'],
      ['cross_origin_isolation','Cross-origin isolated context','crossOriginIsolated','state'],
      ['shared_array_buffer','SharedArrayBuffer exposed','SharedArrayBuffer'],
      ['atomics','Atomics API','Atomics'],
      ['wasm_shared_memory','WASM shared-memory allocation','WebAssembly.Memory','active'],
      ['offscreen_canvas','OffscreenCanvas','OffscreenCanvas'],
      ['webgpu','WebGPU exposed (no adapter request)','navigator.gpu'],
      ['webcodecs','VideoEncoder API','VideoEncoder'],
      ['task_scheduler','scheduler.postTask','scheduler.postTask'],
      ['idle_callback','requestIdleCallback','requestIdleCallback']
    ]],
    ['Rendering & media', [
      ['canvas_2d','Canvas 2D pixel test','HTMLCanvasElement.prototype.getContext','active'],
      ['webgl1','WebGL 1 context','HTMLCanvasElement.prototype.getContext','active'],
      ['webgl2','WebGL 2 context','HTMLCanvasElement.prototype.getContext','active'],
      ['svg','SVG namespace elements','document.createElementNS'],
      ['image_bitmap','createImageBitmap API','createImageBitmap'],
      ['web_animations','Element.animate','Element.prototype.animate'],
      ['web_audio','AudioContext API (no audio playback)','AudioContext'],
      ['media_source','MediaSource API','MediaSource'],
      ['video_element','HTML video element','HTMLVideoElement'],
      ['fullscreen','Fullscreen API (not requested)','document.fullscreenEnabled'],
      ['picture_in_picture','Picture-in-Picture API','document.pictureInPictureEnabled']
    ]],
    ['Storage & files', [
      ['local_storage','localStorage temporary value','localStorage','storage'],
      ['session_storage','sessionStorage temporary value','sessionStorage','storage'],
      ['indexed_db','IndexedDB temporary database','indexedDB','storage'],
      ['cache_storage','Cache Storage temporary entry','caches','storage'],
      ['storage_estimate','Storage quota estimate API (not queried)','navigator.storage.estimate'],
      ['persistent_storage','Persistent storage request API (not invoked)','navigator.storage.persist'],
      ['opfs','Origin-private filesystem API (not invoked)','navigator.storage.getDirectory'],
      ['file_api','File API','File'],
      ['blob_api','Blob API','Blob'],
      ['file_reader','FileReader API','FileReader'],
      ['file_system_access','File picker API (not invoked)','showOpenFilePicker'],
      ['object_url','URL.createObjectURL','URL.createObjectURL']
    ]],
    ['PWA, lifecycle & policy', [
      ['secure_context','Secure-context flag','isSecureContext','state'],
      ['manifest_available','Same-origin PWA manifest fixture','fetch','active'],
      ['service_worker_register','Service worker registration API (never called)','navigator.serviceWorker.register','manual'],
      ['service_worker_controller','Service worker controlling this page','navigator.serviceWorker.controller','state'],
      ['background_sync','Background Sync API (not registered)','SyncManager'],
      ['periodic_sync','Periodic Sync API (not registered)','PeriodicSyncManager'],
      ['push_manager','Push API (not subscribed)','PushManager'],
      ['notifications','Notifications API (no permission requested)','Notification'],
      ['install_prompt','PWA installation eligibility (requires separate qualification)','onbeforeinstallprompt','manual'],
      ['page_visibility','Document visibility API','document.visibilityState'],
      ['before_unload','Page lifecycle event support','onbeforeunload'],
      ['page_lifecycle','Page visibility event support','document.addEventListener']
    ]],
    ['Integration & guarded surfaces', [
      ['clipboard','Clipboard API (not accessed)','navigator.clipboard'],
      ['permissions','Permissions API (not queried)','navigator.permissions.query'],
      ['web_authn','WebAuthn API (no requests)','PublicKeyCredential'],
      ['credential_management','Credential Management (not accessed)','navigator.credentials'],
      ['media_devices','MediaDevices API (not accessed)','navigator.mediaDevices'],
      ['screen_capture','getDisplayMedia API (not invoked)','navigator.mediaDevices.getDisplayMedia'],
      ['web_share','Web Share API (not invoked)','navigator.share'],
      ['wake_lock','Wake Lock API (not acquired)','navigator.wakeLock.request'],
      ['trusted_types','Trusted Types API','trustedTypes'],
      ['permissions_policy','Permissions Policy API','document.permissionsPolicy'],
      ['performance_observer','PerformanceObserver (not observing)','PerformanceObserver']
    ]]
  ]);
  const CATALOG = Object.freeze(GROUPS.flatMap(([group,items]) => items.map(([id,label,api,kind='presence']) => Object.freeze({id,group,label,api,kind}))));
  if (new Set(CATALOG.map(x=>x.id)).size !== CATALOG.length) throw Error('duplicate catalog id');
  const VALID_STATUS = Object.freeze(['NOT_RUN','PRESENT','UNAVAILABLE','ENABLED','DISABLED','VERIFIED','FAILED','BLOCKED','INCONCLUSIVE','POLICY_GATED']);
  const NOTE = 'API presence does not establish function, policy permission, persistence or cross-origin control.';
  const basic = status => ({status,evidence:status==='NOT_RUN'?'NOT_TESTED':'API_PRESENCE'});
  function state() {
    return {results:Object.fromEntries(CATALOG.map(x=>[x.id,basic('NOT_RUN')])),runs:{inventory:0,active:0,storage:0}};
  }
  function safeLookup(env,api) {
    let target=env;
    try {
      for(const key of api.split('.')) {
        if(target==null || !(key in Object(target)))return undefined;
        target=target[key];
      }
      return target;
    } catch(e) { if(e?.name==='SecurityError')throw e; return undefined; }
  }
  function presenceOf(env,item) {
    try {
      if(item.id==='css_grid'||item.id==='css_container_queries'||item.id==='css_has_selector') {
        const css=safeLookup(env,'CSS.supports');
        if(typeof css!=='function')return basic('UNAVAILABLE');
        const args=item.id==='css_grid'?['display','grid']:item.id==='css_container_queries'?['container-type','inline-size']:['selector(:has(*))'];
        const value=css.apply(env.CSS,args);
        return basic(value?'PRESENT':'UNAVAILABLE');
      }
      if(item.id==='es_modules') {
        const s=safeLookup(env,'HTMLScriptElement.supports');
        return basic(typeof s==='function'&&s.call(env.HTMLScriptElement,'module')?'PRESENT':'UNAVAILABLE');
      }
      if(item.id==='wasm_simd'||item.id==='install_prompt')return {status:'POLICY_GATED',evidence:'NOT_TESTED',reason:'Needs a dedicated approved functional oracle'};
      if(item.id==='manifest_available')return basic(typeof safeLookup(env,'fetch')==='function'&&typeof safeLookup(env,'AbortController')==='function'?'PRESENT':'UNAVAILABLE');
      if(item.id==='wasm_shared_memory')return basic(typeof safeLookup(env,'SharedArrayBuffer')==='function'&&typeof safeLookup(env,'WebAssembly.Memory')==='function'?'PRESENT':'UNAVAILABLE');
      if(item.kind==='state'){
        const v=safeLookup(env,item.api);
        if(v===undefined)return {status:'UNAVAILABLE',evidence:'READ_ONLY_OBSERVATION'};
        return {status:v?'ENABLED':'DISABLED',evidence:'READ_ONLY_OBSERVATION'};
      }
      const v=safeLookup(env,item.api);
      if(item.id==='request_response')return basic(typeof v==='function'&&typeof safeLookup(env,'Response')==='function'?'PRESENT':'UNAVAILABLE');
      if(item.id==='webrtc')return basic(typeof v==='function'||typeof safeLookup(env,'webkitRTCPeerConnection')==='function'?'PRESENT':'UNAVAILABLE');
      if(item.id==='web_audio')return basic(typeof v==='function'||typeof safeLookup(env,'webkitAudioContext')==='function'?'PRESENT':'UNAVAILABLE');
      return basic(v===undefined||v===null?'UNAVAILABLE':'PRESENT');
    } catch(e) {return {status:e?.name==='SecurityError'?'BLOCKED':'INCONCLUSIVE',evidence:'READ_ONLY_OBSERVATION'};}
  }
  function inventory(env=global,s=state()) {
    for (const item of CATALOG) s.results[item.id]=presenceOf(env,item);
    s.runs.inventory++;
    return s;
  }
  const wasmBytes=Uint8Array.from([0,97,115,109,1,0,0,0,1,5,1,96,0,1,127,3,2,1,0,7,5,1,1,102,0,0,10,6,1,4,0,65,42,11]);
  function bounded(promise,limit=3000){
    let timer;return Promise.race([Promise.resolve(promise),new Promise((_,reject)=>{timer=setTimeout(()=>reject(new Error('synthetic timeout')),limit);})]).finally(()=>clearTimeout(timer));
  }
  async function activeCheck(id,env,adapters={}) {
    if(id==='javascript')return 6*7===42;
    if(id==='dynamic_import') {
      const importModule=adapters.importModule|| (p=>import(p));
      const m=await bounded(importModule('./module-fixture.js'));
      return m.answer===42;
    }
    if(id==='web_crypto'){
      const a=await bounded(env.crypto.subtle.digest('SHA-256',new env.TextEncoder().encode('abc')));
      return Array.from(new Uint8Array(a),x=>x.toString(16).padStart(2,'0')).join('')==='ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad';
    }
    if(id==='wasm_scalar'){
      const m=await bounded(env.WebAssembly.instantiate(wasmBytes));
      return m.instance.exports.f()===42;
    }
    if(id==='dom_elements'){
      const e=env.document.createElement('span');e.textContent='fixture';return e.textContent==='fixture';
    }
    if(id==='shadow_dom'){
      const host=env.document.createElement('div');const root=host.attachShadow({mode:'closed'});
      const label=env.document.createElement('span');label.textContent='fixture';root.append(label);return root.firstChild===label;
    }
    if(id==='fetch_same_origin'||id==='manifest_available'){
      const ac=new env.AbortController();const timer=setTimeout(()=>ac.abort(),3000);
      try {
        const path=id==='fetch_same_origin'?'fixture.txt':'manifest.webmanifest';
        const r=await bounded(env.fetch(path,{method:'GET',credentials:'omit',redirect:'error',cache:'no-store',signal:ac.signal}),3400);
        if(!r.ok||r.status!==200)return false;
        const body=await bounded(r.text());
        if(id==='fetch_same_origin')return body.trim()==='census-fixture';
        const m=JSON.parse(body);return m.name==='BrowserParity Runtime Census'&&m.display==='standalone'&&m.start_url==='./capabilities.html';
      }finally{clearTimeout(timer);}
    }
    if(id==='readable_stream'){
      const r=new env.ReadableStream({start(controller){controller.enqueue(new Uint8Array([42]));controller.close();}}).getReader();
      const v=await bounded(r.read());return v.done===false&&v.value[0]===42;
    }
    if(id==='compression_stream'){
      if(typeof env.DecompressionStream!=='function')return null;
      const bytes=new env.TextEncoder().encode('fixture');
      const stream=new env.Blob([bytes]).stream().pipeThrough(new env.CompressionStream('gzip')).pipeThrough(new env.DecompressionStream('gzip'));
      const out=await bounded(new env.Response(stream).text());return out==='fixture';
    }
    if(id==='dedicated_worker'){
      return bounded(new Promise((resolve,reject)=>{
        let worker;let done=false;let timer;
        const finish=(value,error)=>{
          if(done)return;done=true;clearTimeout(timer);try{worker?.terminate();}catch(_){}
          if(error)reject(error);else resolve(value);
        };
        try{worker=new env.Worker('worker.js');timer=setTimeout(()=>finish(null,new Error('worker timeout')),2500);
          worker.onmessage=e=>finish(e.data===42);worker.onerror=()=>finish(false);
        }catch(e){finish(null,e);}
      }),3000);
    }
    if(id==='wasm_shared_memory'){
      if(typeof env.SharedArrayBuffer!=='function')return null;
      const memory=new env.WebAssembly.Memory({initial:1,maximum:1,shared:true});
      return memory.buffer instanceof env.SharedArrayBuffer;
    }
    if(id==='canvas_2d'||id==='webgl1'||id==='webgl2'){
      const c=env.document.createElement('canvas');c.width=c.height=1;
      const kind=id==='canvas_2d'?'2d':id==='webgl1'?'webgl':'webgl2';
      const ctx=c.getContext(kind,id==='canvas_2d'?undefined:{failIfMajorPerformanceCaveat:true});
      if(!ctx)return null;
      if(id==='canvas_2d'){
        ctx.fillStyle='#ff0000';ctx.fillRect(0,0,1,1);return ctx.getImageData(0,0,1,1).data[0]===255;
      }
      return true; // Context creation only: does not prove GPU acceleration or rendering correctness.
    }
    throw new RangeError('active test unavailable');
  }
  const activeIds=Object.freeze(CATALOG.filter(x=>x.kind==='active').map(x=>x.id));
  async function runActive(env=global,s=state(),adapters={}) {
    for(const id of activeIds) {
      const item=CATALOG.find(x=>x.id===id);
      const has=presenceOf(env,item);
      if(has.status!=='PRESENT'){s.results[id]=has;continue;}
      try{
        const result=await activeCheck(id,env,adapters);
        s.results[id]={status:result===true?'VERIFIED':result===false?'FAILED':'INCONCLUSIVE',evidence:'SYNTHETIC_FUNCTIONAL_TEST'};
      }catch(e){s.results[id]={status:e?.name==='SecurityError'?'BLOCKED':'INCONCLUSIVE',evidence:'SYNTHETIC_FUNCTIONAL_TEST',reason:'Functional test did not complete'};}
    }
    s.runs.active++;return s;
  }
  function key(){return 'bp-census-'+Math.random().toString(36).slice(2)+'-'+Date.now().toString(36);}
  function writeReadDelete(storage){
    const k=key();let wrote=false;let correct=false;let cleanup=false;
    try{storage.setItem(k,'42');wrote=true;correct=storage.getItem(k)==='42';}
    finally{if(wrote){storage.removeItem(k);cleanup=storage.getItem(k)===null;}}
    if(!cleanup)throw Error('cleanup not proven');return correct;
  }
  async function testIndexedDB(env){
    const name=key();const idb=env.indexedDB;let db;let attempted=false;
    try{
      db=await bounded(new Promise((resolve,reject)=>{const req=idb.open(name,1);attempted=true;
        req.onupgradeneeded=()=>req.result.createObjectStore('temp');req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error);}),3000);
      const value=await bounded(new Promise((resolve,reject)=>{
        const tx=db.transaction('temp','readwrite');const store=tx.objectStore('temp');store.put('42','synthetic');
        let result;const get=store.get('synthetic');get.onsuccess=()=>{result=get.result;};
        tx.oncomplete=()=>resolve(result);tx.onerror=()=>reject(tx.error);tx.onabort=()=>reject(tx.error);
      }),3000);
      return value==='42';
    }finally{
      try{db?.close();}catch(_){}
      if(attempted){
        const deleted=await bounded(new Promise((resolve,reject)=>{const req=idb.deleteDatabase(name);
          req.onsuccess=()=>resolve(true);req.onerror=()=>reject(req.error);req.onblocked=()=>reject(new Error('delete blocked'));}),3000);
        if(!deleted)throw Error('database cleanup not proven');
      }
    }
  }
  async function testCache(env){
    const name=key();let opened=false;
    try{
      const cache=await bounded(env.caches.open(name));opened=true;
      const u=new env.URL('./fixture.txt',env.location.href).href;
      await bounded(cache.put(u,new env.Response('42')));
      const got=await bounded(cache.match(u));return got && await bounded(got.text())==='42';
    }finally{
      if(opened){const deleted=await bounded(env.caches.delete(name));if(!deleted)throw Error('cache cleanup not proven');}
    }
  }
  async function storageCheck(id,env){
    if(id==='local_storage')return writeReadDelete(env.localStorage);
    if(id==='session_storage')return writeReadDelete(env.sessionStorage);
    if(id==='indexed_db')return testIndexedDB(env);
    if(id==='cache_storage')return testCache(env);
    throw new RangeError('storage test unavailable');
  }
  const storageIds=Object.freeze(CATALOG.filter(x=>x.kind==='storage').map(x=>x.id));
  async function runStorage(env=global,s=state(),consent=false){
    if(consent!==true)throw new Error('Temporary storage test requires explicit consent');
    for(const id of storageIds){
      const item=CATALOG.find(x=>x.id===id);
      const has=presenceOf(env,item);if(has.status!=='PRESENT'){s.results[id]=has;continue;}
      try{
        const result=await bounded(storageCheck(id,env),5000);
        s.results[id]={status:result?'VERIFIED':'FAILED',evidence:'OPT_IN_TEMPORARY_STORAGE_TEST'};
      }catch(e){s.results[id]={status:e?.name==='SecurityError'?'BLOCKED':'INCONCLUSIVE',evidence:'OPT_IN_TEMPORARY_STORAGE_TEST',reason:'Test failed or cleanup not confirmed'};}
    }
    s.runs.storage++;return s;
  }
  function report(s){return {schema:SCHEMA,handling:'IN_PAGE_ONLY_NO_EXPORT',interpretation:NOTE,total:CATALOG.length,
    runs:{...s.runs},features:CATALOG.map(x=>({id:x.id,group:x.group,label:x.label,api:x.api,mode:x.kind,...s.results[x.id]}))};}
  function init(document,env=global){
    const tbody=document.getElementById('capability-groups'),pre=document.getElementById('capabilities-report');
    if(!tbody||!pre)return null;
    let s=state();const rows=[];const cards=[];
    for(const [group] of GROUPS){
      const details=document.createElement('details');details.className='feature-group';details.open=group===GROUPS[0][0];
      const summary=document.createElement('summary');summary.textContent=group;
      const table=document.createElement('table');const header=document.createElement('thead');header.innerHTML='<tr><th scope="col">Feature</th><th scope="col">Status</th></tr>';table.append(header);
      const body=document.createElement('tbody');
      for(const feature of CATALOG.filter(x=>x.group===group)){
        const tr=document.createElement('tr');tr.dataset.id=feature.id;
        const label=document.createElement('td');label.textContent=feature.label;
        const api=document.createElement('small');api.textContent=feature.api;label.append(document.createElement('br'),api);
        const result=document.createElement('td');result.className='status';result.textContent='NOT_RUN';
        tr.append(label,result);body.append(tr);rows.push({feature,tr,result});
      }
      table.append(body);details.append(summary,table);tbody.append(details);cards.push(details);
    }
    const filter=document.getElementById('feature-filter');
    function update(){
      const r=report(s);const counts={};for(const item of r.features)counts[item.status]=(counts[item.status]||0)+1;
      document.getElementById('feature-summary').textContent=`${r.total} feature checks · ${Object.entries(counts).map(([k,v])=>`${k}: ${v}`).join(' · ')}`;
      for(const item of rows){const t=s.results[item.feature.id];item.result.textContent=t.status;item.result.dataset.status=t.status;}
      pre.textContent=JSON.stringify(r,null,2);filterRows();
      if(global.BPCapabilityI18n)global.BPCapabilityI18n.apply(document,document.getElementById('capability-language')?.value||'en');
    }
    function filterRows(){
      const q=filter.value.trim().toLowerCase();for(const r of rows)r.tr.hidden=!!q&&!`${r.feature.label} ${r.feature.api} ${r.feature.group}`.toLowerCase().includes(q);
      for(const c of cards){const showing=[...c.querySelectorAll('tbody tr')].filter(x=>!x.hidden).length;c.hidden=showing===0;if(q&&showing)c.open=true;}
    }
    filter.addEventListener('input',filterRows);
    const buttons=['inventory-btn','active-btn','storage-btn','clear-btn'].map(x=>document.getElementById(x));
    const storageConsent=document.getElementById('storage-consent');
    let busy=false;let runError='';
    const syncButtons=()=>{buttons.forEach(b=>b.disabled=busy);buttons[2].disabled=busy||!storageConsent.checked;};
    storageConsent.addEventListener('change',syncButtons);syncButtons();
    const doRun=async fn=>{if(busy)return;busy=true;runError='';syncButtons();
      try{await fn();}catch(e){runError='Operation was not completed; no result was promoted.';}
      finally{busy=false;syncButtons();update();}};
    buttons[0].addEventListener('click',()=>doRun(()=>inventory(env,s)));
    buttons[1].addEventListener('click',()=>doRun(()=>runActive(env,s)));
    buttons[2].addEventListener('click',()=>{if(!storageConsent.checked)return;doRun(()=>runStorage(env,s,true));});
    buttons[3].addEventListener('click',()=>{if(busy)return;s=state();storageConsent.checked=false;runError='';syncButtons();update();});
    update();return {state:()=>s,update};
  }
  const api=Object.freeze({SCHEMA,GROUPS,CATALOG,VALID_STATUS,state,presenceOf,inventory,activeIds,storageIds,activeCheck,runActive,runStorage,report,init});
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  if(global.document&&global.document.getElementById('capability-groups'))init(global.document,global);
})(typeof globalThis==='object'?globalThis:this);
