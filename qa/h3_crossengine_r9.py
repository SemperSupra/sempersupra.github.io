#!/usr/bin/env python3
"""R9 real WebTransport cross-engine differential. Public loopback only."""
import json,os,pathlib,sys
from playwright.sync_api import sync_playwright
import h3_owned_browser_r8 as fixture
ENGINE=os.environ.get("BP_R9_ENGINE","")
if ENGINE not in ("firefox","webkit"): raise ValueError("unapproved engine")
OUT=pathlib.Path("artifacts/r9-h3-crossengine")/ENGINE
OUT.mkdir(parents=True,exist_ok=True)
receipt={"schema":"browserparity.h3-crossengine-r9/v1","evidence":"PUBLIC_GHA_REAL_BROWSER_SYNTHETIC",
 "engine":ENGINE,"capability":"UNKNOWN","tests":[],"errors":[],
 "operationalWebTransport":"NOT_RUN","menloHIL":"NOT_RUN"}
def api_presence(browser):
 ctx=browser.new_context(accept_downloads=False,permissions=[],service_workers="block")
 try:
  page=ctx.new_page()
  page.route("**/*",fixture.guard)
  resp=page.goto(fixture.URL0,wait_until="domcontentloaded",timeout=20000)
  if not resp or resp.status!=200:raise AssertionError("loopback page failed")
  if page.locator("#status").inner_text()!="NOT_RUN":raise AssertionError("unexpected startup effect")
  return page.evaluate("typeof WebTransport === 'function'")
 finally:ctx.close()
def trial(browser,name,url,expected):
 fixture.RECEIPT["unexpectedHttpRequests"]=[]
 fixture.RECEIPT["pageErrors"]=[]
 result=fixture.browser_case(browser,name,url,expected)
 if fixture.RECEIPT["unexpectedHttpRequests"] or fixture.RECEIPT["pageErrors"]:
  raise AssertionError("unexpected HTTP or page exception")
 return result
def main():
 if not fixture.ROOT.is_file():raise AssertionError("Go owned fixture missing")
 proc,_=fixture.launch()
 try:
  with sync_playwright() as pw:
   browser=getattr(pw,ENGINE).launch(headless=True)
   receipt["browserMajor"]=browser.version.split(".")[0]
   try:
    available=api_presence(browser)
    receipt["capability"]="API_PRESENT" if available else "API_UNAVAILABLE"
    if not available:
     receipt["operationalWebTransport"]="UNAVAILABLE"
     receipt["tests"].append({"name":"API exposed","status":"UNAVAILABLE","evidence":"READ_ONLY_API_PRESENCE"})
     print("OBSERVED",ENGINE,"WEBTRANSPORT_API_UNAVAILABLE",flush=True)
     return
    cases=[
     ("fresh_cert_bidi_stream",fixture.URL0+"?scenario=valid","VERIFIED_STREAM"),
     ("wrong_cert_hash",fixture.URL0+"?scenario=wronghash","REJECTED"),
     ("cross_origin_denial",fixture.URL2+"?scenario=origin","REJECTED")]
    for name,url,expected in cases:
     try:
      r=trial(browser,name,url,expected)
      receipt["tests"].append({"name":name,"status":"VERIFIED","result":r["result"]})
      print("PASS",ENGINE,name,r["result"],flush=True)
     except Exception as e:
      receipt["tests"].append({"name":name,"status":"FAILED",
       "reason":type(e).__name__+": "+str(e)[:250]})
      print("FAIL",ENGINE,name,type(e).__name__,str(e)[:150],flush=True)
    if all(t["status"]=="VERIFIED" for t in receipt["tests"]):
     receipt["operationalWebTransport"]="VERIFIED"
   finally:browser.close()
 finally:fixture.stop(proc)
if __name__=="__main__":
 try:main()
 except Exception as e:
  receipt["errors"].append(type(e).__name__+": "+str(e)[:250])
  print("FATAL",receipt["errors"][-1],flush=True)
 finally:
  failures=len(receipt["errors"])+sum(t["status"]=="FAILED" for t in receipt["tests"])
  receipt["summary"]={"verified":sum(t["status"]=="VERIFIED" for t in receipt["tests"]),
   "unavailable":sum(t["status"]=="UNAVAILABLE" for t in receipt["tests"]),
   "failed":failures,"scope":"PUBLIC_LOOPBACK_NOT_MENLO"}
  (OUT/"receipt.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n",encoding="utf-8")
  print("RESULT",json.dumps(receipt["summary"]),flush=True)
 sys.exit(1 if failures else 0)
