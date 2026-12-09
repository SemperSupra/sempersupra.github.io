#!/usr/bin/env python3
"""R7 disposable public GHA WebTransport HTTP/3 handshake: pinned MIT Go donor.
No proxy, real targets, work network, DPI camouflage or TLS downgrade.
Donor example allows all Origins; do NOT treat as production endpoint security.
"""
import base64, json, pathlib, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright
OUT=pathlib.Path("artifacts/r7-webtransport-go")
OUT.mkdir(parents=True,exist_ok=True)
SHA="58c37d9b959d910e27145dd39f11df7382f9def4"
HTTP="http://127.0.0.1:6120/"
receipt={"schema":"browserparity.h3-r7/v1","evidence":"PUBLIC_GHA_REAL_BROWSER_SYNTHETIC",
 "donorRevision":SHA,"scope":"LOOPBACK_ONLY_NOT_MENLO",
 "streamTests":"NOT_RUN","datagramTests":"NOT_RUN",
 "originPolicy":"DONOR_ALL_ORIGINS_UNQUALIFIED","cases":[],"pageErrors":[],"unexpectedHttp":[]}
def ready(proc):
 deadline=time.monotonic()+110
 while time.monotonic()<deadline:
  if proc.poll() is not None: raise RuntimeError("Go donor exited before readiness")
  try:
   with urllib.request.urlopen(HTTP,timeout=2) as res:
    raw=res.read(32768)
    if res.status==200 and b"connect-form" in raw and b"127.0.0.1:6121" in raw: return
  except (OSError,TimeoutError): pass
  time.sleep(0.5)
 raise TimeoutError("Go donor readiness expired")
def route(route):
 if route.request.url==HTTP and route.request.method=="GET":route.continue_()
 else:receipt["unexpectedHttp"].append("OUTSIDE_LOOPBACK_HTTP");route.abort()
def trial(browser,good):
 context=browser.new_context(accept_downloads=False,permissions=[],service_workers="block")
 try:
  page=context.new_page()
  page.route("**/*",route)
  page.on("pageerror",lambda e:receipt["pageErrors"].append(type(e).__name__))
  response=page.goto(HTTP,wait_until="domcontentloaded",timeout=20000)
  if not response or response.status!=200:raise AssertionError("fixture HTTP unavailable")
  if page.evaluate("typeof WebTransport")!="function":raise RuntimeError("browser WebTransport unavailable")
  if not good:page.locator("#certhash-input").fill(base64.b64encode(bytes(32)).decode().rstrip("="))
  page.locator("#connect-form button").click()
  expected="Connected." if good else "Connection failed."
  page.wait_for_function("(s)=>document.querySelector('#status')?.textContent?.trim()===s",arg=expected,timeout=25000)
  if good:page.screenshot(path=str(OUT/"connected.png"),full_page=False)
  return {"http3":"SESSION_READY" if good else "WRONG_HASH_REJECTED","expectedStatus":expected}
 finally:context.close()
def record(label,func):
 try:
  o=func();receipt["cases"].append({"name":label,"status":"PASS","result":o})
  print("PASS",label,o,flush=True)
 except Exception as e:
  receipt["cases"].append({"name":label,"status":"FAIL","reason":type(e).__name__+": "+str(e)[:250]})
  print("FAIL",label,str(e)[:250],flush=True)
def main():
 actual=subprocess.check_output(["git","-C","donor","rev-parse","HEAD"],text=True,timeout=12).strip()
 if actual!=SHA:raise AssertionError("donor commit drift")
 with (OUT/"donor-loopback.log").open("w",encoding="utf-8") as logfile:
  proc=subprocess.Popen(["go","run",".","-addr","127.0.0.1:6121",
   "-browser-addr","127.0.0.1:6120"],cwd="donor/example/server",
   stdout=logfile,stderr=subprocess.STDOUT)
  try:
   ready(proc)
   with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True,chromium_sandbox=True)
    receipt["chromiumMajor"]=browser.version.split(".")[0]
    try:
     record("valid_p256_cert_hash",lambda:trial(browser,True))
     record("wrong_cert_hash_rejected",lambda:trial(browser,False))
    finally:browser.close()
  finally:
   proc.terminate()
   try:proc.wait(timeout=8)
   except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=8)
if __name__=="__main__":
 try:main()
 except Exception as e:receipt["fatal"]=type(e).__name__+": "+str(e)[:250];print("FATAL",receipt["fatal"],flush=True)
 finally:
  n=sum(x["status"]=="PASS" for x in receipt["cases"])
  failed=sum(x["status"]!="PASS" for x in receipt["cases"])+int("fatal" in receipt)+len(receipt["pageErrors"])+len(receipt["unexpectedHttp"])
  receipt["summary"]={"passed":n,"failed":failed,"scope":"PUBLIC_LOOPBACK_H3_ONLY"}
  (OUT/"receipt.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
  print("RESULT",json.dumps(receipt["summary"]),flush=True)
 sys.exit(1 if failed else 0)
