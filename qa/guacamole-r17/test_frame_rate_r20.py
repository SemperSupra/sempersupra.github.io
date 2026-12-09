"""R20: pure localhost-paced synthetic RFB negative/positive control."""
import socket
import struct
import threading
import time
import unittest

import synthetic_rfb as rfb

class PacingTest(unittest.TestCase):
    def test_two_frame_requests_are_bounded_and_paced(self):
        with rfb.Server(("127.0.0.1",0),rfb.Handler) as server:
            runner=threading.Thread(target=server.serve_forever,daemon=True)
            runner.start()
            try:
                with socket.create_connection(server.server_address,timeout=4) as conn:
                    conn.settimeout(4)
                    self.assertEqual(rfb.exact(conn,12),b"RFB 003.008\n")
                    conn.sendall(b"RFB 003.008\n")
                    self.assertEqual(rfb.exact(conn,2),b"\x01\x01")
                    conn.sendall(b"\x01")
                    self.assertEqual(rfb.exact(conn,4),b"\0\0\0\0")
                    conn.sendall(b"\x01")
                    self.assertEqual(struct.unpack("!HH",rfb.exact(conn,4)),(rfb.WIDTH,rfb.HEIGHT))
                    self.assertEqual(rfb.exact(conn,16),rfb.PIXEL_FORMAT)
                    n=struct.unpack("!I",rfb.exact(conn,4))[0]
                    self.assertEqual(rfb.exact(conn,n),rfb.NAME)
                    elapsed=[]
                    for _ in range(2):
                        sent=time.monotonic()
                        conn.sendall(b"\x03\x00"+struct.pack("!HHHH",0,0,rfb.WIDTH,rfb.HEIGHT))
                        self.assertEqual(rfb.exact(conn,4),b"\x00\x00\x00\x01")
                        self.assertEqual(rfb.exact(conn,12),struct.pack("!HHHHi",0,0,rfb.WIDTH,rfb.HEIGHT,0))
                        self.assertEqual(rfb.exact(conn,len(rfb.FRAME)),rfb.FRAME)
                        elapsed.append(time.monotonic()-sent)
                    self.assertGreaterEqual(elapsed[1],0.025,"unpaced hot-loop would violate resource budget")
                    self.assertLess(elapsed[1],1.0,"synthetic pacing must remain responsive")
            finally:
                server.shutdown()
                runner.join(timeout=3)

if __name__=="__main__":
    unittest.main()
