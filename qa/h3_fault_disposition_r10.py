#!/usr/bin/env python3
"""R10 deterministic app-layer no-ACK disposition on bounded WebTransport datagram.

The server intentionally withholds one synthetic reply. This is NOT a
measurement of QUIC packet loss, covert traffic, or production reliability.
Only 127.0.0.1 fixtures may be used. No network/proxy fallback.
"""
import json,pathlib,sys
from playwright.sync_api import sync_playwright
import h3_owned_browser_r8 as b
b.OUT=pathlib.Path("artifacts/r10-h3-fault")
b.OUT.mkdir(parents=True,exist_ok=True)
b.RECEIPT["schema"]="browserparity.h3-fault-r10/v1"
b.RECEIPT["faultModel"]="DETERMINISTIC_SERVER_OMISSION_NOT_NETWORK_LOSS"
b.RECEIPT["h3Datagram"]="ACTUAL_BROWSER_DATAGRAM_CLIENT_SEND"
def main():
 if not b.ROOT.is_file():raise AssertionError("bounded pinned Go fixture missing")
 proc,hash1=b.launch()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(headless=True,chromium_sandbox=True)
   b.RECEIPT["chromiumMajor"]=browser.version.split(".")[0]
   try:
    for name,url,expected in [
     ("normal_stream_datagram",b.URL0+"?scenario=valid","VERIFIED_STREAM_DATAGRAM"),
     ("deliberately_omitted_datagram_ack",b.URL0+"?scenario=drop","EXPECTED_NO_ACK_TIMEOUT"),
     ("invalid_cert_denied",b.URL0+"?scenario=wronghash","REJECTED"),
     ("different_origin_denied",b.URL2+"?scenario=origin","REJECTED")
    ]:
     b.record(name,lambda name=name,url=url,expected=expected:b.browser_case(browser,name,url,expected))
   finally:browser.close()
 finally:b.stop(proc)
 proc2,hash2=b.launch()
 try:
  b.RECEIPT["cases"].append({"name":"ephemeral_certificate_rotation",
   "status":"PASS" if hash1!=hash2 else "FAIL",
   "result":"ROTATED" if hash1!=hash2 else "REUSED"})
 finally:b.stop(proc2)
if __name__=="__main__":
 try:main()
 except Exception as e:
  b.RECEIPT["fatal"]=type(e).__name__+": "+str(e)[:200]
  print("FATAL",b.RECEIPT["fatal"],flush=True)
 finally:
  failures=sum(c["status"]!="PASS" for c in b.RECEIPT["cases"])+int("fatal" in b.RECEIPT)+len(b.RECEIPT["unexpectedHttpRequests"])+len(b.RECEIPT["pageErrors"])
  b.RECEIPT["summary"]={"passed":sum(c["status"]=="PASS" for c in b.RECEIPT["cases"]),
   "failed":failures,"scope":"PUBLIC_LOOPBACK_NOT_MENLO"}
  (b.OUT/"receipt.json").write_text(json.dumps(b.RECEIPT,sort_keys=True,indent=2)+"\n")
  print("RESULT",json.dumps(b.RECEIPT["summary"]),flush=True)
 sys.exit(1 if failures else 0)
