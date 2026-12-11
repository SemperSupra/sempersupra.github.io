#!/usr/bin/env python3
"""Public-only BrowserParity first-fold causality, desktop/mobile visual witness.

Compares fresh page with the same page after explicitly requesting the 10-profile
advisory. No work sites, cookies, credentials, storage writes, external telemetry,
or changes to the deployed page.
"""
import json
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

URL='https://sempersupra.github.io/experiments/runtime-census/capabilities.html'
ORIGIN='sempersupra.github.io'
PREFIX='/experiments/runtime-census/'
OUT=Path('artifacts/mobile-firstfold-r6')
OUT.mkdir(parents=True,exist_ok=True)
receipt={'schema':'browserparity.mobile-firstfold-r6/v1','evidence':'PUBLIC_ANONYMOUS_REAL_BROWSER',
         'cases':[],'blocked':[],'errors':[], 'scope':'PUBLIC_PROTOTYPE_NOT_MENLO'}
CASES=[('en-390','en',390,844),('de-390','de',390,844),
       ('th-390','th',390,844),('en-375','en',375,812)]

def guard(route):
    req=route.request;u=urlsplit(req.url)
    if u.scheme=='https' and u.hostname==ORIGIN and u.port in (None,443) and u.path.startswith(PREFIX) and req.method=='GET':
        route.continue_()
    else:
        receipt['blocked'].append('OUTSIDE_FIXED_ORIGIN')
        route.abort()

def y_of(page):
    page.evaluate('window.scrollTo(0,0)')
    box=page.locator('#capability-groups details.feature-group').first.bounding_box()
    if not box: raise AssertionError('missing feature group')
    return round(box['y'],2)

with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    try:
        for name,language,width,height in CASES:
            context=browser.new_context(viewport={'width':width,'height':height},
                                        permissions=[],accept_downloads=False,service_workers='block')
            try:
                page=context.new_page()
                page.route('**/*',guard)
                page.on('pageerror',lambda e: receipt['errors'].append(type(e).__name__))
                response=page.goto(URL,wait_until='domcontentloaded',timeout=30000)
                assert response and response.status==200
                page.wait_for_function(
                  """() => {try{return JSON.parse(document.querySelector('#capabilities-report').textContent).schema==='browserparity.runtime-capabilities/v1'}catch(e){return false}}""",
                  timeout=10000)
                page.locator('#capability-language').select_option(language)
                before=y_of(page)
                page.screenshot(path=str(OUT/(name+'-fresh.png')),full_page=False)
                # Reproduce the full deployed QA state; not merely the unrun advisory.
                page.locator('#inventory-btn').click()
                page.wait_for_function("JSON.parse(document.querySelector('#capabilities-report').textContent).runs.inventory === 1",timeout=10000)
                page.locator('#active-btn').click()
                page.wait_for_function("JSON.parse(document.querySelector('#capabilities-report').textContent).runs.active === 1",timeout=45000)
                page.locator('#storage-guide > summary').click()
                page.locator('#storage-consent').check()
                page.locator('#storage-btn').click()
                page.wait_for_function("JSON.parse(document.querySelector('#capabilities-report').textContent).runs.storage === 1",timeout=30000)
                page.locator('#storage-guide > summary').click()
                page.locator('#readiness-btn').click()
                assert page.locator('#readiness-list li').count()==10
                expanded=y_of(page)
                page.screenshot(path=str(OUT/(name+'-assessed.png')),full_page=False)
                again=page.reload(wait_until='domcontentloaded')
                assert again and again.status==200
                page.wait_for_function(
                  """() => {try{return JSON.parse(document.querySelector('#capabilities-report').textContent).schema==='browserparity.runtime-capabilities/v1'}catch(e){return false}}""",
                  timeout=10000)
                page.locator('#capability-language').select_option(language)
                after=y_of(page)
                status='PASS' if before<height and abs(before-after)<=2 else 'FAIL'
                receipt['cases'].append({'name':name,'language':language,'viewport':f'{width}x{height}',
                   'fresh_group_y':before,'assessed_group_y':expanded,'reloaded_group_y':after,
                   'delta_after_assessment':round(expanded-before,2),'assessed_above_fold':expanded<height,
                   'status':status})
                print('OBSERVED',name,'fresh',before,'post_full_assessment',expanded,'after_reload',after,'above_fold_after',expanded<height,'status',status,flush=True)
            except Exception as exc:
                receipt['cases'].append({'name':name,'status':'FAIL','reason':type(exc).__name__+': '+str(exc)[:240]})
                print('FAILED',name,type(exc).__name__,str(exc)[:200],flush=True)
            finally:context.close()
    finally:browser.close()
failed=sum(c['status']!='PASS' for c in receipt['cases'])+len(receipt['blocked'])+len(receipt['errors'])
receipt['summary']={'passed':sum(c['status']=='PASS' for c in receipt['cases']),
                    'failed':failed,'unexpected_host_count':len(receipt['blocked']),
                    'page_error_count':len(receipt['errors'])}
(OUT/'receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n',encoding='utf-8')
print('RESULT',json.dumps(receipt['summary']),flush=True)
raise SystemExit(1 if failed else 0)
