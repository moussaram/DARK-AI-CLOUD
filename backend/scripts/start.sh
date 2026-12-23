#!/bin/sh
# Démarrage du conteneur : migrations puis API. Le port vient de $PORT (Render) ou vaut 8000.
set -eu
if [ -z "${DATABASE_URL:-}" ]; then
  echo "ERREUR : la variable d'environnement DATABASE_URL n'est pas définie." >&2
  echo "Render : service web > Environment > DATABASE_URL = « Internal Database URL » de votre base PostgreSQL." >&2
  exit 1
fi
if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  # Neon met la base en veille : le premier essai peut échouer pendant le réveil, on réessaie.
  n=1
  until alembic upgrade head; do
    if [ "$n" -ge "${MIGRATION_ATTEMPTS:-5}" ]; then
      echo "ERREUR : migrations impossibles après $n tentatives." >&2
      exit 1
    fi
    n=$((n + 1))
    echo "Base indisponible, nouvelle tentative ($n) dans 5 s…" >&2
    sleep 5
  done
fi
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips="*"
