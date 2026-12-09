#!/bin/bash
set -euo pipefail
target=${1:?stage or prod}
new=${2:?ci tag}
[[ "$target" == stage || "$target" == prod ]] || exit 2
[[ "$new" =~ ^ci-[0-9]+$ ]] || exit 2
cd "$HOME/taskflow-$target"
exec 9>.deploy.lock
flock -w 300 9
old=$(sed -n 's/^IMAGE_TAG=//p' .env)
pulled=0
for attempt in 1 2 3; do
 if IMAGE_TAG="$new" docker compose pull app; then pulled=1;break;fi
 sleep 4
done
[[ "$pulled" == 1 ]] || { echo 'Image download failed; previous version retained';exit 1; }
if IMAGE_TAG="$new" docker compose up -d --no-build --wait --wait-timeout 180 && curl -fsS http://127.0.0.1:8002/health && curl -fsS http://127.0.0.1:8002/ >/dev/null; then
 python3 - "$new" <<'PY'
import os,pathlib,sys
p=pathlib.Path('.env')
data='\n'.join('IMAGE_TAG='+sys.argv[1] if line.startswith('IMAGE_TAG=') else line for line in p.read_text().splitlines())+'\n'
fd=os.open('.env.next',os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
with os.fdopen(fd,'w') as f:f.write(data)
os.replace('.env.next','.env')
PY
 echo "Deployed alenadaa/taskflow:$new to taskflow-$target"
else
 echo "Application verification failed; restoring image $old"
 IMAGE_TAG="$old" docker compose up -d --no-build --wait --wait-timeout 180
 exit 1
fi
