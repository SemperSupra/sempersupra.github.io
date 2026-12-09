#!/usr/bin/env python3
"""Public-only BrowserParity R2 environment envelope study, no work systems.

Scope: disposable Playwright Chromium against public, synthetic GitHub Pages fixture.
Read-only resource/theme/graphics observations plus an isolated temporary OPFS
roundtrip in the GHA lab; no remote uploads, account data, credentials, or
navigations outside the exact public fixture origin.
"""
import json
import pathlib
import sys
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

SITE = "https://sempersupra.github.io/experiments/runtime-census/capabilities.html"
HOST = "sempersupra.github.io"
PATH_PREFIX = "/experiments/runtime-census/"
OUT = pathlib.Path("artifacts/runtime-envelope-r2")
OUT.mkdir(parents=True, exist_ok=True)
receipt = {
    "schema": "browserparity.public-runtime-envelope-r2/lab1",
    "evidence": "PUBLIC_ANONYMOUS_REAL_BROWSER_NOT_MENLO",
    "cases": [], "blocked_outbound": [], "page_errors": [],
    "handling": "PUBLIC_SYNTHETIC_GHA_ONLY"
}

PROBE = r"""async ({storageOptIn}) => {
  const b = (x, cuts, names) => x == null ? "UNKNOWN" :
    names[cuts.findIndex(c => x <= c) >= 0 ? cuts.findIndex(c => x <= c) : names.length-1];
  const result = {
    themeJS: matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light",
    reducedMotion: matchMedia("(prefers-reduced-motion: reduce)").matches,
    hover: matchMedia("(hover: hover)").matches,
    viewportCategory: innerWidth < 600 ? "mobile" : "desktop",
    dprCategory: b(devicePixelRatio, [1,2], ["<=1","<=2",">2"]),
    logicalCoresCategory: b(navigator.hardwareConcurrency, [2,4,8], ["<=2","<=4","<=8",">8"]),
    deviceMemoryCategory: b(navigator.deviceMemory, [4,8], ["<=4GiB","<=8GiB",">8GiB"]),
    secureContext: isSecureContext,
    crossOriginIsolated: crossOriginIsolated,
    webgl: {},
    webgpu: {status:"NOT_RUN"},
    storage: {status:storageOptIn ? "NOT_RUN" : "CONSENT_NOT_GIVEN"},
    themeVisual: "UNKNOWN",
    fontFixture: "NOT_RUN"
  };
  const style = document.createElement("style");
  style.textContent = ".bp-envelope-theme{color:rgb(8,10,12)}@media(prefers-color-scheme:dark){.bp-envelope-theme{color:rgb(230,232,234)}}";
  const sample = document.createElement("div");
  sample.className = "bp-envelope-theme";
  sample.style.cssText = "position:fixed;top:2px;right:2px;font:18px system-ui;z-index:1";
  sample.textContent = "BrowserParity · Deutsch · ไทย";
  document.head.append(style); document.body.append(sample);
  try {
    const tone = getComputedStyle(sample).color;
    result.themeVisual = tone === "rgb(230, 232, 234)" ? "dark" : tone === "rgb(8, 10, 12)" ? "light" : "INCONCLUSIVE";
    result.fontFixture = {
      en_de_th_visible: sample.getBoundingClientRect().width > 20,
      bundled_webfont_not_required: true,
      no_local_font_enumeration: true
    };
  } finally { style.remove(); sample.remove(); }
  for(const [id,kind] of [["webgl1","webgl"],["webgl2","webgl2"]]) {
    const c=document.createElement("canvas");c.width=1;c.height=1;
    let gl;
    try {
      gl=c.getContext(kind,{preserveDrawingBuffer:true,failIfMajorPerformanceCaveat:true});
      if(!gl){result.webgl[id]={status:"NO_CONTEXT"};continue;}
      gl.clearColor(1,0,0,1);gl.clear(gl.COLOR_BUFFER_BIT);
      const px=new Uint8Array(4);gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,px);
      result.webgl[id]={status:px[0]===255&&px[1]===0&&px[2]===0&&px[3]===255&&gl.getError()===gl.NO_ERROR ? "PIXEL_VERIFIED" : "PIXEL_MISMATCH"};
    } catch(e){result.webgl[id]={status:"INCONCLUSIVE",reason:e?.name||"Error"};}
    finally{if(gl){try{gl.getExtension("WEBGL_lose_context")?.loseContext();}catch(e){}}}
  }
  async function webgpuCompute() {
    if(!navigator.gpu) return {status:"API_UNAVAILABLE"};
    const adapter=await navigator.gpu.requestAdapter();
    if(!adapter) return {status:"NO_ADAPTER"};
    const device=await adapter.requestDevice();
    let buffer,read;
    try {
      buffer=device.createBuffer({size:4,usage:GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_SRC});
      read=device.createBuffer({size:4,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ});
      const shader=device.createShaderModule({code:"@group(0) @binding(0) var<storage,read_write> v:array<u32>; @compute @workgroup_size(1) fn main(){v[0]=42u;}"});
      const pipeline=device.createComputePipeline({layout:"auto",compute:{module:shader,entryPoint:"main"}});
      const group=device.createBindGroup({layout:pipeline.getBindGroupLayout(0),entries:[{binding:0,resource:{buffer}}]});
      const enc=device.createCommandEncoder(),pass=enc.beginComputePass();
      pass.setPipeline(pipeline);pass.setBindGroup(0,group);pass.dispatchWorkgroups(1);pass.end();
      enc.copyBufferToBuffer(buffer,0,read,0,4);device.queue.submit([enc.finish()]);
      await read.mapAsync(GPUMapMode.READ);
      const value=new Uint32Array(read.getMappedRange())[0];read.unmap();
      return {status:value===42?"COMPUTE_VERIFIED":"COMPUTE_MISMATCH",coreFeatures:device.features?.has("core-features-and-limits")===true};
    } finally {try{read?.destroy();buffer?.destroy();device.destroy();}catch(e){}}
  }
  try{
    result.webgpu = await Promise.race([
      webgpuCompute(),
      new Promise(resolve=>setTimeout(()=>resolve({status:"INCONCLUSIVE_TIMEOUT"}),3500))
    ]);
  }catch(e){result.webgpu={status:"INCONCLUSIVE",reason:e?.name||"Error"};}
  if(navigator.storage?.estimate){
    try{
      const e=await navigator.storage.estimate();
      result.storage.quotaBucket = b((e.quota||0)/(1024*1024),[100,1000,10000],["<=100MiB","<=1GiB","<=10GiB",">10GiB"]);
      result.storage.persisted = await navigator.storage.persisted?.()===true;
    } catch(e){result.storage.estimate="INCONCLUSIVE";}
  }
  if(storageOptIn){
    const root=await navigator.storage?.getDirectory?.();
    if(!root){result.storage.status="OPFS_UNAVAILABLE";}
    else{
      const name="bp-envelope-"+crypto.randomUUID();
      let opened=false,verified=false,clean=false;
      try{
        const handle=await root.getFileHandle(name,{create:true});opened=true;
        const w=await handle.createWritable();await w.write("known-synthetic-fixture");await w.close();
        const file=await handle.getFile();verified=(await file.text())==="known-synthetic-fixture";
      }catch(e){result.storage.opfsReason=e?.name||"Error";}
      finally{if(opened){try{await root.removeEntry(name);clean=true;}catch(e){clean=false;}}}
      result.storage.status=verified&&clean?"OPFS_ROUNDTRIP_AND_DELETE_VERIFIED":clean?"OPFS_TEST_FAILED":"OPFS_CLEANUP_UNPROVEN";
    }
  }
  return result;
}"""

