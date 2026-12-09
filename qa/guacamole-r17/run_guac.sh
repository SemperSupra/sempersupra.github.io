#!/usr/bin/env bash
# Disposable *public synthetic* Guacamole RDT&E; do not run against real hosts.
set -euo pipefail
cd "$GITHUB_WORKSPACE"
: "${GITHUB_WORKSPACE:?GitHub hosted sandbox required}"
export DOCKER_CLI_HINTS=false
out='artifacts/guac-r17'
secret='.r17-guac-secret'
mkdir -p "$out" "$secret"
trap 'docker rm -f r17-http-only-proxy r17-guacamole r17-guacd r17-vnc >/dev/null 2>&1 || true; docker network rm r17-internal >/dev/null 2>&1 || true; rm -rf .r17-guac-secret' EXIT
# Repo digests independently recovered from successful R20 artifact
# sha256:c660dd999d684e68662c320dcf95ed3b08fa1c58d0092c881751958b0d181f08.
# Content pins are NOT signatures, license reviews or production admission.
export GUACD_IMG='guacamole/guacd@sha256:8974eaa9ba32f713daf311e7cc8cd7e4cdfba1edea39eed75524e78ef4b08f4f'
export GUAC_WEB_IMG='guacamole/guacamole@sha256:f344085e618bb05e22b964b0208dbd06d3468275bac70206f93805245e067b40'
export PYTHON_IMG='python@sha256:758d04216452bb905dc25d2c34792b88c111eb4306b754a4cabb655293fca8a5'
export NGINX_IMG='nginx@sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10'
for img in "$GUACD_IMG" "$GUAC_WEB_IMG" "$PYTHON_IMG" "$NGINX_IMG"; do
  docker pull --quiet "$img" >/dev/null
done
python3 - <<'PY'
import json,subprocess,pathlib,os
refs=[os.environ[name] for name in ('GUACD_IMG','GUAC_WEB_IMG','PYTHON_IMG','NGINX_IMG')]
rows=[]
for img in refs:
    info=json.loads(subprocess.check_output(['docker','image','inspect',img],text=True))[0]
    assert img in info.get('RepoDigests',[]),f'Immutable digest identity differs from requested source: {img.split("@")[0]}'
    rows.append({'image':img,'id':info['Id'],'repo_digests':info.get('RepoDigests',[])})
pathlib.Path('artifacts/guac-r17/images.json').write_text(json.dumps(rows,indent=2)+'\n')
PY
python3 - <<'PY'
import json,pathlib,secrets,xml.sax.saxutils as sax
root=pathlib.Path('.r17-guac-secret')
password=secrets.token_urlsafe(27)
(root/'auth.json').write_text(json.dumps({'username':'synthetic-r17','password':password}))
xml=f'''<user-mapping>
  <authorize username="synthetic-r17" password="{sax.escape(password)}">
    <connection name="Synthetic RFB">
      <protocol>vnc</protocol>
      <param name="hostname">r17-vnc</param>
      <param name="port">5900</param>
      <param name="disable-copy">true</param>
      <param name="disable-paste">true</param>
      <param name="read-only">true</param>
      <param name="enable-sftp">false</param>
    </connection>
  </authorize>
</user-mapping>\n'''
(root/'user-mapping.xml').write_text(xml)
(root/'guacamole.properties').write_text('guacd-hostname: r17-guacd\nguacd-port: 4822\n')
(root/'user-mapping.xml').chmod(0o644)
(root/'guacamole.properties').chmod(0o644)
PY
python3 qa/guacamole-r17/policy_r19.py --selftest
python3 qa/guacamole-r17/policy_r19.py "$secret/user-mapping.xml"
# Docker bridge intentionally internal; only webapp published on localhost.
docker network create --driver bridge --internal r17-internal >/dev/null
docker run -d --name r17-vnc --network r17-internal \
  --cap-drop ALL --security-opt no-new-privileges --read-only \
  -v "$PWD/qa/guacamole-r17/synthetic_rfb.py:/app/server.py:ro" \
  "$PYTHON_IMG" python /app/server.py --port 5900 >/dev/null
docker run -d --name r17-guacd --network r17-internal \
  --cap-drop ALL --security-opt no-new-privileges "$GUACD_IMG" >/dev/null
docker run -d --name r17-guacamole --network r17-internal \
  -e GUACD_HOSTNAME=r17-guacd -e GUACAMOLE_HOME=/etc/guacamole \
  -v "$PWD/$secret:/etc/guacamole:ro" \
  "$GUAC_WEB_IMG" >/dev/null
# A restricted reverse proxy intentionally refuses the WS endpoint while
# forwarding only the fixed Guacamole HTTP origin without response buffering.
# Run configuration syntax and upstream name-resolution checks in a
# one-shot container before launching the long-lived proxy. Docker exec on
# an exited container otherwise reports a misleading OCI namespace error.
# Run the official nginx binary as its non-root uid. The default root
# entrypoint tries to chown /var/cache/nginx, which correctly fails under
# cap-drop ALL. Keep all temp files inside bounded noexec /tmp instead.
docker run --rm --network r17-internal \
  --user 101:101 --entrypoint nginx --cap-drop ALL \
  --security-opt no-new-privileges --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=32m \
  -v "$PWD/qa/guacamole-r17/http_only_nginx.conf:/etc/nginx/nginx.conf:ro" \
  "$NGINX_IMG" -t
