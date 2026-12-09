#!/usr/bin/env python3
"""R9 public-only QUIC datagram roundtrip after owned H3 stream qualification.
One bounded synthetic request, no retransmission, no delivery guarantee for
unstable networks. Restricted to loopback Windows GHA; not Menlo.
"""
import json,pathlib,sys
from playwright.sync_api import sync_playwright
import h3_owned_browser_r8 as b
b.OUT=pathlib.Path("artifacts/r9-h3-datagram")
b.OUT.mkdir(parents=True,exist_ok=True)
b.RECEIPT["schema"]="browserparity.h3-datagram-r9/v1"
b.RECEIPT["h3Datagram"]="VERIFY_IF_TRUE"
b.RECEIPT["datagramPolicy"]="BOUNDED_NO_RETRY_NO_RELIABILITY_CLAIM"
def main():
 if not b.ROOT.is_file():raise AssertionError("bounded Go donor fixture missing")
 p,digest=b.launch()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(headless=True,chromium_sandbox=True)
   b.RECEIPT["chromiumMajor"]=browser.version.split(".")[0]
   try:
    b.record("actual_h3_bidi_stream_plus_datagram_ack",lambda:b.browser_case(browser,
       "actual_h3_bidi_stream_plus_datagram_ack",b.URL0+"?scenario=valid","VERIFIED_STREAM_DATAGRAM"))
    b.record("wrong_cert_hash_rejected",lambda:b.browser_case(browser,
       "wrong_cert_hash_rejected",b.URL0+"?scenario=wronghash","REJECTED"))
    b.record("wrong_origin_rejected",lambda:b.browser_case(browser,
       "wrong_origin_rejected",b.URL2+"?scenario=origin","REJECTED"))
   finally:browser.close()
 finally:b.stop(p)
 p2,changed=b.launch()
 try:
  b.RECEIPT["cases"].append({"name":"ephemeral_cert_rotation",
    "status":"PASS" if changed!=digest else "FAIL",
    "result":"ROTATED" if changed!=digest else "REUSED"})
 finally:b.stop(p2)
if __name__=="__main__":
 try:main()
 except Exception as e:
  b.RECEIPT["fatal"]=type(e).__name__+": "+str(e)[:250]
  print("FATAL",b.RECEIPT["fatal"],flush=True)
 finally:
  failures=sum(x["status"]!="PASS" for x in b.RECEIPT["cases"])+int("fatal" in b.RECEIPT)+len(b.RECEIPT["unexpectedHttpRequests"])+len(b.RECEIPT["pageErrors"])
  b.RECEIPT["summary"]={"passed":sum(x["status"]=="PASS" for x in b.RECEIPT["cases"]),
     "failed":failures,"scope":"PUBLIC_OWNED_QUIC_LOOPBACK_ONLY_NOT_MENLO"}
  (b.OUT/"receipt.json").write_text(json.dumps(b.RECEIPT,sort_keys=True,indent=2)+"\n")
  print("RESULT",json.dumps(b.RECEIPT["summary"]),flush=True)
 sys.exit(1 if failures else 0)
