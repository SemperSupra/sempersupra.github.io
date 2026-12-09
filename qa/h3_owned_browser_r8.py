#!/usr/bin/env python3
"""BrowserParity #208 R8 owned-loopback H3 stream and ephemeral identity differential.
Public synthetic browser only. Exact Go donor commit pinned in workflow. No
work app, tenant, proxy, tunnel, DPI camouflage or network results export.
"""
import base64,json,pathlib,re,subprocess,sys,time,urllib.request
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

OUT=pathlib.Path("artifacts/r8-h3-owned")
OUT.mkdir(parents=True,exist_ok=True)
URL0="http://127.0.0.1:6120/"
URL2="http://127.0.0.1:6122/"
ROOT=pathlib.Path("h3owned.exe").absolute()
RECEIPT={"schema":"browserparity.h3-owned-r8/v1","evidence":"PUBLIC_GHA_REAL_BROWSER_SYNTHETIC",
 "cases":[],"unexpectedHttpRequests":[],"pageErrors":[],"h3Stream":"QUALIFIED_IF_PASS",
 "h3Datagram":"NOT_RUN","menloHIL":"NOT_RUN","syntheticOnly":True}

def gethash():
 with urllib.request.urlopen(URL0,timeout=2) as r:
  data=r.read(16384)
 match=re.search(rb'id="cert-hash" type="hidden" value="([^"]+)"',data)
 if not match:raise AssertionError("certificate fixture marker missing")
 decoded=base64.b64decode(match.group(1)+b"==")
 if len(decoded)!=32:raise AssertionError("invalid cert digest shape")
 return decoded

def launch():
 p=subprocess.Popen([str(ROOT)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 deadline=time.monotonic()+15
 while time.monotonic()<deadline:
  if p.poll() is not None:raise AssertionError("Go owned server exited before ready")
  try: return p,gethash()
  except Exception:time.sleep(0.15)
 p.terminate()
 try:p.wait(timeout=4)
 except subprocess.TimeoutExpired:p.kill()
 raise TimeoutError("owned server did not start")

def stop(p):
 if p.poll() is None:
  p.terminate()
  try:p.wait(timeout=5)
  except subprocess.TimeoutExpired:p.kill();p.wait(timeout=5)

def guard(route):
 r=route.request;u=urlsplit(r.url)
 if u.scheme=="http" and u.hostname=="127.0.0.1" and u.port in (6120,6122) and u.path=="/" and r.method=="GET":
  route.continue_()
 else:RECEIPT["unexpectedHttpRequests"].append("UNAPPROVED_ORIGIN");route.abort()

def browser_case(browser,label,url,expected):
 context=browser.new_context(accept_downloads=False,permissions=[],service_workers="block")
 try:
  page=context.new_page()
  page.route("**/*",guard)
  page.on("pageerror",lambda e:RECEIPT["pageErrors"].append(type(e).__name__))
  response=page.goto(url,wait_until="domcontentloaded",timeout=20000)
  if not response or response.status!=200:raise AssertionError("local fixture page unavailable")
  if page.evaluate("typeof WebTransport")!="function":raise RuntimeError("WebTransport API absent")
  if page.locator("#status").inner_text()!="NOT_RUN":raise AssertionError("auto transport effect")
  page.locator("#connect").click()
  page.wait_for_function("(x)=>document.querySelector('#status')?.textContent?.trim()===x",arg=expected,timeout=18000)
  state=page.locator("#status").inner_text().strip()
  if state!=expected:raise AssertionError("unexpected state")
  if expected=="VERIFIED_STREAM":
   page.screenshot(path=str(OUT/"owned-stream.png"),full_page=False)
  return {"name":label,"status":"PASS","result":state}
 finally:context.close()

def record(name,fn):
 try:
  r=fn();RECEIPT["cases"].append(r)
  print("PASS",name,r.get("result",""),flush=True)
 except Exception as e:
  RECEIPT["cases"].append({"name":name,"status":"FAIL","reason":type(e).__name__+": "+str(e)[:250]})
  print("FAIL",name,type(e).__name__,str(e)[:200],flush=True)

def main():
 if not ROOT.is_file():raise AssertionError("pinned Go owned fixture binary missing")
 p,digest=launch()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(headless=True,chromium_sandbox=True)
   RECEIPT["chromiumMajor"]=browser.version.split(".")[0]
   try:
    record("valid_fresh_cert_bidi_stream",lambda:browser_case(browser,"valid_fresh_cert_bidi_stream",URL0+"?scenario=valid","VERIFIED_STREAM"))
    record("incorrect_cert_hash_rejected",lambda:browser_case(browser,"incorrect_cert_hash_rejected",URL0+"?scenario=wronghash","REJECTED"))
    record("other_loopback_origin_rejected",lambda:browser_case(browser,"other_loopback_origin_rejected",URL2+"?scenario=origin","REJECTED"))
   finally:browser.close()
 finally:stop(p)
 # Same executable, second process, fresh per-session identity; no raw key exported.
 p2,digest2=launch()
 try:
  if digest2==digest:
   RECEIPT["cases"].append({"name":"ephemeral_cert_rotation","status":"FAIL","reason":"CERT_HASH_REUSED"})
  else:
   RECEIPT["cases"].append({"name":"ephemeral_cert_rotation","status":"PASS","result":"ROTATED"})
   print("PASS ephemeral_cert_rotation ROTATED",flush=True)
 finally:stop(p2)

if __name__=="__main__":
 try:main()
 except Exception as e:
  RECEIPT["fatal"]=type(e).__name__+": "+str(e)[:250]
  print("FATAL",RECEIPT["fatal"],flush=True)
 finally:
  failures=sum(x["status"]!="PASS" for x in RECEIPT["cases"])+int("fatal" in RECEIPT)+len(RECEIPT["unexpectedHttpRequests"])+len(RECEIPT["pageErrors"])
  RECEIPT["summary"]={"passed":sum(x["status"]=="PASS" for x in RECEIPT["cases"]),
   "failed":failures,"scope":"PUBLIC_GHA_LOOPBACK_H3_NOT_MENLO"}
  (OUT/"receipt.json").write_text(json.dumps(RECEIPT,sort_keys=True,indent=2)+"\n")
  print("RESULT",json.dumps(RECEIPT["summary"]),flush=True)
 sys.exit(1 if failures else 0)
