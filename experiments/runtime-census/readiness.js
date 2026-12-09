/* BrowserParity public-safe runtime workload planning v1.
   Consumes only in-page capability census results after an operator click.
   This is a feasibility advisory, never a deployment or authorization decision.
*/
(function (global) {
  'use strict';
  const SCHEMA='browserparity.runtime-readiness/v1';
  // kind=functional requires a bounded functional oracle; surface only needs API
  // presence and MUST remain explicitly unqualified for a complete application.
  const NEEDS=Object.freeze({
    execution:Object.freeze({javascript:'functional',dom_elements:'functional',fetch_same_origin:'functional',css_grid:'surface'}),
    rich_editor:Object.freeze({javascript:'functional',shadow_dom:'functional',dedicated_worker:'functional',custom_elements:'surface',resize_observer:'surface'}),
    wasm_compute:Object.freeze({wasm_scalar:'functional',dedicated_worker:'functional',readable_stream:'functional'}),
    threaded_wasm:Object.freeze({wasm_scalar:'functional',wasm_shared_memory:'functional',dedicated_worker:'functional',cross_origin_isolation:'flag',shared_array_buffer:'surface'}),
    graphics_3d:Object.freeze({canvas_2d:'functional',webgl2:'functional'}),
    gpu_compute:Object.freeze({webgpu:'surface',secure_context:'flag'}),
    offline_pwa:Object.freeze({secure_context:'flag',manifest_available:'functional',service_worker_register:'surface',cache_storage:'functional'}),
    temporary_storage:Object.freeze({local_storage:'functional',session_storage:'functional',indexed_db:'functional',cache_storage:'functional'}),
    nested_browser:Object.freeze({wasm_scalar:'functional',wasm_shared_memory:'functional',cross_origin_isolation:'flag',dedicated_worker:'functional',webgl2:'functional',cache_storage:'functional'}),
    remote_workspace:Object.freeze({websocket:'surface',web_crypto:'functional',secure_context:'flag'})
  });
  const PROFILE_NAMES=Object.freeze({
    execution:'Basic interactive SPA',rich_editor:'Rich editor / WebUI',wasm_compute:'WASM compute in worker',
    threaded_wasm:'Threaded WASM primitives',graphics_3d:'WebGL 3D primitives',gpu_compute:'WebGPU application',
    offline_pwa:'Offline-capable PWA',temporary_storage:'Temporary browser storage',
    nested_browser:'Browser-in-browser guest',remote_workspace:'Authorized remote browser workspace'
  });
  const ALWAYS_EXTENDED=Object.freeze(new Set([ 'gpu_compute','offline_pwa','temporary_storage','nested_browser','remote_workspace' ]));
  const NEGATIVE=new Set(['UNAVAILABLE','DISABLED','BLOCKED','FAILED']);
  const UNTESTED=new Set(['NOT_RUN','INCONCLUSIVE','POLICY_GATED']);
  const POSITIVE=new Set(['PRESENT','VERIFIED','ENABLED']);
  function grade(observation,kind){
    const status=observation?.status || 'NOT_RUN';
    if(NEGATIVE.has(status))return {status:'MISSING',reason:status};
    if(UNTESTED.has(status)||!POSITIVE.has(status))return {status:'UNTESTED',reason:status};
    if(kind==='flag')return status==='ENABLED'&&observation?.evidence==='READ_ONLY_OBSERVATION'
      ?{status:'SATISFIED',reason:'ENABLED (flag only)'}:{status:'UNTESTED',reason:status};
    if(kind==='surface')return status==='PRESENT'||status==='VERIFIED'
      ?{status:'EXPOSED',reason:status}:{status:'UNTESTED',reason:status};
    // Functional confidence can only come from the bounded fixture, not API presence.
    if(status==='VERIFIED'&&['SYNTHETIC_FUNCTIONAL_TEST','OPT_IN_TEMPORARY_STORAGE_TEST'].includes(observation?.evidence))
      return {status:'SATISFIED',reason:status};
    return {status:'UNTESTED',reason:status};
  }
  function assess(census){
    if(!census||census.schema!=='browserparity.runtime-capabilities/v1'||!Array.isArray(census.features)||census.features.length>200)
      throw new TypeError('unsupported census contract');
    const byId=new Map();
    for(const feature of census.features){
      if(!feature||typeof feature.id!=='string'||byId.has(feature.id)||typeof feature.status!=='string')throw new TypeError('invalid feature');
      byId.set(feature.id,feature);
    }
    const profiles=Object.entries(NEEDS).map(([id,requirements])=>{
      const checks=Object.entries(requirements).map(([feature,kind])=>{
        const result=grade(byId.get(feature),kind);return {feature,kind,...result};
      });
      const missing=checks.filter(x=>x.status==='MISSING');
      const pending=checks.filter(x=>x.status==='UNTESTED');
      const surface=checks.filter(x=>x.status==='EXPOSED');
      let disposition=missing.length?'UNAVAILABLE':pending.length?'INSUFFICIENT_EVIDENCE':
        surface.length||ALWAYS_EXTENDED.has(id)?'NEEDS_WORKLOAD_QUALIFICATION':'BOUNDED_PRIMITIVES_VERIFIED';
      return {id,label:PROFILE_NAMES[id],disposition,checks,
        explanation: disposition==='UNAVAILABLE'?'One or more required APIs or flags were unavailable or failed.':
          disposition==='INSUFFICIENT_EVIDENCE'?'Run the permitted functional checks; API presence or policy gate is not proof.':
          disposition==='NEEDS_WORKLOAD_QUALIFICATION'?'The workload, lifecycle and policy have not been independently qualified.':
          'Only the listed small, synthetic primitives are verified—not an application deployment.'};
    });
    return {schema:SCHEMA,sourceSchema:census.schema,handling:'IN_PAGE_ONLY_NO_EXPORT',
      authorization:'NOT_EVALUATED_NO_PERMISSION_GRANTED',profiles};
  }
  function init(document){
    const button=document.getElementById('readiness-btn'),output=document.getElementById('readiness-list'),status=document.getElementById('readiness-status');
    if(!button||!output||!status)return false;
    button.addEventListener('click',()=>{
      let result;
      try{result=assess(JSON.parse(document.getElementById('capabilities-report').textContent));}
      catch(_){status.textContent='Capability report unavailable or invalid';output.replaceChildren();return;}
      output.replaceChildren();
      for(const entry of result.profiles){
        const li=document.createElement('li');
        li.textContent=entry.label+' — '+entry.disposition+' — '+entry.explanation;
        output.append(li);
      }
      status.textContent='Advisory only: '+result.profiles.length+' workload profiles; no deployment or authorization decision.';
    });
    return true;
  }
  const api=Object.freeze({SCHEMA,NEEDS,PROFILE_NAMES,grade,assess,init});
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  if(global.document) init(global.document);
})(typeof globalThis==='object'?globalThis:this);
