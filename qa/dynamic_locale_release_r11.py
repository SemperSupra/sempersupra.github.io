#!/usr/bin/env python3
"""R11 public Pages dynamic-language release gate: synthetic read-only QA.

Against existing publicly deployed capability census ONLY. No work URLs,
credentials, storage writes, external telemetry or new app publisher.
A currently unreleased fix should fail its live release acceptance gate.
"""
import json,pathlib,sys
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
ROOT=pathlib.Path("artifacts/r11-dynamic-locale")
ROOT.mkdir(parents=True,exist_ok=True)
URL="https://sempersupra.github.io/experiments/runtime-census/capabilities.html"
CASES=[("en","100 feature checks","Basic interactive SPA","Advisory only:"),
       ("de","Fähigkeitsprüfungen","Interaktive SPA","Nur Orientierung:"),
       ("th","การตรวจสอบความสามารถ","เว็บแอป SPA","ข้อมูลเพื่อวางแผน")]
receipt={"schema":"browserparity.dynamic-locale-release-r11/v1",
 "evidence":"PUBLIC_ANONYMOUS_REAL_BROWSER",
 "cases":[],"unexpectedRequests":0,"pageErrors":[],
 "menloHIL":"NOT_RUN","privateSourcePublished":"NOT_ASSERTED"}
def route(r):
 u=urlsplit(r.request.url)
 if u.scheme=="https" and u.hostname=="sempersupra.github.io" and u.path.startswith("/experiments/runtime-census/") and r.request.method=="GET":
  r.continue_()
 else:receipt["unexpectedRequests"]+=1;r.abort()
with sync_playwright() as pw:
 browser=pw.chromium.launch(headless=True,chromium_sandbox=True)
 receipt["chromiumMajor"]=browser.version.split(".")[0]
 try:
  for lang,expect_count,expect_profile,expect_intro in CASES:
   context=browser.new_context(viewport={"width":390,"height":844},
                               permissions=[],accept_downloads=False,service_workers="block")
   try:
    page=context.new_page()
    page.route("**/*",route)
    page.on("pageerror",lambda e:receipt["pageErrors"].append(type(e).__name__))
    response=page.goto(URL,wait_until="domcontentloaded",timeout=30000)
    assert response and response.status==200,"public fixed capability census not served"
    page.wait_for_function("""() => {try{
     return JSON.parse(document.querySelector('#capabilities-report').textContent).schema==='browserparity.runtime-capabilities/v1';
    }catch(e){return false}}""",timeout=12000)
    def runs():return json.loads(page.locator("#capabilities-report").text_content())["runs"]
    before=runs()
    page.locator("#capability-language").select_option(lang)
    page.locator("#readiness-btn").click()
    after=runs()
    count_text=page.locator("#feature-summary").inner_text()
    first=page.locator("#readiness-list li").first.inner_text()
    status=page.locator("#readiness-status").inner_text()
    checks={"countLocalized":expect_count in count_text,
            "profileLocalized":expect_profile in first,
            "statusLocalized":expect_intro in status,
            "zeroAdditionalProbes":after==before,
            "canonicalMachineStatuses":("NOT_RUN" in count_text)}
    observation={"language":lang,"checks":checks,"status":"PASS" if all(checks.values()) else "FAIL"}
    receipt["cases"].append(observation)
    page.screenshot(path=str(ROOT/(lang+"-after-assessment.png")),full_page=False)
    print("OBSERVED",lang,json.dumps(observation,sort_keys=True),flush=True)
   except Exception as e:
    receipt["cases"].append({"language":lang,"status":"FAIL",
                            "error":type(e).__name__+": "+str(e)[:190]})
    print("FAILED",lang,type(e).__name__,str(e)[:190],flush=True)
   finally:context.close()
 finally:browser.close()
failed=sum(c["status"]!="PASS" for c in receipt["cases"])+receipt["unexpectedRequests"]+len(receipt["pageErrors"])
receipt["summary"]={"passed":sum(c["status"]=="PASS" for c in receipt["cases"]),"failed":failed,
 "scope":"CURRENT_PUBLIC_SITE_NOT_PRIVATE_FIX"}
(ROOT/"receipt.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n",encoding="utf-8")
print("RESULT",json.dumps(receipt["summary"]),flush=True)
sys.exit(1 if failed else 0)
