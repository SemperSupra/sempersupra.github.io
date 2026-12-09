#!/usr/bin/env python3
"""BrowserParity #208 R12 repeated real-browser synthetic QUIC/H3 qualification.

Three independent fresh-browser-context passes for one stream+datagram response
and one intentionally omitted *application* ACK. Descriptive latency only.
Go fixture binds only 127.0.0.1. No network-loss simulation, work targets,
credentials, proxy, monitoring bypass, or transport downgrade.
"""
import json,pathlib,statistics,sys,time
from playwright.sync_api import sync_playwright
import h3_owned_browser_r8 as b
OUT=pathlib.Path("artifacts/r12-h3-repeatability")
OUT.mkdir(parents=True,exist_ok=True)
b.OUT=OUT
receipt={"schema":"browserparity.h3-repeatability-r12/v1",
         "evidence":"PUBLIC_GHA_REAL_BROWSER_SYNTHETIC",
         "syntheticFixture":"OWNED_LOOPBACK_H3",
         "doe":{"factors":{"applicationAck":["present","intentionally_omitted"],
                           "browserContext":["fresh"]},"replicatesPerCell":3},
         "cases":[],"errors":[],"pageErrors":[],"unexpectedHttpRequests":[],
         "menloHIL":"NOT_RUN","claimedNetworkPacketLoss":False}
def percentile(xs,fraction):
 ys=sorted(xs)
 pos=(len(ys)-1)*fraction
 low=int(pos)
 return round(ys[low]+(ys[min(low+1,len(ys)-1)]-ys[low])*(pos-low),2)
def run():
 if not b.ROOT.is_file():raise RuntimeError("approved pinned Go fixture executable missing")
 server,_=b.launch()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(headless=True,chromium_sandbox=True)
   receipt["chromiumMajor"]=browser.version.split(".")[0]
   try:
    for label,scenario,expected in [
        ("ack_present","valid","VERIFIED_STREAM_DATAGRAM"),
        ("ack_omitted","drop","EXPECTED_NO_ACK_TIMEOUT")]:
     for index in range(1,4):
      start=time.perf_counter()
      name=f"{label}-{index}"
      try:
       r=b.browser_case(browser,name,b.URL0+"?scenario="+scenario,expected)
       if b.RECEIPT["unexpectedHttpRequests"] or b.RECEIPT["pageErrors"]:
        raise AssertionError("unexpected outbound HTTP or page script error")
       receipt["cases"].append({"name":name,"factor":label,"status":"PASS",
                "appResult":r["result"],"elapsedMs":round((time.perf_counter()-start)*1000,2)})
       print("PASS",name,expected,flush=True)
      except Exception as e:
       receipt["cases"].append({"name":name,"factor":label,"status":"FAIL",
                 "reason":type(e).__name__+": "+str(e)[:190]})
       print("FAIL",name,type(e).__name__,str(e)[:150],flush=True)
   finally:browser.close()
 finally:
  b.stop(server)
  receipt["serverRetired"]=server.poll() is not None
 for label in ("ack_present","ack_omitted"):
  values=[x["elapsedMs"] for x in receipt["cases"] if x.get("factor")==label and x["status"]=="PASS"]
  if len(values)==3:
   receipt.setdefault("timing",{})[label]={"sampleCount":3,
     "medianMs":round(statistics.median(values),2),"p95ObservedMs":percentile(values,0.95),
     "interpretation":"3_SAMPLES_DESCRIPTIVE_NOT_SLA"}
if __name__=="__main__":
 try:run()
 except Exception as e:
  receipt["errors"].append(type(e).__name__+": "+str(e)[:200])
  print("FATAL",receipt["errors"][-1],flush=True)
 finally:
  failed=sum(c["status"]!="PASS" for c in receipt["cases"])+len(receipt["errors"])+int(not receipt.get("serverRetired",False))
  receipt["summary"]={"passed":sum(c["status"]=="PASS" for c in receipt["cases"]),
     "failed":failed,"scope":"PUBLIC_LOOPBACK_NOT_MENLO"}
  (OUT/"receipt.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n",encoding="utf-8")
  print("RESULT",json.dumps(receipt["summary"]),flush=True)
 sys.exit(1 if failed else 0)
