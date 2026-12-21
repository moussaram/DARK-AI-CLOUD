# DARK AI CLOUD — Backend

API FastAPI (Python 3.12), PostgreSQL, Redis. **État : Phase 1 (fondations) uniquement.**

## Déjà présent
- `GET /health` (liveness) et `GET /health/ready` (PostgreSQL + Redis, 503 si indisponible)
- Configuration par variables d'environnement (`app/core/config.py`), secret obligatoire en production
- Erreurs normalisées au format OpenAI, `X-Request-ID` sur chaque réponse, CORS configurable
- Journaux avec masquage des clés `dak_*`, jetons Bearer et mots de passe
- SQLAlchemy 2 + Alembic (aucun modèle ni migration pour l'instant)
- Dockerfile, `docker-compose.yml` (PostgreSQL, Redis, backend), `scripts/check_env.py`

## Pas encore fait
Authentification, API Keys, registre de modèles, Ollama/Code AI, portefeuille, Model Manager, connexion au frontend. Aucune route `/v1/*`.

## Démarrage local
```bash
cd backend
cp .env.example .env            # puis adapter SECRET_KEY
docker compose up -d postgres redis
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python scripts/check_env.py
uvicorn app.main:app --reload   # http://localhost:8000/docs
pytest
```
Tout dans Docker : `docker compose up --build`.

Migrations (quand des modèles existeront) : `alembic revision --autogenerate -m "msg"` puis `alembic upgrade head`.

Ollama (Phase 4) : installé séparément sur la machine ; jamais exposé aux clients.
