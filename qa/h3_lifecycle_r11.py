#!/usr/bin/env python3
"""R11 public-only WebTransport session lifecycle fixture.
Source-stable child of R10 #25. Actual pinned Chromium and app-owned Go H3.
Never uses custom trust bypass, protected sites, proxy or endpoint discovery.
"""
import json,pathlib,sys
from playwright.sync_api import sync_playwright
import h3_owned_browser_r8 as b
OUT=pathlib.Path("artifacts/r11-h3-closure")
OUT.mkdir(parents=True,exist_ok=True)
receipt={"schema":"browserparity.h3-lifecycle-r11/v1",
 "evidence":"PUBLIC_GHA_REAL_BROWSER_SYNTHETIC",
 "cases":[],"pageErrors":[],"unexpectedHttp":[],"menloHIL":"NOT_RUN",
 "scope":"127.0.0.1_H3_ONLY"}
JS=r"""async (mode) => {
 const hash = Uint8Array.from(atob(document.querySelector('#cert-hash').value), c=>c.charCodeAt(0));
 const endpoint='https://127.0.0.1:6121/webtransport';
 let transport, timer;
 try{
  transport=new WebTransport(endpoint,{serverCertificateHashes:[{algorithm:'sha-256',value:hash}]});
  const closed=transport.closed.then(()=> 'CLOSED',e=>'CLOSED_ERROR:'+ (e?.name||'UNKNOWN'));
  if(mode==='close_before_ready'){
   transport.close({closeCode:0,reason:'synthetic-cancel-before-ready'});
   const outcome=await Promise.race([
    closed,
    new Promise(resolve=>{timer=setTimeout(()=>resolve('TIMEOUT'),3000)})
   ]);
   return {phase:'PRE_READY',outcome};
  }
  await Promise.race([
    transport.ready,
    new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('READY_TIMEOUT')),5000)})
  ]);
  clearTimeout(timer);
  transport.close({closeCode:0,reason:'synthetic-close'});
  const settled=await Promise.race([
   closed,
   new Promise(resolve=>{timer=setTimeout(()=>resolve('TIMEOUT'),3000)})
  ]);
  if(settled==='TIMEOUT')return {phase:'AFTER_READY',closed:settled,reuse:'NOT_RUN'};
  let reuse='NOT_RUN';
  try {
   const s=await transport.createBidirectionalStream();
   reuse='UNEXPECTED_CREATED';
   try{await s.writable.abort();}catch(e){}
  }catch(e){reuse='DENIED';}
  return {phase:'AFTER_READY',closed:settled,reuse};
 }catch(e){return {phase:'ERROR',reason:e?.name||'UNKNOWN'};}
 finally{clearTimeout(timer);try{transport?.close({closeCode:0,reason:'synthetic-finally'});}catch(e){}}
}"""
def case(browser,name,mode):
 ctx=browser.new_context(accept_downloads=False,permissions=[],service_workers="block")
 try:
  page=ctx.new_page()
  page.route("**/*",b.guard)
  page.on("pageerror",lambda e:receipt["pageErrors"].append(type(e).__name__))
  response=page.goto(b.URL0,wait_until="domcontentloaded",timeout=12000)
  if not response or response.status!=200:raise AssertionError("loopback source unavailable")
  if page.evaluate("typeof WebTransport")!="function":raise AssertionError("WebTransport API absent")
  if page.locator("#status").inner_text()!="NOT_RUN":raise AssertionError("automatic app transport effect")
  data=page.evaluate(JS,mode)
  print("OBSERVED",name,json.dumps(data,sort_keys=True),flush=True)
  if mode=='ready_then_close':
   if data.get("phase")!="AFTER_READY":raise AssertionError("did not establish cert-pinned H3 session")
   if data.get("reuse")!="DENIED":raise AssertionError("closed session was reused or did not finish")
   if data.get("closed") not in ("CLOSED","CLOSED_ERROR:WebTransportError"):
    raise AssertionError("no bounded closure evidence")
  else:
   if data.get("phase")!="PRE_READY":raise AssertionError("pre-ready cancellation not exercised")
   if data.get("outcome")=="TIMEOUT":raise AssertionError("pre-ready close did not settle")
  return {"name":name,"status":"PASS","phase":data["phase"],
          "reuse":data.get("reuse","NOT_APPLICABLE"),"closure":data.get("closed",data.get("outcome","UNKNOWN"))}
 finally:ctx.close()
def main():
 if not b.ROOT.is_file():raise AssertionError("owned Go fixture missing")
 process,_=b.launch()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(headless=True,chromium_sandbox=True)
   receipt["chromiumMajor"]=browser.version.split(".")[0]
   try:
    for name,mode in [("ready_close_reuse_denial","ready_then_close"),
                      ("cancel_pre_ready","close_before_ready")]:
     try:receipt["cases"].append(case(browser,name,mode))
     except Exception as e:
      receipt["cases"].append({"name":name,"status":"FAIL",
       "reason":type(e).__name__+": "+str(e)[:160]})
      print("FAIL",name,type(e).__name__,str(e)[:160],flush=True)
   finally:browser.close()
 finally:
  b.stop(process)
  receipt["serverRetired"]=(process.poll() is not None)
if __name__=="__main__":
 try:main()
 except Exception as e:
  receipt["fatal"]=type(e).__name__+": "+str(e)[:180]
  print("FATAL",receipt["fatal"],flush=True)
 finally:
  failed=sum(c["status"]!="PASS" for c in receipt["cases"])+int("fatal" in receipt)+len(receipt["pageErrors"])+len(b.RECEIPT["unexpectedHttpRequests"])+int(not receipt.get("serverRetired",False))
  receipt["summary"]={"passed":sum(c["status"]=="PASS" for c in receipt["cases"]),"failed":failed}
  (OUT/"receipt.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
  print("RESULT",json.dumps(receipt["summary"]),flush=True)
 sys.exit(1 if failed else 0)
