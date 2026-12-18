#!/bin/sh
set -e
cd /app/backend
/venv/bin/alembic upgrade head
# Demo data (synthetic patients + demo users). The seed is idempotent and refuses SMARTPAC_ENV=production.
if [ "${SMARTPAC_SEED_DEMO:-false}" = "true" ]; then /venv/bin/python -m app.seed; fi
/venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 &
cd /app/frontend
exec node node_modules/next/dist/bin/next start -p "${PORT:-10000}" -H 0.0.0.0
