#!/usr/bin/env python3
"""BrowserParity #208 disposable loopback HTTP/SSE/WebSocket carrier fixture.

Public synthetic data only. Standard-library server; no internet, credentials,
proxy, tunnel, managed-browser session or cross-domain connection. Playwright
browser case runs only on a public hosted Windows GHA runner.
"""
import base64
import hashlib
import json
import os
import pathlib
import socket
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

G = 'lab-001'
ID = 'fixture-1'
BUDGET = 4096
ROOT = pathlib.Path('artifacts/transport-loopback-r5')
GUID = '258EAFA5-E914-47DA-95CA-C5AB0DC85B11'


def expected_origin(port):
    return f'http://127.0.0.1:{port}'


def canonical_ws_origin(value, port):
    return isinstance(value, str) and value == expected_origin(port)


def valid_ws_request(obj):
    return type(obj) is dict and obj == {'kind': 'SUBSCRIBE', 'generation': G, 'id': ID}


def parse_client_frame(stream):
    first = stream.read(2)
    if len(first) != 2 or first[0] != 0x81:
        raise ValueError('not a complete text frame')
    if not first[1] & 0x80:
        raise ValueError('client must mask')
    length = first[1] & 0x7f
    if length == 126:
        raw = stream.read(2)
        if len(raw) != 2:
            raise ValueError('truncated frame length')
        length = int.from_bytes(raw, 'big')
    if length == 127 or length > BUDGET:
        raise ValueError('frame size not supported')
    key = stream.read(4)
    data = stream.read(length)
    if len(key) != 4 or len(data) != length:
        raise ValueError('truncated mask/payload')
    return bytes(c ^ key[i % 4] for i, c in enumerate(data)).decode('utf-8', 'strict')


def ws_text_frame(obj):
    payload = json.dumps(obj, separators=(',', ':'), sort_keys=True).encode('utf-8')
    if len(payload) > BUDGET:
        raise ValueError('response too large')
    if len(payload) < 126:
        header = bytes([0x81, len(payload)])
    else:
        header = bytes([0x81, 126]) + len(payload).to_bytes(2, 'big')
    return header + payload


