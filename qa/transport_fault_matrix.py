#!/usr/bin/env python3
"""R6 public synthetic loopback attack-surface and lifecycle test matrix.

No target URLs, secrets, proxying, DPI-evasion features or external connections.
Uses only a disposable 127.0.0.1 HTTP/SSE/WebSocket fixture.
"""
import base64
import http.client
import json
import socket
import threading
import unittest
from pathlib import Path
import transport_loopback as lab

OUT=Path('artifacts/r6-transport-faults')

def frame_for(obj, masked=True):
    data=json.dumps(obj,sort_keys=True,separators=(',',':')).encode('utf-8')
    if len(data)>=126: raise ValueError('fixture too large')
    if not masked:return bytes([0x81,len(data)])+data
    key=b'\x01\x02\x03\x04'
    return bytes([0x81,0x80|len(data)])+key+bytes(v^key[i%4] for i,v in enumerate(data))

class FixtureFaultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=lab.ThreadingHTTPServer(('127.0.0.1',0),lab.Handler)
        cls.server.daemon_threads=True
        cls.port=cls.server.server_address[1]
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join(timeout=3)
        cls.server.server_close()
        if cls.thread.is_alive():raise AssertionError('server did not stop')

    def request(self,path,headers=None):
        headers={'Host':f'127.0.0.1:{self.port}',**(headers or {})}
        c=http.client.HTTPConnection('127.0.0.1',self.port,timeout=2)
        try:
            c.request('GET',path,headers=headers)
            r=c.getresponse()
            data=r.read(lab.BUDGET+1)
            return r.status,data
        finally:c.close()

    def websocket(self,extra_headers=None):
        sock=socket.create_connection(('127.0.0.1',self.port),timeout=2)
        sock.settimeout(2)
        h={
            'Host':f'127.0.0.1:{self.port}',
            'Origin':f'http://127.0.0.1:{self.port}',
            'Upgrade':'websocket',
            'Connection':'Upgrade',
            'Sec-WebSocket-Version':'13',
            'Sec-WebSocket-Key':base64.b64encode(bytes(16)).decode('ascii')
        }
        h.update(extra_headers or {})
        req='GET /ws HTTP/1.1\r\n'+''.join(f'{k}: {v}\r\n' for k,v in h.items())+'\r\n'
        sock.sendall(req.encode('ascii'))
        reader=sock.makefile('rb',buffering=0)
        head=b''
        while not head.endswith(b'\r\n\r\n'):
            byte=reader.read(1)
            if not byte or len(head)>1200:raise AssertionError('missing or oversized handshake')
            head+=byte
        status=head.split(b'\r\n')[0]
        return sock,reader,status

    def recv_server_frame(self,reader):
        header=reader.read(2)
        if len(header)!=2: raise AssertionError('missing server frame')
        self.assertEqual(header[0],0x81)
        self.assertFalse(header[1]&0x80)
        length=header[1]&0x7f
        if length==126:
            ln=reader.read(2)
            self.assertEqual(len(ln),2)
            length=int.from_bytes(ln,'big')
        self.assertLess(length,lab.BUDGET+1)
        data=reader.read(length)
        self.assertEqual(len(data),length)
        return json.loads(data)

    def test_static_read_get_only(self):
        status,body=self.request('/read')
        self.assertEqual(status,200)
        self.assertEqual(json.loads(body),{'generation':'lab-001','id':'fixture-1','result':'42'})

    def test_host_spoofing_denied(self):
        for host in ['localhost','elsewhere.example','127.0.0.1','127.0.0.1:99999']:
            with self.subTest(host=host):
                status,_=self.request('/read',{'Host':host})
                self.assertEqual(status,403)

    def test_unknown_paths_not_gateway(self):
        for path in ['/api/proxy','/http://example.test/','/admin','/ws?target=private']:
            with self.subTest(path=path):
                status,_=self.request(path)
                self.assertEqual(status,404)

    def test_origin_bad_denied(self):
        for origin in ['http://elsewhere.test','https://127.0.0.1','null','http://localhost']:
            with self.subTest(origin=origin):
                sock,r,status=self.websocket({'Origin':origin})
                self.assertIn(b'403',status)
                r.close();sock.close()

    def test_wrong_protocol_version_denied(self):
        sock,r,status=self.websocket({'Sec-WebSocket-Version':'12'})
        self.assertIn(b'400',status)
        r.close();sock.close()

    def test_valid_subscribe_yields_only_two_fixture_events(self):
        sock,r,status=self.websocket()
        self.assertIn(b'101',status)
        try:
            sock.sendall(frame_for({'kind':'SUBSCRIBE','generation':'lab-001','id':'fixture-1'}))
            events=[self.recv_server_frame(r) for _ in range(3)]
            self.assertEqual([e['type'] for e in events],['DATA','DATA','COMPLETE'])
            self.assertEqual([e['data'] for e in events[:2]],['tick-a','tick-b'])
            self.assertEqual([e['sequence'] for e in events[:2]],[1,2])
        finally:r.close();sock.close()

    def test_stale_session_cannot_subscribe(self):
        sock,r,status=self.websocket()
        self.assertIn(b'101',status)
        try:
            sock.sendall(frame_for({'kind':'SUBSCRIBE','generation':'lab-002','id':'fixture-1'}))
            event=self.recv_server_frame(r)
            self.assertEqual(event,{'type':'ERROR','code':'INVALID_SYNTHETIC_REQUEST'})
        finally:r.close();sock.close()

    def test_extra_field_cannot_subscribe(self):
        sock,r,status=self.websocket()
        self.assertIn(b'101',status)
        try:
            sock.sendall(frame_for({'kind':'SUBSCRIBE','generation':'lab-001','id':'fixture-1','secret':'test'}))
            event=self.recv_server_frame(r)
            self.assertEqual(event['code'],'INVALID_SYNTHETIC_REQUEST')
        finally:r.close();sock.close()

    def test_duplicate_json_key_is_not_authenticated_operation(self):
        sock,r,status=self.websocket()
        self.assertIn(b'101',status)
        try:
            payload=b'{"kind":"SUBSCRIBE","kind":"SUBSCRIBE","generation":"lab-001","id":"fixture-1"}'
            key=b'\x01\x02\x03\x04'
            sock.sendall(bytes([0x81,0x80|len(payload)])+key+bytes(v^key[i%4] for i,v in enumerate(payload)))
            self.assertEqual(r.read(1),b'')  # server refuses and retires without DATA
        finally:r.close();sock.close()

    def test_unmasked_frames_not_processed(self):
        sock,r,status=self.websocket()
        self.assertIn(b'101',status)
        try:
            sock.sendall(frame_for({'kind':'SUBSCRIBE','generation':'lab-001','id':'fixture-1'},masked=False))
            self.assertEqual(r.read(1),b'')
        finally:r.close();sock.close()

    def test_invalid_key_denied(self):
        sock,r,status=self.websocket({'Sec-WebSocket-Key':'not-a-valid-key'})
        self.assertIn(b'400',status)
        r.close();sock.close()

if __name__=='__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(FixtureFaultTests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    receipt={'schema':'browserparity.transport-faults-r6/v1','evidence':'SYNTHETIC_REAL_LOOPBACK',
             'run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'skipped':len(result.skipped)}
    (OUT/'receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n',encoding='utf-8')
    print('RESULT '+json.dumps(receipt),flush=True)
    raise SystemExit(0 if result.wasSuccessful() else 1)
