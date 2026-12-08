#!/bin/bash
set -euo pipefail
# Called manually or by a TaskFlow-only CI step. No other Compose project is used.
target=${1:?test stage or prod}
bundle=$(realpath "${2:?bundle directory}")
revision=${3:?target revision}
mode=${4:-liquibase}
case "$target" in
 test) app=taskflow-app; db=taskflow-db; net=taskflow-net; envpath="/home/taskflow/taskflow/repo/.env";;
 stage) app=taskflow-stage-app; db=taskflow-stage-db; net=taskflow-stage-net; envpath="$HOME/taskflow-stage/.env";;
 prod) app=taskflow-prod-app; db=taskflow-prod-db; net=taskflow-prod-net; envpath="$HOME/taskflow-prod/.env";;
 *) exit 2;;
esac
[[ "$revision" =~ ^00[23]$ ]] || exit 2
umask 077
mkdir -p "$HOME/taskflow-backups/$target"
exec 9>"$HOME/taskflow-backups/$target/migration.lock"
flock -w 300 9
schema=$(mktemp)
secret=$(mktemp)
trap 'rm -f "$schema" "$secret"' EXIT
docker exec -i "$app" python - < "$bundle/scripts/schema_snapshot.py" > "$schema"
python3 - "$schema" "$bundle/db/schema" "$revision" <<'PY'
import hashlib,json,pathlib,sys
current=json.load(open(sys.argv[1]))
known=[]
for path in pathlib.Path(sys.argv[2]).glob('00[123].json'):
 if json.loads(path.read_text())==current:known.append(path.stem)
if not known:raise SystemExit('Schema drift: current application schema matches no approved revision')
print('Approved current schema revision: '+','.join(known))
print('Before schema SHA256: '+hashlib.sha256(json.dumps(current,sort_keys=True,separators=(',',':')).encode()).hexdigest())
PY
backup="$HOME/taskflow-backups/$target/before-${revision}-$(date -u +%Y%m%dT%H%M%SZ).dump"
docker exec "$db" pg_dump -U taskflow -d taskflow -Fc > "$backup.partial"
test -s "$backup.partial"
docker exec -i "$db" pg_restore --list < "$backup.partial" >/dev/null
mv "$backup.partial" "$backup"
echo "Verified backup: $(basename "$backup")"
printf '%s\n' "$backup" > "$HOME/taskflow-backups/$target/latest.txt"
echo "Backup SHA256: $(sha256sum "$backup" | cut -d' ' -f1)"
python3 - "$envpath" "$secret" <<'PY'
import pathlib,sys
values=dict(line.split('=',1) for line in pathlib.Path(sys.argv[1]).read_text().splitlines() if '=' in line and not line.startswith('#'))
password=values['POSTGRES_PASSWORD'].strip().strip('"').strip("'")
pathlib.Path(sys.argv[2]).write_text('LIQUIBASE_COMMAND_PASSWORD='+password+'\n')
PY
if [[ "$mode" == manual-sql ]]; then
 [[ "$revision" == 002 ]] || exit 2
 docker exec -i "$db" psql -U taskflow -d taskflow -v ON_ERROR_STOP=1 < "$bundle/db/migrations/002_priority.sql"
 echo 'Manual SQL migration002 applied before application deployment'
fi
docker run --rm --network "$net" -v "$bundle/db:/liquibase/changelog:ro" --env-file "$secret" liquibase:4.33.0 --search-path=/liquibase/changelog --changelog-file=changelog.xml --url="jdbc:postgresql://$db:5432/taskflow" --username=taskflow validate
docker run --rm --network "$net" -v "$bundle/db:/liquibase/changelog:ro" --env-file "$secret" liquibase:4.33.0 --search-path=/liquibase/changelog --changelog-file=changelog.xml --url="jdbc:postgresql://$db:5432/taskflow" --username=taskflow update
docker exec -i "$app" python - < "$bundle/scripts/schema_snapshot.py" > "$schema"
if [[ -f "$bundle/db/schema/$revision.json" ]]; then
 python3 - "$schema" "$bundle/db/schema/$revision.json" <<'PY'
import json,sys
assert json.load(open(sys.argv[1]))==json.load(open(sys.argv[2])), 'Migrated schema mismatch'
print('Migrated application schema matches approved target')
PY
fi
docker exec "$db" psql -U taskflow -d taskflow -c 'SELECT id,exectype FROM databasechangelog ORDER BY orderexecuted'
docker exec "$db" psql -U taskflow -d taskflow -c 'SELECT count(*) AS preserved_task_count FROM tasks'
echo "Migration $target revision$revision complete"
