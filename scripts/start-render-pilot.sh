#!/usr/bin/env bash
set -euo pipefail

PYTHONPATH=backend python - <<'PY'
import os
from sqlalchemy.engine import make_url

database = make_url(os.environ['DATABASE_URL']).database or ''
if os.getenv('SECUREEXAM_PILOT') != 'true' or not database.startswith(('secureexam_pilot', 'secureexam_test_')):
    raise SystemExit('El servicio requiere una base de piloto aislada.')
PY

python -m flask --app backend/run.py db upgrade
python -m flask --app backend/run.py seed-roles
python -m flask --app backend/run.py seed-permissions
python -m flask --app backend/run.py seed-pilot
python -m flask --app backend/run.py close-expired-exams

python -m flask --app backend/run.py close-expired-exams --watch --interval 30 &
worker_pid=$!
gunicorn --chdir backend --bind "0.0.0.0:${PORT:-10000}" --workers 1 \
    --access-logformat '%(m)s %(U)s %(s)s %(D)s' run:app &
web_pid=$!

stop_children() {
    kill -TERM "$worker_pid" "$web_pid" 2>/dev/null || true
    wait "$worker_pid" "$web_pid" 2>/dev/null || true
}
trap stop_children EXIT
trap 'exit 0' TERM INT

result=0
wait -n "$worker_pid" "$web_pid" || result=$?
exit "$result"
