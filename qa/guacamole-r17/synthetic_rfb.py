"""R17 standalone RFB 3.8 synthetic display for *isolated* Guacamole QA.
Never expose to a real network or use for remote access: no VNC authentication.
"""
import argparse
import json
import socket
import socketserver
import struct
import threading
import time

WIDTH, HEIGHT = 64, 48
PIXEL_FORMAT = struct.pack('!BBBBHHHBBBxxx',32,24,0,1,255,255,255,16,8,0)
NAME = b'BrowserParity R17 synthetic RFB'
FRAME = b''.join(bytes((8, 24, 96, 0)) if (x+y)%2 else bytes((48, 96, 16, 0))
                 for y in range(HEIGHT) for x in range(WIDTH))

def exact(s,n):
    out=b''
    while len(out)<n:
        part=s.recv(n-len(out))
        if not part:raise EOFError(f'needed {n}, received {len(out)}')
        out+=part
    return out

def trace(phase, **data):
    print(json.dumps({'scope':'SYNTHETIC_ISOLATED_RFB_NO_AUTH','phase':phase,**data},sort_keys=True),flush=True)

class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        conn=self.request
        conn.settimeout(8)
        try:
            conn.sendall(b'RFB 003.008\n')
            v=exact(conn,12)
            if v[:4]!=b'RFB ' or v[4:7] not in (b'003', b'004'):return
            conn.sendall(b'\x01\x01')
            if exact(conn,1)!=b'\x01':return
            conn.sendall(b'\0\0\0\0')
            exact(conn,1)
            conn.sendall(struct.pack('!HH', WIDTH,HEIGHT)+PIXEL_FORMAT+struct.pack('!I',len(NAME))+NAME)
            trace('RFB_INITIALIZED',peer='isolated-container')
            frames=0
            last_frame_at=0.0
            while True:
                message=conn.recv(1)
                if not message:return
                kind=message[0]
                if kind==0:exact(conn,19)
                elif kind==2:
                    _,size=struct.unpack('!BH',exact(conn,3))
                    if size>512: return
                    exact(conn,size*4)
                elif kind==3:
                    exact(conn,9)
                    if frames>=512:
                        trace('RFB_FRAME_BUDGET_EXHAUSTED',frames=frames)
                        return
                    # A synthetic unpaced server previously generated ~49k
                    # full-frame updates within seconds. Cap at 20 FPS to
                    # avoid turning the qualification fixture into a load test.
                    pause=max(0.0,0.05-(time.monotonic()-last_frame_at))
                    if pause:time.sleep(pause)
                    conn.sendall(b'\x00\x00\x00\x01'+struct.pack('!HHHHi',0,0,WIDTH,HEIGHT,0)+FRAME)
                    last_frame_at=time.monotonic()
                    frames+=1
                    if frames==1 or frames%10==0:
                        trace('RFB_UPDATE_SENT',frames=frames,bytes=len(FRAME))
                elif kind==4:
                    exact(conn,7)
                    trace('RFB_INPUT_RECEIVED',input_class='keyboard')
                elif kind==5:
                    exact(conn,5)
                    trace('RFB_INPUT_RECEIVED',input_class='pointer')
                elif kind==6:
                    pad=exact(conn,7); n=struct.unpack('!I',pad[-4:])[0]
                    if n>16384:return
                    exact(conn,n)
                    trace('RFB_INPUT_RECEIVED',input_class='clipboard')
                elif kind==150:exact(conn,9)
                elif kind==248:
                    pad=exact(conn,8); n=pad[-1]
                    if n>64:return
                    exact(conn,n)
                else:
                    trace('UNSUPPORTED_CLIENT_MESSAGE',type=kind)
                    return
        except (OSError, EOFError) as e:
            trace('CONNECTION_CLOSED',reason=type(e).__name__)

class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address=True
    daemon_threads=True

def selftest():
    with Server(('127.0.0.1',0),Handler) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with socket.create_connection(server.server_address,timeout=3) as s:
                assert exact(s,12)==b'RFB 003.008\n'
                s.sendall(b'RFB 003.008\n')
                assert exact(s,2)==b'\x01\x01'
                s.sendall(b'\x01')
                assert exact(s,4)==b'\0\0\0\0'
                s.sendall(b'\x01')
                width,height=struct.unpack('!HH',exact(s,4));assert (width,height)==(WIDTH,HEIGHT)
                assert exact(s,16)==PIXEL_FORMAT
                name_len=struct.unpack('!I',exact(s,4))[0];assert exact(s,name_len)==NAME
                s.sendall(b'\x03\x00'+struct.pack('!HHHH',0,0,WIDTH,HEIGHT))
                assert exact(s,4)==b'\x00\x00\x00\x01'
                assert exact(s,12)==struct.pack('!HHHHi',0,0,WIDTH,HEIGHT,0)
                assert exact(s,len(FRAME))==FRAME
                trace('SELFTEST_PASS',width=width,height=height,bytes=len(FRAME))
        finally:server.shutdown();thread.join(timeout=3)

def main():
    arg=argparse.ArgumentParser();arg.add_argument('--selftest',action='store_true');arg.add_argument('--port',type=int,default=5900)
    opts=arg.parse_args()
    if opts.selftest:return selftest()
    with Server(('0.0.0.0',opts.port),Handler) as server:
        trace('READY',port=opts.port)
        server.serve_forever(poll_interval=0.1)
if __name__=='__main__':main()