docker run -d --name r17-http-only-proxy --network r17-internal \
  --user 101:101 --entrypoint nginx --cap-drop ALL \
  --security-opt no-new-privileges --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=32m \
  -v "$PWD/qa/guacamole-r17/http_only_nginx.conf:/etc/nginx/nginx.conf:ro" \
  "$NGINX_IMG" -g "daemon off;" >/dev/null
# Docker's --internal bridge did not deliver the localhost-published port in
# the first real GHA run. Host -> exact container bridge IP was HTTP 200.
# No host-port publishing; fail closed if Docker cannot prove the identity.
guac_ip=$(docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' r17-guacamole)
test -n "$guac_ip"
export GUAC_BROWSER_BASE="http://$guac_ip:8080/guacamole/"
ready=false
for _ in $(seq 1 80); do
 if curl --noproxy '*' -fsS --max-time 2 "$GUAC_BROWSER_BASE" >/dev/null 2>&1; then ready=true; break; fi
 sleep 2
done
if [ "$ready" != true ]; then
 echo 'FIRST_RED_GUACAMOLE_NOT_READY'
 docker ps -a --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
 python3 - <<'PYDIAG'
import subprocess,json,pathlib,re,urllib.request
secret=json.loads(pathlib.Path('.r17-guac-secret/auth.json').read_text())['password']
for name in ('r17-guacamole','r17-guacd','r17-vnc'):
 try:
  info=json.loads(subprocess.check_output(['docker','inspect',name],text=True))[0]
  nets=info.get('NetworkSettings',{}).get('Networks',{})
  print('CONTAINER_STATE',name,info['State']['Status'],info['State'].get('Health',{}).get('Status','UNKNOWN'))
  print('PORT_BINDINGS',name,info.get('HostConfig',{}).get('PortBindings'))
  for net,details in nets.items():print('NETWORK_BINDING',name,net,details.get('IPAddress','NONE'))
  logs=subprocess.run(['docker','logs','--tail','60',name],text=True,capture_output=True,timeout=5)
  filtered=[line.replace(secret,'[REDACTED]')[:220] for line in (logs.stdout+'\n'+logs.stderr).splitlines()
            if re.search('error|exception|warning|severe|startup|listening|tomcat|failed',line,re.I)]
  print('LOG_DIAGNOSTICS',name,filtered[-12:])
 except Exception as e:print('DIAGNOSTIC_UNAVAILABLE',name,type(e).__name__)
try:
 with urllib.request.urlopen('http://127.0.0.1:8080/guacamole/',timeout=2) as r:
  print('HOST_LOOPBACK_DIAG',r.status)
except Exception as e:print('HOST_LOOPBACK_DIAG',type(e).__name__)
try:
 addr=json.loads(subprocess.check_output(['docker','inspect','r17-guacamole'],text=True))[0]['NetworkSettings']['Networks']['r17-internal']['IPAddress']
 with urllib.request.urlopen(f'http://{addr}:8080/guacamole/',timeout=2) as r:print('HOST_BRIDGE_IP_DIAG',r.status)
except Exception as e:print('HOST_BRIDGE_IP_DIAG',type(e).__name__)
PYDIAG
 # Test reachability within the isolated Docker bridge, without exposing ports.
 docker run --rm --network r17-internal "$PYTHON_IMG" python -c "import urllib.request; print('PEER_INTERNAL_HTTP',urllib.request.urlopen('http://r17-guacamole:8080/guacamole/',timeout=4).status)" || true
 exit 1
fi
proxy_ip=$(docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' r17-http-only-proxy)
test -n "$proxy_ip"
proxy_url="http://$proxy_ip:8080/guacamole/"
if ! curl --noproxy '*' -fsS --max-time 6 "$proxy_url" >/dev/null; then
  echo 'R20_HTTP_ONLY_PROXY_NOT_READY' >&2
  docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' r17-http-only-proxy || true
  docker logs --tail 70 r17-http-only-proxy || true
  exit 1
fi
blocked=$(curl --noproxy '*' -sS -o /dev/null -w '%{http_code}' --max-time 6 "http://$proxy_ip:8080/guacamole/websocket-tunnel")
if [ "$blocked" != "403" ]; then echo "HTTP_ONLY_PROXY_WS_DENIAL_FAILED $blocked" >&2; exit 1; fi
echo 'GUAC_R20_HTTP_PROXY_PRECHECK PASS'
python3 -m pip install --disable-pip-version-check 'playwright==1.62.0' >/dev/null
python3 -m playwright install --with-deps chromium >/dev/null
# Child processes isolate transport modes and bound otherwise hanging
# browser/Guacamole teardown. Every mode emits a checkpoint before teardown.
python3 qa/guacamole-r17/merge_r19.py --selftest
for mode in websocket http-fallback; do
  echo "GUAC_R19_MODE_BEGIN $mode"
  if [ "$mode" = "http-fallback" ]; then
    export GUAC_BROWSER_TARGET=r17-http-only-proxy
    export GUAC_BROWSER_BASE="$proxy_url"
  else
    export GUAC_BROWSER_TARGET=r17-guacamole
    export GUAC_BROWSER_BASE="http://$guac_ip:8080/guacamole/"
  fi
  set +e
  timeout --signal=TERM --kill-after=5s 110s python3 -u qa/guacamole-r17/browser_r19.py --mode "$mode"
  rc=$?
  set -e
  echo "$mode:$rc" >> "$out/mode-exits.txt"
  echo "GUAC_R19_MODE_EXIT $mode $rc"
done
python3 qa/guacamole-r17/merge_r19.py --out "$out"
