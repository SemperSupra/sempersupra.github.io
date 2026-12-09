"""Disposable localhost-only Guacamole browser QA, synthetic credentials only.
This tests neither Menlo nor production authentication and contacts no real host.
"""
import json, pathlib, hashlib, subprocess, os
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

# Verify the exact backing IP against Docker, not a caller-provided private host.
BASE=os.environ.get('GUAC_BROWSER_BASE','')
parsed=urlsplit(BASE)
assert parsed.scheme=='http' and parsed.path=='/guacamole/' and parsed.port==8080
container_ip=subprocess.check_output(['docker','inspect','--format','{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}','r17-guacamole'],text=True).strip()
assert container_ip and parsed.hostname==container_ip,'Guacamole origin differs from the disposable Docker container'
ALLOWED_NETLOC=parsed.netloc
OUT=pathlib.Path('artifacts/guac-r17')
OUT.mkdir(parents=True,exist_ok=True)
AUTH=pathlib.Path('.r17-guac-secret/auth.json')

def only_fixture(route):
    parts=urlsplit(route.request.url)
    if (parts.scheme=='http' and parts.netloc==ALLOWED_NETLOC) or parts.scheme in ('data','blob'):
        route.continue_()
    else:route.abort()

def visit(browser, mode, creds):
    context=browser.new_context(accept_downloads=False, permissions=[], service_workers='block',locale='en-US')
    context.route('**/*',only_fixture)
    events={'websockets':[],'requests':[],'page_errors':[]}
    page=context.new_page()
    page.on('websocket',lambda ws:events['websockets'].append(ws.url))
    page.on('pageerror',lambda exc:events['page_errors'].append(str(exc)[:280]))
    page.on('request',lambda r:events['requests'].append(r.url) if '/tunnel' in r.url or '/api/tokens' in r.url else None)
    if mode=='http-fallback':
        context.route_web_socket('**/websocket-tunnel*',lambda ws:ws.close())
    try:
        response=page.goto(BASE,wait_until='domcontentloaded',timeout=20000)
        assert response is not None and response.status==200, f'guac-root={response.status if response else None}'
        username=page.locator('input[name="username"], input[type="text"]').first
        password=page.locator('input[type="password"]').first
        username.wait_for(state='visible',timeout=15000)
        username.fill(creds['username']);password.fill(creds['password'])
        password.press('Enter')
        # Guacamole 1.6.0 may automatically enter the sole authorized
        # connection. A hidden client-panel <h3> carries the same title, so
        # generic get_by_text().first incorrectly selects that hidden node.
        # Source: apache/guacamole-client@1.6.0 home/templates/connection.html
        # exposes a.home-connection > span.name as the actionable home link.
        page.wait_for_function("""() => Boolean(
            document.querySelector('a.home-connection')
            || document.querySelector('.client-view'))""",timeout=20000)
        home=page.locator('a.home-connection').filter(has_text='Synthetic RFB')
        if home.count():
            home.first.wait_for(state='visible',timeout=10000)
            home.first.click()
            route='VISIBLE_HOME_CONNECTION'
        else:
            assert page.locator('.client-view').count()>0,'Neither authorized home entry nor active client view'
            route='GUACAMOLE_AUTO_ENTERED_SINGLE_CONNECTION'
        print('GUAC_R18_NAVIGATION',json.dumps({'mode':mode,'route':route}),flush=True)
        display=page.locator('canvas:visible').first
        display.wait_for(state='visible',timeout=20000)
        page.wait_for_timeout(1500)
        canvas_count=page.locator('canvas:visible').count()
        assert canvas_count>0,'Guacamole visible graphics canvas not present'
        filepath=OUT/f'guacamole-{mode}.png'
        page.screenshot(path=str(filepath),full_page=False)
        tunnel_ws=[u for u in events['websockets'] if 'websocket-tunnel' in u]
        tunnel_http=[u for u in events['requests'] if '/tunnel' in u]
        if mode=='websocket':assert tunnel_ws,'no WebSocket tunnel observed'
        else: assert tunnel_http,'HTTP fallback tunnel requests not observed'
        assert not events['page_errors'],events['page_errors']
        return {'mode':mode,'state':'BROWSER_UI_RENDERED','canvas_count':canvas_count,
                'websocket_tunnel_observed':bool(tunnel_ws),'http_tunnel_observed':bool(tunnel_http),
                'page_errors':events['page_errors'],'screenshot_sha256':hashlib.sha256(filepath.read_bytes()).hexdigest()}
    finally:context.close()

def main():
    creds=json.loads(AUTH.read_text())
    results=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        try:
            for mode in ('websocket','http-fallback'):
                results.append(visit(browser,mode,creds))
        finally:browser.close()
    raw=subprocess.check_output(['docker','logs','r17-vnc'],stderr=subprocess.STDOUT,text=True)
    updates=raw.count('RFB_UPDATE_SENT')
    assert updates>=2,f'RFB updates below requested two sessions: {updates}'
    receipt={'classification':'PUBLIC_GHA_REAL_CHROMIUM_GUACAMOLE_SYNTHETIC_ISOLATED',
             'guacamoleVersion':'1.6.0','runs':results,'rfb_updates':updates,
             'menloHIL':'NOT_RUN','sovereignNetwork':'NOT_CONTACTED',
             'unrestrictedServiceAccess':'NOT_TESTED','browserBackendAuth':'SYNTHETIC_FILE_MAPPING_ONLY'}
    (OUT/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print('GUAC_R17_RESULT',json.dumps({'modes':[r['mode'] for r in results],
                                       'rfb_updates':updates,'status':'PASS','menloHIL':'NOT_RUN'}))
if __name__=='__main__':main()