def strict_ws_json(text):
    def no_duplicates(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise ValueError('duplicate JSON key')
            out[key] = value
        return out
    obj = json.loads(text, object_pairs_hook=no_duplicates)
    if type(obj) is not dict:
        raise ValueError('expected object')
    return obj


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, fmt, *args):
        return  # never log user-agent, IP, cookie or platform details

    def reply(self, status, content_type, payload):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if len(self.headers.get_all('Host', [])) != 1 or self.headers.get('Host') != f'127.0.0.1:{self.server.server_address[1]}':
            self.reply(403, 'text/plain', b'host-rejected')
            return
        # Request paths are known synthetic fixtures, never used as proxy targets.
        if self.path == '/fixture':
            body = b'<!doctype html><meta charset="utf-8"><title>Transport lab</title><h1>BrowserParity synthetic transport lab</h1><p role="status">Fixture ready</p>'
            self.reply(200, 'text/html; charset=utf-8', body)
        elif self.path == '/read':
            body = json.dumps({'generation': G, 'id': ID, 'result': '42'}).encode()
            self.reply(200, 'application/json', body)
        elif self.path == '/events':
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Connection', 'close')
            self.end_headers()
            for i, value in [(1, 'tick-a'), (2, 'tick-b')]:
                item = json.dumps({'type': 'DATA', 'sequence': i, 'generation': G, 'id': ID, 'data': value}, separators=(',', ':'))
                self.wfile.write(f'event: value\ndata: {item}\n\n'.encode())
                self.wfile.flush()
            self.wfile.write(b'event: complete\ndata: complete\n\n')
            self.wfile.flush()
            self.close_connection = True
        elif self.path == '/ws':
            self.handle_ws()
        else:
            self.reply(404, 'text/plain', b'not-found')

    def handle_ws(self):
        # Disallow ambiguous security-relevant header fields before parsing
        # individual values. HTTPMessage.get() otherwise returns only one
        # occurrence and can silently hide conflicting duplicate fields.
        if len(self.headers.get_all('Origin', [])) != 1:
            self.reply(403, 'text/plain', b'origin-rejected')
            return
        if not canonical_ws_origin(self.headers.get('Origin'), self.server.server_address[1]):
            self.reply(403, 'text/plain', b'origin-rejected')
            return
        for name in ('Upgrade', 'Connection', 'Sec-WebSocket-Version', 'Sec-WebSocket-Key'):
            if len(self.headers.get_all(name, [])) != 1:
                self.reply(400, 'text/plain', b'upgrade-required')
                return
        if self.headers.get('Upgrade', '').lower() != 'websocket' or 'upgrade' not in self.headers.get('Connection', '').lower() or self.headers.get('Sec-WebSocket-Version') != '13':
            self.reply(400, 'text/plain', b'upgrade-required')
            return
        key = self.headers.get('Sec-WebSocket-Key', '')
        try:
            if len(base64.b64decode(key, validate=True)) != 16:
                raise ValueError('invalid-key')
        except Exception:
            self.reply(400, 'text/plain', b'invalid-key')
            return
        accept = base64.b64encode(hashlib.sha1((key + GUID).encode('ascii')).digest()).decode('ascii')
        self.send_response(101, 'Switching Protocols')
        self.send_header('Upgrade', 'websocket')
        self.send_header('Connection', 'Upgrade')
        self.send_header('Sec-WebSocket-Accept', accept)
        self.end_headers()
        self.connection.settimeout(4)
        try:
            request = strict_ws_json(parse_client_frame(self.rfile))
            if not valid_ws_request(request):
                self.connection.sendall(ws_text_frame({'type': 'ERROR', 'code': 'INVALID_SYNTHETIC_REQUEST'}))
                return
            for i, value in [(1, 'tick-a'), (2, 'tick-b')]:
                self.connection.sendall(ws_text_frame({'type': 'DATA', 'sequence': i, 'generation': G, 'id': ID, 'data': value}))
            self.connection.sendall(ws_text_frame({'type': 'COMPLETE'}))
        except (ValueError, json.JSONDecodeError, OSError):
            return
        finally:
            self.close_connection = True


