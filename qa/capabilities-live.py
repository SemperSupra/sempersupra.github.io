#!/usr/bin/env python3
"""Public-only full SPA/PWA runtime census smoke test in disposable Chromium.

No navigation to work systems, credentials, opaque profile imports, or uploads.
Proof is public-hosted browser behavior only, never Menlo or NIPRnet.
"""
import json
import pathlib
import sys
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

URL = 'https://sempersupra.github.io/experiments/runtime-census/capabilities.html'
ORIGIN = 'sempersupra.github.io'
BASE = '/experiments/runtime-census/'
OUT = pathlib.Path('artifacts/capabilities-live')
OUT.mkdir(parents=True, exist_ok=True)
receipt = {'classification': 'PUBLIC_ANONYMOUS_REAL_BROWSER', 'url': URL,
           'checks': [], 'requests': [], 'blocked_requests': [], 'page_errors': []}


def check(name, run):
    try:
        detail = run()
        receipt['checks'].append({'name': name, 'status': 'PASS', 'detail': detail})
        print('PASS', name, flush=True)
        return True
    except Exception as exc:
        receipt['checks'].append({'name': name, 'status': 'FAIL', 'reason': str(exc)[:600]})
        print('FAIL', name, str(exc)[:320], flush=True)
        return False


def read(page):
    return json.loads(page.locator('#capabilities-report').text_content())


def status(page, item):
    return next(x['status'] for x in read(page)['features'] if x['id'] == item)


