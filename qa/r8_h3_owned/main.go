package main

import (
 "context"
 "crypto/ecdsa"
 "crypto/elliptic"
 "crypto/rand"
 "crypto/sha256"
 "crypto/tls"
 "crypto/x509"
 "crypto/x509/pkix"
 _ "embed"
 "encoding/base64"
 "errors"
 "fmt"
 "io"
 "log"
 "math/big"
 "net"
 "net/http"
 "strings"
 "time"

 "github.com/quic-go/quic-go"
 "github.com/quic-go/quic-go/http3"
 "github.com/quic-go/webtransport-go"
)

//go:embed index.html
var clientHTML string

const (
 h3Addr = "127.0.0.1:6121"
 primaryOrigin = "http://127.0.0.1:6120"
 expectedMessage = "ping:lab-001"
 responseMessage = "pong:lab-001"
 maxMessageBytes = 64
 expectedDatagram = "datagram:lab-001"
 responseDatagram = "datagram-ack:lab-001"
 droppedDatagram = "drop:lab-001"
)

func originAllowed(r *http.Request) bool {
 origin := r.Header.Values("Origin")
 return r.Method == http.MethodConnect &&
  r.Host == h3Addr &&
  r.URL.Path == "/webtransport" &&
  r.URL.RawQuery == "" &&
  len(origin) == 1 &&
  origin[0] == primaryOrigin
}

func freshCertificate() (tls.Certificate,string,error) {
 key,err:=ecdsa.GenerateKey(elliptic.P256(),rand.Reader)
 if err!=nil{return tls.Certificate{},"",err}
 serial,err:=rand.Int(rand.Reader,new(big.Int).Lsh(big.NewInt(1),124))
 if err!=nil{return tls.Certificate{},"",err}
 now:=time.Now().UTC()
 tmpl:=x509.Certificate{
  SerialNumber:serial,
  Subject:pkix.Name{CommonName:"localhost"},
  NotBefore:now.Add(-1*time.Minute),
  NotAfter:now.Add(24*time.Hour),
  KeyUsage:x509.KeyUsageDigitalSignature,
  ExtKeyUsage:[]x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth},
  BasicConstraintsValid:true,
  DNSNames:[]string{"localhost"},
  IPAddresses:[]net.IP{net.IPv4(127,0,0,1)},
 }
 der,err:=x509.CreateCertificate(rand.Reader,&tmpl,&tmpl,&key.PublicKey,key)
 if err!=nil{return tls.Certificate{},"",err}
 sum:=sha256.Sum256(der)
 return tls.Certificate{Certificate:[][]byte{der},PrivateKey:key},
  base64.RawStdEncoding.EncodeToString(sum[:]),nil
}

func browserHandler(hash string) http.HandlerFunc {
 html:=strings.ReplaceAll(clientHTML,"%%CERT_HASH%%",hash)
 return func(w http.ResponseWriter,r *http.Request){
  host:=r.Host
  if host!="127.0.0.1:6120"&&host!="127.0.0.1:6122"{http.Error(w,"invalid host",http.StatusForbidden);return}
  if r.Method!="GET"||r.URL.Path!="/"{http.NotFound(w,r);return}
  w.Header().Set("Content-Type","text/html; charset=utf-8")
  w.Header().Set("Cache-Control","no-store")
  w.Header().Set("X-Content-Type-Options","nosniff")
  w.Header().Set("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; connect-src https://127.0.0.1:6121; base-uri 'none'; form-action 'none'")
  _,_=io.WriteString(w,html)
 }
}

func validDatagram(input []byte) bool { return len(input)==len(expectedDatagram) && string(input)==expectedDatagram }

func handleSession(sess *webtransport.Session){
 ctx,cancel:=context.WithTimeout(sess.Context(),6*time.Second)
 defer cancel()
 defer sess.CloseWithError(0,"synthetic-finished")
 str,err:=sess.AcceptStream(ctx)
 if err!=nil{return}
 _=str.SetDeadline(time.Now().Add(5*time.Second))
 body,err:=io.ReadAll(io.LimitReader(str,maxMessageBytes+1))
 if err!=nil||len(body)>maxMessageBytes||string(body)!=expectedMessage{
  str.CancelWrite(0)
  return
 }
 if _,err=str.Write([]byte(responseMessage));err!=nil{return}
 _=str.Close()
 // After the reliable bidirectional stream completes, exercise a separate
 // unreliable QUIC datagram channel. No retries or reliability promise.
 datagram,err:=sess.ReceiveDatagram(ctx)
 if err!=nil{return}
 if string(datagram)==droppedDatagram {
  // Deterministic application omission, NOT proof of packet loss on a network.
  // Keep the session open long enough for the browser to observe a bounded wait.
  select {case <-ctx.Done():case <-time.After(2*time.Second):}
  return
 }
 if !validDatagram(datagram){return}
 if err=sess.SendDatagram([]byte(responseDatagram));err!=nil{return}
 // Let the datagram be transmitted before the session retires.
 select {case <-ctx.Done():case <-time.After(150*time.Millisecond):}
}

func run() error {
 cert,hash,err:=freshCertificate()
 if err!=nil{return err}
 tcp0:=&http.Server{Addr:"127.0.0.1:6120",Handler:browserHandler(hash),ReadHeaderTimeout:2*time.Second}
 tcp2:=&http.Server{Addr:"127.0.0.1:6122",Handler:browserHandler(hash),ReadHeaderTimeout:2*time.Second}
 errCh:=make(chan error,2)
 go func(){errCh<-tcp0.ListenAndServe()}()
 go func(){errCh<-tcp2.ListenAndServe()}()
 tlsConf:=&tls.Config{Certificates:[]tls.Certificate{cert},MinVersion:tls.VersionTLS13}
 h3:=&http3.Server{
  Addr:h3Addr,
  TLSConfig:http3.ConfigureTLSConfig(tlsConf),
  QUICConfig:&quic.Config{EnableDatagrams:true,EnableStreamResetPartialDelivery:true},
 }
 webtransport.ConfigureHTTP3Server(h3)
 mux:=http.NewServeMux()
 h3.Handler=mux
 server:=&webtransport.Server{H3:h3,ApplicationProtocols:[]string{"browserparity-synthetic-v1"},CheckOrigin:originAllowed}
 mux.HandleFunc("/webtransport",func(w http.ResponseWriter,r *http.Request){
  sess,err:=server.Upgrade(w,r)
  if err!=nil{
   // A non-allowed Origin is denied, never upgraded to an application session.
   http.Error(w,"session denied",http.StatusForbidden)
   return
  }
  go handleSession(sess)
 })
 log.Print("synthetic loopback h3 origin-bound fixture initialized")
 select{
 case err=<-errCh:
  if !errors.Is(err,http.ErrServerClosed){return fmt.Errorf("http fixture: %w",err)}
  return errors.New("HTTP fixture terminated unexpectedly")
 default:
 }
 return server.ListenAndServe()
}

func main(){
 if err:=run();err!=nil{log.Fatal(err)}
}
