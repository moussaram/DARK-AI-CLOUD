#!/bin/sh
# Démarrage du conteneur : migrations puis API. Le port vient de $PORT (Render) ou vaut 8000.
set -eu
if [ -z "${DATABASE_URL:-}" ]; then
  echo "ERREUR : la variable d'environnement DATABASE_URL n'est pas définie." >&2
  echo "Render : service web > Environment > DATABASE_URL = « Internal Database URL » de votre base PostgreSQL." >&2
  exit 1
fi
if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  alembic upgrade head
fi
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips="*"
