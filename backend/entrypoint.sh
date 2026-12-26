#!/bin/sh
set -e

# Wait for Postgres when DB_HOST is given (docker-compose). On Render the database is already up.
if [ -n "$DB_HOST" ]; then
  echo "Waiting for database at $DB_HOST:${DB_PORT:-5432}…"
  python - <<'PY'
import os, socket, sys, time
host, port = os.environ["DB_HOST"], int(os.environ.get("DB_PORT") or 5432)
for _ in range(60):
    try:
        socket.create_connection((host, port), timeout=2).close()
        sys.exit(0)
    except OSError:
        time.sleep(1)
print("Database not reachable", file=sys.stderr)
sys.exit(1)
PY
  # Sign in once so a wrong password is explained instead of failing inside migrate
  python - <<'PY'
import os, sys, time
import psycopg
kw = dict(host=os.environ["DB_HOST"], port=os.environ.get("DB_PORT") or 5432, dbname=os.getenv("POSTGRES_DB", "ipcm"),
          user=os.getenv("POSTGRES_USER", "ipcm"), password=os.getenv("POSTGRES_PASSWORD", "ipcm"), connect_timeout=5)
for i in range(20):
    try:
        psycopg.connect(**kw).close()
        sys.exit(0)
    except psycopg.OperationalError as e:
        msg = str(e)
        if "password authentication failed" in msg or "does not exist" in msg:
            vol = os.getenv("DB_VOLUME") or "ipcm_pgdata"
            print(f"""
==================================================================
 IPCM cannot sign in to PostgreSQL as "{kw['user']}" on database "{kw['dbname']}".
 {msg.strip().splitlines()[-1]}

 The database volume "{vol}" was created earlier with other
 POSTGRES_DB / POSTGRES_USER / POSTGRES_PASSWORD values. PostgreSQL
 applies these values only when the volume is created the first time,
 so changing them in .env later has no effect on an existing volume.

 Fix — choose one:
  1. Keep the data: put the original values back in .env, or set the
     password inside the database to the one in .env:
       docker compose exec db psql -U {kw['user']} -d {kw['dbname']}
       ALTER USER "{kw['user']}" WITH PASSWORD '<password from .env>';
       \\q
     then: docker compose restart backend
  2. Start empty (DELETES all IPCM data in that volume):
       docker compose down -v      then      docker compose up -d
 See README → Troubleshooting → "password authentication failed".
==================================================================
""", file=sys.stderr)
            sys.exit(1)
        time.sleep(2)   # database still starting
print("Database not ready", file=sys.stderr)
sys.exit(1)
PY
fi

python manage.py migrate --noinput

# Load lookups, settings, role accounts and the first project (DGI) from backend/initial_data the first time only (skipped when a project exists)
if [ "${SEED_DEMO:-0}" = "1" ]; then
  python manage.py seed_demo --if-empty --add-missing
fi

# Rebuild the look-ahead constraints of projects that have none yet (first start after an upgrade); quick when nothing is needed
python manage.py sync_constraints --if-needed

exec "$@"