def browser_case():
    engine = os.environ.get('BP_TEST_ENGINE', 'chromium')
    if engine not in ('chromium','firefox','webkit'):
        raise ValueError('unsupported engine')
    from playwright.sync_api import sync_playwright
    receipt = {'schema': 'browserparity.transport-browser-lab/v1',
               'evidence': 'PUBLIC_GHA_REAL_BROWSER_SYNTHETIC', 'cases': [],
               'unexpectedDestinations': 0, 'pageErrors': [], 'webTransport': 'NOT_RUN', 'unexpectedWebSockets':0, 'engine':engine}
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.daemon_threads = True
    host = expected_origin(server.server_address[1])
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as pw:
            browser = getattr(pw,engine).launch(headless=True, **({'chromium_sandbox':True} if engine=='chromium' else {}))
            try:
                context = browser.new_context(accept_downloads=False, permissions=[], service_workers='block')
                try:
                    page = context.new_page()
                    def observe(req):
                        u = urlsplit(req.url)
                        if u.hostname != '127.0.0.1' or u.port != server.server_address[1]:
                            receipt['unexpectedDestinations'] += 1
                    page.on('request', observe)
                    page.on('websocket',lambda ws: receipt.__setitem__('unexpectedWebSockets',receipt['unexpectedWebSockets']+(0 if ws.url == f'ws://127.0.0.1:{server.server_address[1]}/ws' else 1)))
                    page.on('pageerror', lambda e: receipt['pageErrors'].append(type(e).__name__))
                    # Enforce origin isolation at browser route boundary too.
                    page.route('**/*', lambda route: route.continue_() if urlsplit(route.request.url).scheme == 'http' and urlsplit(route.request.url).netloc == f'127.0.0.1:{server.server_address[1]}' and route.request.method == 'GET' else route.abort())
                    response = page.goto(host + '/fixture', wait_until='domcontentloaded', timeout=15000)
                    assert response and response.status == 200
                    assert page.get_by_role('heading', name='BrowserParity synthetic transport lab').is_visible()
                    script = '''async () => {
                      const result = {};
                      const r = await fetch('/read',{credentials:'omit',redirect:'error',cache:'no-store'});
                      if(!r.ok) throw Error('fetch failed');
                      result.fetch = await r.json();
                      result.sse = await new Promise((resolve,reject) => {
                        const es=new EventSource('/events'), items=[];
                        const timer=setTimeout(()=>{es.close();reject(Error('SSE timeout'));},4000);
                        es.addEventListener('value', e => items.push(JSON.parse(e.data)));
                        es.addEventListener('complete', () => {clearTimeout(timer);es.close();resolve(items);});
                        es.onerror=()=>{clearTimeout(timer);es.close();reject(Error('SSE error'));};
                      });
                      result.ws = await new Promise((resolve,reject) => {
                        const ws=new WebSocket('ws://'+location.host+'/ws'),items=[];
                        const timer=setTimeout(()=>{ws.close();reject(Error('WS timeout'));},4000);
                        ws.onopen=()=>ws.send(JSON.stringify({kind:'SUBSCRIBE',generation:'lab-001',id:'fixture-1'}));
                        ws.onmessage=e=>{const x=JSON.parse(e.data);if(x.type==='COMPLETE'){clearTimeout(timer);ws.close();resolve(items);}else if(x.type==='ERROR'){clearTimeout(timer);ws.close();reject(Error('WS error'));}else items.push(x);};
                        ws.onerror=()=>{clearTimeout(timer);ws.close();reject(Error('WS socket error'));};
                      });
                      result.webtransportPresence = typeof WebTransport === 'function'?'PRESENT_ONLY_NOT_TESTED':'UNAVAILABLE';
                      return result;
                    }'''
                    result = page.evaluate(script)
                    assert result['fetch'] == {'generation': G, 'id': ID, 'result': '42'}
                    expect = [{'type': 'DATA', 'sequence': i, 'generation': G, 'id': ID, 'data': val} for i, val in [(1, 'tick-a'), (2, 'tick-b')]]
                    assert result['sse'] == expect
                    assert result['ws'] == expect
                    receipt['cases'] += [
                        {'operation':'read-fixture','carrier':'fetch','status':'VERIFIED'},
                        {'operation':'subscribe-fixture','carrier':'sse','status':'VERIFIED'},
                        {'operation':'subscribe-fixture','carrier':'websocket','status':'VERIFIED'},
                        {'operation':'stream-equivalence','carrier':'sse+websocket','status':'VERIFIED'}]
                    receipt['webTransport'] = result['webtransportPresence']
                    ROOT.mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=str(ROOT/'fixture.png'), full_page=False)
                    # Rejected route does not create an alternate origin or acquire any secret.
                    missing = page.evaluate("async()=> (await fetch('/unlisted',{credentials:'omit'})).status")
                    assert missing == 404
                finally:
                    context.close()
            finally:
                browser.close()
    except Exception as e:
        receipt['fatal'] = {'kind':type(e).__name__, 'message':str(e)[:250]}
        raise
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()
        ROOT.mkdir(parents=True, exist_ok=True)
        receipt['summary'] = {'passed':sum(x['status']=='VERIFIED' for x in receipt['cases']),
                              'unexpectedDestinations':receipt['unexpectedDestinations'],
                              'pageErrorCount':len(receipt['pageErrors']),
                              'unexpectedWebSockets':receipt['unexpectedWebSockets'],
                              'scope':'DISPOSABLE_PUBLIC_LOOPBACK_NOT_MENLO'}
        (ROOT/'receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
    if receipt['unexpectedDestinations'] or receipt['pageErrors'] or receipt['unexpectedWebSockets']:
        raise AssertionError('unexpected egress or page errors')
    if len(receipt['cases']) != 4:
        raise AssertionError('incomplete browser cases')
    print('RESULT '+json.dumps(receipt['summary']),flush=True)


if __name__ == '__main__':
    sys.exit(browser_case() or 0)
