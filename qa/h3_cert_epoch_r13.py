#!/usr/bin/env python3
"""R13 public-only certificate-epoch stale pin replay witness.

A newly generated self-signed P-256 certificate binds the next *synthetic*
WebTransport-over-HTTP/3 loopback session. The previous public certificate
hash must not authorize the next independent server epoch. No private hosts,
secrets, actual credential replay, TLS bypass, work accounts or network proxy.
"""
import base64,json,pathlib,sys
from playwright.sync_api import sync_playwright
import h3_owned_browser_r8 as b
OUT=pathlib.Path("artifacts/r13-h3-cert-epoch")
OUT.mkdir(parents=True,exist_ok=True)
receipt={"schema":"browserparity.h3-cert-epoch-r13/v1",
 "evidence":"PUBLIC_GHA_REAL_BROWSER_SYNTHETIC",
 "cases":[],"errors":[],"pageErrors":[],"unexpectedHttpRequests":[],
 "sourceFixture":"PINNED_OWNED_LOOPBACK_H3","menloHIL":"NOT_RUN",
 "authProtocol":"NOT_TESTED","nonLoopbackTarget":"NONE"}
def trial(browser,name,stale=None):
 ctx=browser.new_context(accept_downloads=False,permissions=[],service_workers="block")
 try:
  page=ctx.new_page()
  page.route("**/*",b.guard)
  page.on("pageerror",lambda e:receipt["pageErrors"].append(type(e).__name__))
  response=page.goto(b.URL0+"?scenario=valid",wait_until="domcontentloaded",timeout=12000)
  if not response or response.status!=200:raise AssertionError("loopback fixture unavailable")
  if page.evaluate("typeof WebTransport")!="function":raise AssertionError("Chromium WebTransport API unavailable")
  if page.locator("#status").inner_text()!="NOT_RUN":raise AssertionError("unexpected startup transport effect")
  if stale is not None:
   # RED source flaw was editing input.value after the fixture's const certHash
   # had captured the original hash. Construct the actual transport with the
   # exact stale SHA-256 pin instead; no fixture hidden-state indirection.
   verdict=page.evaluate("""async (encoded) => {
     const pin=Uint8Array.from(atob(encoded),c=>c.charCodeAt(0));
     let t, timer;
     try {
       t=new WebTransport('https://127.0.0.1:6121/webtransport',
         {serverCertificateHashes:[{algorithm:'sha-256',value:pin}]});
       t.closed.catch(()=>{});
       return await Promise.race([
         t.ready.then(()=>({phase:'UNEXPECTED_READY'}),e=>({phase:'REJECTED',reason:e?.name||'UNKNOWN'})),
         new Promise(resolve=>{timer=setTimeout(()=>resolve({phase:'PENDING'}),4000);})
       ]);
     }catch(e){return {phase:'CONSTRUCTOR_FAILED',reason:e?.name||'UNKNOWN'};}
     finally{clearTimeout(timer);try{t?.close({closeCode:0,reason:'synthetic-negative'});}catch(e){}}
   }""",base64.b64encode(stale).decode().rstrip("="))
   if verdict.get("phase")!="REJECTED":
    raise AssertionError("STALE_PIN_NOT_EXPLICITLY_REJECTED:"+str(verdict.get("phase")))
   return {"name":name,"status":"PASS","result":"EXPLICIT_CERT_PIN_REJECTED",
           "errorClass":verdict.get("reason")}
  page.locator("#connect").click()
  page.wait_for_function(
   "() => document.querySelector('#status')?.textContent?.trim() === 'VERIFIED_STREAM_DATAGRAM'",
   timeout=14000)
  actual=page.locator("#status").inner_text().strip()
  if actual!="VERIFIED_STREAM_DATAGRAM":raise AssertionError("unexpected positive transport state")
  return {"name":name,"status":"PASS","result":actual}
 finally:ctx.close()
def record(browser,name,stale=None):
 try:
  r=trial(browser,name,stale);receipt["cases"].append(r)
  print("PASS",name,r["result"],flush=True)
 except Exception as e:
  receipt["cases"].append({"name":name,"status":"FAIL",
       "reason":type(e).__name__+": "+str(e)[:250]})
  print("FAIL",name,type(e).__name__,str(e)[:200],flush=True)
def main():
 if not b.ROOT.is_file():raise AssertionError("Go fixture executable missing")
 with sync_playwright() as pw:
  browser=pw.chromium.launch(headless=True,chromium_sandbox=True)
  receipt["chromiumMajor"]=browser.version.split(".")[0]
  try:
   p1,h1=b.launch()
   try:record(browser,"epoch_1_fresh_public_cert_pin")
   finally:b.stop(p1)
   if p1.poll() is None:raise AssertionError("epoch 1 process not retired")
   p2,h2=b.launch()
   try:
    if h1==h2:
     receipt["cases"].append({"name":"epoch_certificate_rotation","status":"FAIL","reason":"REUSED_CERT"})
    else:
     receipt["cases"].append({"name":"epoch_certificate_rotation","status":"PASS","result":"ROTATED"})
     print("PASS epoch_certificate_rotation",flush=True)
    record(browser,"epoch_2_stale_hash_rejected",stale=h1)
    record(browser,"epoch_2_zero_invalid_hash_rejected",stale=bytes(32))
    record(browser,"epoch_2_fresh_hash_accepted")
   finally:b.stop(p2)
   receipt["serverRetired"]=(p2.poll() is not None)
  finally:browser.close()
if __name__=="__main__":
 try:main()
 except Exception as e:
  receipt["errors"].append(type(e).__name__+": "+str(e)[:250])
  print("FATAL",receipt["errors"][-1],flush=True)
 finally:
  failed=sum(c["status"]!="PASS" for c in receipt["cases"])+len(receipt["errors"])+len(receipt["pageErrors"])+len(b.RECEIPT["unexpectedHttpRequests"])+int(not receipt.get("serverRetired",False))
  receipt["summary"]={"passed":sum(c["status"]=="PASS" for c in receipt["cases"]),"failed":failed,
   "scope":"PUBLIC_LOOPBACK_ONLY_NOT_MENLO"}
  (OUT/"receipt.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n",encoding="utf-8")
  print("RESULT",json.dumps(receipt["summary"]),flush=True)
 sys.exit(1 if failed else 0)
