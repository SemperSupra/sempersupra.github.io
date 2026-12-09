package main
import (
 "crypto/sha256"
 "net/http"
 "net/url"
 "strings"
 "testing"
)
func fixtureRequest(origin string) *http.Request{
 r:=&http.Request{Method:http.MethodConnect,Host:h3Addr,
   URL:&url.URL{Path:"/webtransport"},Header:make(http.Header)}
 if origin!=""{r.Header.Set("Origin",origin)}
 return r
}
func TestStrictOriginPositive(t *testing.T){
 if !originAllowed(fixtureRequest(primaryOrigin)){t.Fatal("known origin denied")}
}
func TestOriginHostAndPathNegatives(t *testing.T){
 cases:=[]struct{name string;mod func(*http.Request)}{
  {"wrong-port",func(r *http.Request){r.Header.Set("Origin","http://127.0.0.1:6122")}},
  {"wrong-host",func(r *http.Request){r.Host="127.0.0.1:6122"}},
  {"missing-origin",func(r *http.Request){r.Header.Del("Origin")}},
  {"duplicate-origins",func(r *http.Request){r.Header.Add("Origin",primaryOrigin)}},
  {"wrong-path",func(r *http.Request){r.URL.Path="/proxy"}},
  {"query",func(r *http.Request){r.URL.RawQuery="target=other"}},
  {"wrong-method",func(r *http.Request){r.Method=http.MethodGet}},
  {"origin-case",func(r *http.Request){r.Header.Set("Origin",strings.ToUpper(primaryOrigin))}},
 }
 for _,testcase:=range cases{t.Run(testcase.name,func(t *testing.T){
  r:=fixtureRequest(primaryOrigin);testcase.mod(r)
  if originAllowed(r){t.Fatal("invalid origin/host/path was accepted")}
 })}
}
func TestBoundedDatagramAllowlist(t *testing.T){
 if !validDatagram([]byte(expectedDatagram)){t.Fatal("known small datagram rejected")}
 for _,bad:=range []string{"", "datagram:lab-002", "datagram-ack:lab-001", expectedDatagram+"!"}{
  if validDatagram([]byte(bad)){t.Fatalf("invalid datagram admitted: %q",bad)}
 }
 if validDatagram(make([]byte,4097)){t.Fatal("oversized datagram admitted")}
}
func TestIntentionalDatagramOmissionDistinctFromValidAck(t *testing.T){
 if droppedDatagram==expectedDatagram || droppedDatagram==responseDatagram { t.Fatal("omission sentinel aliases a valid datagram") }
 if validDatagram([]byte(droppedDatagram)){ t.Fatal("omission sentinel accepted as positive ACK payload") }
}
func TestFreshCertificateEachCall(t *testing.T){
 a,hashA,err:=freshCertificate();if err!=nil{t.Fatal(err)}
 b,hashB,err:=freshCertificate();if err!=nil{t.Fatal(err)}
 if hashA==hashB{t.Fatal("per-run cert hash did not rotate")}
 if len(a.Certificate)!=1||len(b.Certificate)!=1{t.Fatal("missing certificate")}
 if len(sha256.Sum256(a.Certificate[0]))!=32{t.Fatal("bad digest")}
}
