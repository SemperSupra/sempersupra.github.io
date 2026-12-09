"""Pure source negatives for public-only loopback transport fixtures."""
import base64
import io
import http.client
import threading
import json
import unittest
import transport_loopback as x


class FixtureNegativeTests(unittest.TestCase):
    def test_exact_origin(self):
        self.assertTrue(x.canonical_ws_origin('http://127.0.0.1:12345',12345))
        for bad in ['http://localhost:12345','http://127.0.0.1:12346',
                    'https://127.0.0.1:12345','http://127.0.0.1:12345.attacker.test',None,'']:
            with self.subTest(bad=bad):
                self.assertFalse(x.canonical_ws_origin(bad,12345))

    def test_immutable_request_shape(self):
        self.assertTrue(x.valid_ws_request({'kind':'SUBSCRIBE','generation':'lab-001','id':'fixture-1'}))
        for bad in [{'kind':'SUBSCRIBE','generation':'lab-002','id':'fixture-1'},
                    {'kind':'SUBSCRIBE','generation':'lab-001','id':'fixture-2'},
                    {'kind':'SUBSCRIBE','generation':'lab-001','id':'fixture-1','data':'work'},
                    {'kind':'TUNNEL','generation':'lab-001','id':'fixture-1'},
                    [],None,'SUBSCRIBE']:
            with self.subTest(bad=bad):
                self.assertFalse(x.valid_ws_request(bad))

    def test_server_frames_roundtrip_length(self):
        encoded=x.ws_text_frame({'type':'DATA','sequence':1,'data':'tick-a'})
        self.assertEqual(encoded[0],0x81)
        self.assertLess(len(encoded),x.BUDGET)
        self.assertEqual(json.loads(encoded[2:].decode())['type'],'DATA')

    def test_unmasked_client_frame_refused(self):
        with self.assertRaisesRegex(ValueError,'mask'):
            x.parse_client_frame(io.BytesIO(b'\x81\x01x'))

    def test_incomplete_client_frame_refused(self):
        with self.assertRaises(ValueError):
            x.parse_client_frame(io.BytesIO(b'\x81\x81\x11'))


    def test_duplicate_keys_and_non_objects_rejected(self):
        with self.assertRaisesRegex(ValueError,'duplicate'):
            x.strict_ws_json('{"kind":"SUBSCRIBE","kind":"SUBSCRIBE","generation":"lab-001","id":"fixture-1"}')
        with self.assertRaisesRegex(ValueError,'expected object'):
            x.strict_ws_json('["SUBSCRIBE"]')

    def test_fragmented_or_reserved_opcode_refused(self):
        with self.assertRaises(ValueError):
            x.parse_client_frame(io.BytesIO(b'\x41\x81\x00\x00\x00\x00x'))

    def test_actual_loopback_host_origin_and_handshake_denials(self):
        server=x.ThreadingHTTPServer(('127.0.0.1',0),x.Handler)
        server.daemon_threads=True
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        port=server.server_address[1]
        def request(path,headers):
            c=http.client.HTTPConnection('127.0.0.1',port,timeout=3)
            try:
                c.request('GET',path,headers=headers)
                r=c.getresponse()
                r.read()
                return r.status
            finally:
                c.close()
        try:
            h={'Host':f'127.0.0.1:{port}'}
            self.assertEqual(request('/read',h),200)
            self.assertEqual(request('/read',{'Host':'other.example'}),403)
            self.assertEqual(request('/ws',{**h,'Origin':'http://elsewhere.example','Upgrade':'websocket','Connection':'Upgrade'}),403)
            self.assertEqual(request('/ws',{**h,'Origin':f'http://127.0.0.1:{port}','Upgrade':'websocket','Connection':'Upgrade','Sec-WebSocket-Version':'13','Sec-WebSocket-Key':'bad'}),400)
            self.assertEqual(request('/unlisted',h),404)
        finally:
            server.shutdown()
            thread.join(timeout=3)
            server.server_close()

    def test_bad_opcodes_refused(self):
        with self.assertRaises(ValueError):
            x.parse_client_frame(io.BytesIO(b'\x82\x81\x00\x00\x00\x00x'))

    def test_oversize_refused(self):
        with self.assertRaises(ValueError):
            x.parse_client_frame(io.BytesIO(bytes([0x81,0xfe,0x10,0x01])))

if __name__ == '__main__':
    unittest.main()
