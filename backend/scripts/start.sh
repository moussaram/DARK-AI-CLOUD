#!/bin/sh
# Démarrage du conteneur : migrations puis API. Le port vient de $PORT (Render) ou vaut 8000.
set -eu
if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  alembic upgrade head
fi
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips="*"
