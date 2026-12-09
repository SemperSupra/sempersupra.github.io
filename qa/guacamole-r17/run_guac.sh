#!/usr/bin/env bash
# Disposable *public synthetic* Guacamole RDT&E; do not run against real hosts.
set -euo pipefail
cd "$GITHUB_WORKSPACE"
: "${GITHUB_WORKSPACE:?GitHub hosted sandbox required}"
export DOCKER_CLI_HINTS=false
out='artifacts/guac-r17'
secret='.r17-guac-secret'
mkdir -p "$out" "$secret"
trap 'docker rm -f r17-guacamole r17-guacd r17-vnc >/dev/null 2>&1 || true; docker network rm r17-internal >/dev/null 2>&1 || true; rm -rf .r17-guac-secret' EXIT
# Public upstream images only. Version tags are NOT immutable identity;
# record actual RepoDigests for later independent acceptance/pinning.
for img in 'guacamole/guacd:1.6.0' 'guacamole/guacamole:1.6.0' 'python:3.13-alpine'; do
  docker pull --quiet "$img" >/dev/null
done
python3 - <<'PY'
import json,subprocess,pathlib
refs=['guacamole/guacd:1.6.0','guacamole/guacamole:1.6.0','python:3.13-alpine']
rows=[]
for img in refs:
    info=json.loads(subprocess.check_output(['docker','image','inspect',img],text=True))[0]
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
      <param name="disable-clipboard">true</param>
      <param name="enable-sftp">false</param>
    </connection>
  </authorize>
</user-mapping>\n'''
(root/'user-mapping.xml').write_text(xml)
(root/'guacamole.properties').write_text('guacd-hostname: r17-guacd\nguacd-port: 4822\n')
(root/'user-mapping.xml').chmod(0o644)
(root/'guacamole.properties').chmod(0o644)
PY
# Docker bridge intentionally internal; only webapp published on localhost.
docker network create --driver bridge --internal r17-internal >/dev/null
docker run -d --name r17-vnc --network r17-internal \
  --cap-drop ALL --security-opt no-new-privileges --read-only \
  -v "$PWD/qa/guacamole-r17/synthetic_rfb.py:/app/server.py:ro" \
  python:3.13-alpine python /app/server.py --port 5900 >/dev/null
docker run -d --name r17-guacd --network r17-internal \
  --cap-drop ALL --security-opt no-new-privileges guacamole/guacd:1.6.0 >/dev/null
docker run -d --name r17-guacamole --network r17-internal \
  -p 127.0.0.1:8080:8080 \
  -e GUACD_HOSTNAME=r17-guacd -e GUACAMOLE_HOME=/etc/guacamole \
  -v "$PWD/$secret:/etc/guacamole:ro" \
  guacamole/guacamole:1.6.0 >/dev/null
ready=false
for _ in $(seq 1 80); do
 if curl -fsS --max-time 2 http://127.0.0.1:8080/guacamole/ >/dev/null 2>&1; then ready=true; break; fi
 sleep 2
done
if [ "$ready" != true ]; then echo 'GUACAMOLE_NOT_READY' >&2; docker ps -a; exit 1;fi
python3 -m pip install --disable-pip-version-check 'playwright==1.62.0' >/dev/null
python3 -m playwright install --with-deps chromium >/dev/null
python3 qa/guacamole-r17/browser_smoke.py
