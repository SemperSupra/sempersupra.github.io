#!/usr/bin/env python3
"""Public-only three-engine BrowserParity census accessibility regression.
No account data, storage writes, external origins or managed browser effects.
"""
import json,os,pathlib,sys
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
ENGINE=os.environ.get("BP_TEST_ENGINE","chromium")
if ENGINE not in ("chromium","firefox","webkit"): raise ValueError("unapproved engine")
URL="https://sempersupra.github.io/experiments/runtime-census/capabilities.html"
OUT=pathlib.Path("artifacts/r7-accessibility")/ENGINE
OUT.mkdir(parents=True,exist_ok=True)
RECEIPT={"schema":"browserparity.visual-accessibility-r7/v1","engine":ENGINE,
         "evidence":"PUBLIC_REAL_BROWSER_TEST","cases":[],
         "unexpectedRequests":[],"pageErrors":[],"menlo":"NOT_RUN"}
CASES=[("en-mobile","en",390,844,"light"),("de-mobile","de",390,844,"light"),
       ("th-mobile","th",390,844,"light"),("en-desktop-dark","en",1280,800,"dark")]
def guard(route):
 q=route.request;u=urlsplit(q.url)
 if u.scheme=="https" and u.hostname=="sempersupra.github.io" and u.port in (None,443) and u.path.startswith("/experiments/runtime-census/") and q.method=="GET":route.continue_()
 else:RECEIPT["unexpectedRequests"].append("UNAPPROVED_ORIGIN");route.abort()
def run(browser,case):
 name,lang,width,height,scheme=case
 context=browser.new_context(viewport={"width":width,"height":height},color_scheme=scheme,
                             permissions=[],accept_downloads=False,service_workers="block")
 try:
  page=context.new_page()
  page.route("**/*",guard)
  page.on("pageerror",lambda e:RECEIPT["pageErrors"].append(type(e).__name__))
  response=page.goto(URL,wait_until="domcontentloaded",timeout=30000)
  assert response and response.status==200,"HTTP"
  page.wait_for_function("""() => {try{
     return JSON.parse(document.querySelector('#capabilities-report').textContent).schema==='browserparity.runtime-capabilities/v1';
   }catch(e){return false}}""",timeout=12000)
  page.locator("#capability-language").select_option(lang)
  assert page.locator("html").get_attribute("lang")==lang
  assert page.get_by_role("heading",level=1).count()==1
  assert page.locator("#capability-groups tbody tr").count()==100
  assert page.locator("#inventory-btn").is_visible()
  assert page.locator("#feature-filter").evaluate("(el)=>!!el.labels?.length")
  assert page.locator("#capability-language").evaluate("(el)=>!!el.labels?.length")
  assert page.locator("#readiness-status").get_attribute("role")=="status"
  initial=json.loads(page.locator("#capabilities-report").text_content())
  assert all(f["status"]=="NOT_RUN" for f in initial["features"])
  layout=page.evaluate("""() => {
    const x=document.createElement('span'); x.textContent='สวัสดี';x.style.font='16px system-ui';document.body.append(x);
    const glyphWidth=x.getBoundingClientRect().width;x.remove();
    return {scrollWidth:document.documentElement.scrollWidth,innerWidth:innerWidth,
       featureY:document.querySelector('#capability-groups .feature-group').getBoundingClientRect().top,glyphWidth};
  }""")
  assert layout["scrollWidth"]<=layout["innerWidth"]+2,"horizontal overflow"
  assert 0<=layout["featureY"]<height,"matrix below first viewport"
  assert layout["glyphWidth"]>1,"Thai glyph layout not demonstrated"
  page.screenshot(path=str(OUT/(name+"-firstfold.png")),full_page=False)
  page.locator("#inventory-btn").focus()
  page.keyboard.press("Tab")
  assert page.locator("#active-btn").evaluate("(el)=>document.activeElement===el"),"keyboard tab order"
  page.locator("#readiness-btn").click()
  assert page.locator("#readiness-list li").count()==10
  after=json.loads(page.locator("#capabilities-report").text_content())
  assert all(f["status"]=="NOT_RUN" for f in after["features"]),"advisory promoted unrun feature"
  page.screenshot(path=str(OUT/(name+"-readiness.png")),full_page=False)
  firstAdvice=page.locator("#readiness-list li").first.inner_text()
  if lang in ("de","th") and "Basic interactive SPA" in firstAdvice:
   RECEIPT.setdefault("findings",[]).append({"name":name,"kind":"PROFILE_ADVICE_ENGLISH_FALLBACK","severity":"LOCALIZATION_GAP"})
  page.evaluate("window.scrollTo(0,0)")
  page.screenshot(path=str(OUT/(name+"-after-assessment-firstfold.png")),full_page=False)
  try:RECEIPT["ariaSample"]=page.locator("#readiness-section").aria_snapshot()[:600]
  except Exception as e:RECEIPT["ariaError"]=type(e).__name__
  return {"name":name,"status":"PASS","lang":lang,"viewport":str(width)+"x"+str(height),
          "colorScheme":scheme,"featureY":round(layout["featureY"],1),
          "keyboard":"PASS","noAutoPromotion":True}
 finally:context.close()
with sync_playwright() as pw:
 browser=getattr(pw,ENGINE).launch(headless=True,**({"chromium_sandbox":True} if ENGINE=="chromium" else {}))
 RECEIPT["browserMajor"]=browser.version.split(".")[0]
 try:
  for case in CASES:
   try:
    result=run(browser,case);RECEIPT["cases"].append(result)
    print("PASS",case[0],"featureY",result["featureY"],flush=True)
   except Exception as e:
    RECEIPT["cases"].append({"name":case[0],"status":"FAIL","reason":type(e).__name__+": "+str(e)[:250]})
    print("FAIL",case[0],type(e).__name__,str(e)[:180],flush=True)
 finally:browser.close()
failed=sum(x["status"]!="PASS" for x in RECEIPT["cases"])+len(RECEIPT["unexpectedRequests"])+len(RECEIPT["pageErrors"])
RECEIPT["summary"]={"passed":sum(x["status"]=="PASS" for x in RECEIPT["cases"]),"failed":failed,
                    "scope":"PUBLIC_ANONYMOUS_REAL_BROWSER"}
(OUT/"receipt.json").write_text(json.dumps(RECEIPT,sort_keys=True,indent=2)+"\n")
print("RESULT",json.dumps(RECEIPT["summary"]),flush=True)
sys.exit(1 if failed else 0)
