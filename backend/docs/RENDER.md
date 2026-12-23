# Déploiement sur Render

Le Dockerfile est dans `backend/` (pas à la racine) : Render doit donc être configuré avec ce chemin, sinon
l'erreur `failed to read dockerfile: open Dockerfile: no such file or directory` apparaît.

## Option 0 — aucune configuration (Dockerfile racine)
Un `Dockerfile` à la racine du dépôt construit le backend (`COPY backend/…`, le frontend n'est pas envoyé). Un service Render laissé par défaut (Root Directory vide, Dockerfile Path `./Dockerfile`) fonctionne donc tel quel. Un `render.yaml` ne s'applique PAS à un service déjà créé : il faut soit ce Dockerfile racine, soit modifier les réglages du service (options ci-dessous).

## Option 1 — Blueprint (recommandé)
`render.yaml` (racine du dépôt) crée l'API, PostgreSQL et Key Value (Redis). Dans Render : **New → Blueprint**,
choisir le dépôt. Il utilise `dockerfilePath: ./backend/Dockerfile` et `dockerContext: ./backend`
(chemins relatifs à la racine du dépôt). Renseigner ensuite les variables `sync: false` :
`CORS_ORIGINS`, `FRONTEND_BASE_URL`, `OLLAMA_BASE_URL`.

## Option 2 — service existant (dashboard)
Settings du service Docker, au choix :
- **Dockerfile Path** = `./backend/Dockerfile` et **Docker Build Context Directory** = `./backend` (Root Directory vide), ou
- **Root Directory** = `backend` (Dockerfile Path `./Dockerfile`).

Health Check Path : `/health`.

## Ce que fait le conteneur
`scripts/start.sh` exécute `alembic upgrade head` puis lance uvicorn sur `$PORT` (10000 sur Render, 8000 sinon).
`RUN_MIGRATIONS=false` désactive les migrations (à faire si plusieurs instances démarrent en même temps).
`DATABASE_URL` au format Render (`postgres://…` ou `postgresql://…`) est converti automatiquement pour psycopg 3.

## Points d'attention
- `APP_ENV=production` exige `SECRET_KEY` ≥ 32 caractères (généré par le Blueprint).
- **Cookie de session `SameSite=Lax`** : le frontend et l'API doivent être sur le **même site** (ex. `app.exemple.com`
  et `api.exemple.com`). Deux domaines `*.onrender.com` différents ne partagent pas le cookie : utiliser un domaine
  personnalisé commun. `CORS_ORIGINS` doit contenir l'origine exacte du frontend.
- Le disque de Render est éphémère : `STORAGE_DIR` (poids, résultats image/vidéo) est perdu à chaque déploiement sans
  disque persistant. Ollama/vLLM ne tournent pas sur ce service : `OLLAMA_BASE_URL` doit pointer vers une machine
  privée joignable, jamais exposée au public.
- Créer l'administrateur : shell Render → `python scripts/create_admin.py`.

## Build local
```
docker build -f backend/Dockerfile backend      # depuis la racine du dépôt
# ou : cd backend && docker build .
```

## Erreur « connection to server at 127.0.0.1, port 5432 failed »
`DATABASE_URL` n'est pas défini sur le service (le backend retombe sur localhost). Créer une base PostgreSQL Render
(New → PostgreSQL), puis dans le service web → Environment : `DATABASE_URL` = **Internal Database URL** de cette base.
Variables minimales : `APP_ENV=production`, `SECRET_KEY` (≥ 32 caractères), `DATABASE_URL`, `CORS_ORIGINS`,
`FRONTEND_BASE_URL`. `REDIS_URL` est recommandé (limites de débit) mais l'API démarre sans Redis. En production,
l'API refuse maintenant de démarrer avec un message clair si `DATABASE_URL` pointe sur localhost.