def allowed_route(route):
    req = route.request
    url = urlsplit(req.url)
    okay = (url.scheme == "https" and url.hostname == HOST and
            url.port in (None, 443) and
            url.path.startswith(PATH_PREFIX) and req.method == "GET")
    if okay:
        route.continue_()
    else:
        receipt["blocked_outbound"].append({"method":req.method,"category":"OUTSIDE_FIXTURE_ORIGIN"})
        route.abort()

cases = [
    ("desktop-light-en", "en-US", "light", 1280, 800, True),
    ("desktop-dark-en", "en-US", "dark", 1280, 800, False),
    ("mobile-dark-de", "de-DE", "dark", 390, 844, False),
    ("mobile-light-th", "th-TH", "light", 390, 844, False),
]

def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, chromium_sandbox=True)
        receipt["browserMajor"] = browser.version.split(".")[0]
        try:
            for label,locale,scheme,w,h,write in cases:
                context = browser.new_context(
                    viewport={"width":w,"height":h}, color_scheme=scheme, locale=locale,
                    accept_downloads=False, permissions=[], service_workers="block")
                page = context.new_page()
                page.route("**/*",allowed_route)
                page.on("pageerror",lambda e: receipt["page_errors"].append(type(e).__name__))
                try:
                    resp = page.goto(SITE,wait_until="domcontentloaded",timeout=30000)
                    assert resp is not None and resp.status == 200
                    page.wait_for_function(
                      "() => {try{return JSON.parse(document.querySelector('#capabilities-report').textContent).schema==='browserparity.runtime-capabilities/v1'}catch(e){return false}}",
                      timeout=12000)
                    obs = page.evaluate(PROBE,{"storageOptIn":write})
                    assert obs["themeJS"] == scheme,obs["themeJS"]
                    assert obs["themeVisual"] == scheme,obs["themeVisual"]
                    if label in ("desktop-light-en","mobile-dark-de"):
                        page.screenshot(path=str(OUT/(label+".png")),full_page=False)
                    receipt["cases"].append({"label":label,"status":"OBSERVED","observation":obs})
                    print("OBSERVED",label,obs["webgl"],obs["webgpu"]["status"],obs["storage"]["status"],flush=True)
                except Exception as exc:
                    receipt["cases"].append({"label":label,"status":"FAIL","reason":str(exc)[:280]})
                    print("FAILED",label,str(exc)[:200],flush=True)
                finally:
                    context.close()
        finally:
            browser.close()
    fails=sum(c["status"]!="OBSERVED" for c in receipt["cases"])
    fails+=len(receipt["blocked_outbound"])+len(receipt["page_errors"])
    receipt["summary"]={"cases":len(receipt["cases"]),"passed":sum(c["status"]=="OBSERVED" for c in receipt["cases"]),
                        "failed":fails,"provenance":"PUBLIC_GHA_SYNTHETIC_NOT_MENLO"}
    (OUT/"receipt.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("RESULT",json.dumps(receipt["summary"]),flush=True)
    return 1 if fails else 0

if __name__=="__main__":
    try: sys.exit(main())
    except Exception as e:
        receipt["fatal"]={"kind":type(e).__name__,"detail":str(e)[:250]}
        (OUT/"receipt.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n",encoding="utf-8")
        raise