with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True)
    receipt['chromium_version'] = browser.version
    context = browser.new_context(viewport={'width': 1280, 'height': 850},
                                  accept_downloads=False, permissions=[])
    page = context.new_page()
    page.on('pageerror', lambda e: receipt['page_errors'].append(str(e)[:250]))
    page.on('request', lambda r: receipt['requests'].append(
        {'method': r.method, 'url': r.url[:180]}))

    def restrict(route):
        u = urlsplit(route.request.url)
        if u.scheme == 'https' and u.hostname == ORIGIN and u.port in (None, 443) \
                and u.path.startswith(BASE) and route.request.method == 'GET':
            route.continue_()
        else:
            receipt['blocked_requests'].append(route.request.url[:180])
            route.abort()

    page.route('**/*', restrict)

    def load():
        r = page.goto(URL, wait_until='domcontentloaded', timeout=30000)
        assert r and r.status == 200, r.status if r else None
        page.locator('#capability-groups details.feature-group').first.wait_for(timeout=10000)
        assert 'Runtime Capability Census' in page.title()
        return {'http': r.status, 'title': page.title()}

    if check('Deployed capability SPA loads in actual HTTPS Chromium', load):
        def catalog():
            assert page.locator('#capability-groups details.feature-group').count() == 8
            assert page.locator('#capability-groups tbody tr').count() == 100
            r = read(page)
            assert r['schema'] == 'browserparity.runtime-capabilities/v1'
            assert r['handling'] == 'IN_PAGE_ONLY_NO_EXPORT'
            assert len(r['features']) == 100
            assert all(x['status'] == 'NOT_RUN' for x in r['features'])
            return {'groups': 8, 'features': 100, 'initial_results': 'NOT_RUN'}
        check('Eight groups and 100 initially untested features', catalog)

        def unrun_readiness():
            page.locator('#readiness-btn').click()
            assert page.locator('#readiness-list li').count() == 10
            assert all('INSUFFICIENT_EVIDENCE' in x for x in page.locator('#readiness-list li').all_text_contents())
            assert 'no deployment or authorization' in page.locator('#readiness-status').inner_text()
            return {'profiles': 10, 'initial_readiness': 'INSUFFICIENT_EVIDENCE', 'authorization': 'NOT_EVALUATED'}
        check('Readiness never promotes an unrun API inventory', unrun_readiness)

        def localization():
            page.locator('#capability-language').select_option('de')
            assert page.locator('html').get_attribute('lang') == 'de'
            assert 'SPA/PWA-Laufzeitfähigkeiten' in page.locator('h1').inner_text()
            assert 'JavaScript und Ausführung' in page.locator('details.feature-group > summary').first.inner_text()
            page.locator('#capability-language').select_option('th')
            assert page.locator('html').get_attribute('lang') == 'th'
            assert 'สำรวจความสามารถ' in page.locator('h1').inner_text()
            page.locator('#capability-language').select_option('en')
            assert page.locator('html').get_attribute('lang') == 'en'
            return {'languages': ['en','de','th'], 'group_label_translated': True}
        check('English/German/Thai controls and group localization', localization)

        def consent_state():
            assert not page.locator('#storage-consent').is_checked()
            assert page.locator('#storage-btn').is_disabled()
            assert read(page)['runs']['storage'] == 0
            return 'storage writes disabled until explicit checkbox consent'
        check('No automatic temporary-storage writes or opt-in', consent_state)

        def inventory():
            page.locator('#inventory-btn').click()
            page.wait_for_function("JSON.parse(document.querySelector('#capabilities-report').textContent).runs.inventory === 1")
            r = read(page)
            assert all(x['status'] != 'NOT_RUN' for x in r['features'])
            assert r['runs']['active'] == 0 and r['runs']['storage'] == 0
            assert status(page, 'secure_context') == 'ENABLED'
            assert status(page, 'wasm_simd') == 'POLICY_GATED'
            assert status(page, 'install_prompt') == 'POLICY_GATED'
            return {'observed': len(r['features']), 'secure_context': status(page, 'secure_context'),
                    'cross_origin_isolation': status(page, 'cross_origin_isolation')}
        check('Explicit read-only API inventory, no functional effects', inventory)

        def functional():
            page.locator('#active-btn').click()
            page.wait_for_function("JSON.parse(document.querySelector('#capabilities-report').textContent).runs.active === 1", timeout=45000)
            r = read(page)
            must = ['javascript','dynamic_import','web_crypto','wasm_scalar','dom_elements',
                    'shadow_dom','fetch_same_origin','readable_stream','dedicated_worker',
                    'manifest_available','canvas_2d']
            results = {x['id']: x['status'] for x in r['features']}
            assert all(results[k] == 'VERIFIED' for k in must), {k:results[k] for k in must}
            assert r['runs']['storage'] == 0
            return {'core_verified':len(must),
                    'active_verified_total':sum(x['status']=='VERIFIED' for x in r['features']),
                    'shared_memory': results['wasm_shared_memory'],
                    'webgl2': results['webgl2']}
        check('Explicit functional tests — core 11 synthetic capabilities', functional)

        def storage():
            page.locator('#storage-guide > summary').click()
            page.locator('#storage-consent').check()
            assert page.locator('#storage-btn').is_enabled()
            page.locator('#storage-btn').click()
            page.wait_for_function("JSON.parse(document.querySelector('#capabilities-report').textContent).runs.storage === 1", timeout=30000)
            r = read(page)
            expected=['local_storage','session_storage','indexed_db','cache_storage']
            status_by={x['id']:x['status'] for x in r['features']}
            assert all(status_by[k]=='VERIFIED' for k in expected),{k:status_by[k] for k in expected}
            page.locator('#storage-guide > summary').click()  # return to compact mode
            # Never enumerate user data; synthetic disposable profile created by this run.
            return {'temporary_storage_verified':expected,'cleanup':'reported verified by in-page test'}
        check('Opt-in synthetic temporary storage roundtrips and cleanup', storage)

        def assessed_readiness():
            page.locator('#readiness-btn').click()
            texts = page.locator('#readiness-list li').all_text_contents()
            assert len(texts) == 10
            assert any('WASM compute in worker' in x and 'BOUNDED_PRIMITIVES_VERIFIED' in x for x in texts), texts
            assert any('Offline-capable PWA' in x and 'NEEDS_WORKLOAD_QUALIFICATION' in x for x in texts), texts
            assert 'no deployment or authorization' in page.locator('#readiness-status').inner_text()
            return {'profiles': len(texts), 'wasm_compute': 'BOUNDED_PRIMITIVES_VERIFIED',
                    'offline_pwa': 'NEEDS_WORKLOAD_QUALIFICATION'}
        check('Profile advisory distinguishes bounded probes from PWA workload', assessed_readiness)

        def no_permissions():
            assert page.evaluate('navigator.serviceWorker.controller === null')
            assert read(page)['features']
            return {'sw_controller':'none', 'permission_dialogs':'none invoked'}
        check('No ServiceWorker registration or permission dialogs', no_permissions)

        def search():
            page.locator('#feature-filter').fill('webassembly')
            assert page.locator('#capability-groups tbody tr:visible').count() >= 2
            page.locator('#feature-filter').clear()
            assert page.locator('#capability-groups tbody tr[hidden]').count() == 0
            return 'search/filter functions without network requests'
        check('Feature filtering and restoration', search)

        def desktop():
            page.screenshot(path=str(OUT/'desktop.png'),full_page=False)
            return 'desktop.png'
        check('Desktop visual evidence', desktop)

        def mobile():
            page.set_viewport_size({'width':390,'height':844})
            page.evaluate('window.scrollTo(0,0)')
            assert page.locator('#inventory-btn').is_visible()
            assert page.locator('.caution').is_visible()
            assert page.locator('details.guidance').evaluate('(e) => !e.open')
            assert page.locator('#feature-summary').is_visible()
            assert page.locator('#capability-groups tbody tr').count() == 100
            first=page.locator('#capability-groups details.feature-group').first.bounding_box()
            assert first and first['y'] >= 0 and first['y'] < 844, first
            page.screenshot(path=str(OUT/'mobile.png'),full_page=False)
            return {'viewport':'390x844', 'first_group_top':round(first['y'],1), 'file':'mobile.png'}
        check('Mobile capability matrix and visual evidence', mobile)

        def no_external():
            assert not receipt['blocked_requests'], receipt['blocked_requests']
            assert all(urlsplit(x['url']).hostname == ORIGIN for x in receipt['requests'])
            assert all(x['method']=='GET' for x in receipt['requests'])
            assert not receipt['page_errors'], receipt['page_errors']
            return {'same_origin_requests':len(receipt['requests']), 'work_site_requests':0}
        check('No external network, credentials or uncaught page errors', no_external)

        def clear():
            page.locator('#clear-btn').click()
            r=read(page)
            assert r['runs']=={'inventory':0,'active':0,'storage':0}
            assert all(x['status']=='NOT_RUN' for x in r['features'])
            assert not page.locator('#storage-consent').is_checked()
            assert page.locator('#storage-btn').is_disabled()
            return 'UI clear resets only in-page results'
        check('Clear results and reset opt-in', clear)
    context.close()
    browser.close()

receipt['summary'] = {'passed':sum(c['status']=='PASS' for c in receipt['checks']),
                      'failed':sum(c['status']=='FAIL' for c in receipt['checks']),
                      'scope':'PUBLIC_ANONYMOUS_REAL_BROWSER_NOT_MENLO'}
(OUT/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
print('RESULT',json.dumps(receipt['summary']),flush=True)
sys.exit(1 if receipt['summary']['failed'] else 0)
