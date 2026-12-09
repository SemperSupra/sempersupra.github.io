"""R21 independent positive control for the synthetic RFB input-observation sensor.

Only loopback to an in-process synthetic RFB server. Deliberately sends public
test pointer, keyboard and clipboard messages; never any production data.
"""
import socket
import struct
import threading
import time
import unittest
from unittest.mock import patch

import synthetic_rfb as rfb

class InputSensorPositiveControl(unittest.TestCase):
    def test_backend_logs_synthetic_keyboard_pointer_and_clipboard_without_content(self):
        observed=[]
        lock=threading.Lock()
        def intercept(phase, **data):
            if phase == "RFB_INPUT_RECEIVED":
                with lock:observed.append(dict(data))
        with patch.object(rfb, "trace", side_effect=intercept):
            with rfb.Server(("127.0.0.1",0),rfb.Handler) as server:
                thread=threading.Thread(target=server.serve_forever,daemon=True)
                thread.start()
                try:
                    with socket.create_connection(server.server_address,timeout=4) as conn:
                        conn.settimeout(4)
                        self.assertEqual(rfb.exact(conn,12),b"RFB 003.008\n")
                        conn.sendall(b"RFB 003.008\n")
                        self.assertEqual(rfb.exact(conn,2),b"\x01\x01")
                        conn.sendall(b"\x01")
                        self.assertEqual(rfb.exact(conn,4),b"\x00"*4)
                        conn.sendall(b"\x01")
                        self.assertEqual(struct.unpack("!HH",rfb.exact(conn,4)),(rfb.WIDTH,rfb.HEIGHT))
                        self.assertEqual(rfb.exact(conn,16),rfb.PIXEL_FORMAT)
                        n=struct.unpack("!I",rfb.exact(conn,4))[0]
                        self.assertEqual(rfb.exact(conn,n),rfb.NAME)
                        # RFB KeyEvent: type 4, down flag 1, two pad, uint32 key.
                        conn.sendall(b"\x04\x01\x00\x00"+struct.pack("!I",0x41))
                        # RFB PointerEvent: type 5, button mask 1, uint16 x/y.
                        conn.sendall(b"\x05\x01"+struct.pack("!HH",10,8))
                        # RFB ClientCutText: type 6, 3 pads, uint32 length, bytes.
                        clipboard=b"public-synthetic-test"
                        conn.sendall(b"\x06\x00\x00\x00"+struct.pack("!I",len(clipboard))+clipboard)
                        for _ in range(60):
                            with lock:
                                if len(observed)>=3:break
                            time.sleep(.02)
                        with lock:
                            self.assertEqual(sorted(x.get("input_class") for x in observed),
                                             ["clipboard","keyboard","pointer"])
                            self.assertTrue(all(list(x.keys())==["input_class"] for x in observed),
                                            "Input observer must not record keycodes/clipboard contents")
                finally:
                    server.shutdown()
                    thread.join(timeout=3)

if __name__=="__main__":
    unittest.main()
