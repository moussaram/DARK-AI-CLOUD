# DARK AI CLOUD — Backend

API FastAPI (Python 3.12), PostgreSQL, Redis. **État : Phases 1 (fondations) et 2 (authentification, API Keys) écrites. Voir « Validation » ci-dessous.**

## Déjà présent
- `GET /health` (liveness) et `GET /health/ready` (PostgreSQL + Redis, 503 si indisponible)
- Configuration par variables d'environnement (`app/core/config.py`), secret obligatoire en production
- Erreurs normalisées au format OpenAI, `X-Request-ID` sur chaque réponse, CORS configurable
- Journaux avec masquage des clés `dak_*`, jetons Bearer et mots de passe
- SQLAlchemy 2 + Alembic (aucun modèle ni migration pour l'instant)
- Dockerfile, `docker-compose.yml` (PostgreSQL, Redis, backend), `scripts/check_env.py`

## Phase 2 — authentification et clés API
- Inscription, connexion, déconnexion, profil, changement de mot de passe, suppression (désactivation) du compte, récupération de mot de passe.
- Mots de passe : scrypt (N=2^17, salé). Sessions **côté serveur** : cookie `dak_session` HttpOnly, SameSite=Lax (Secure en production), seul le HMAC du jeton est stocké. Protection CSRF : l'en-tête `Origin` doit appartenir à `CORS_ORIGINS` sur toute requête modifiante.
- Rôles `user` / `admin` (jamais choisis à l'inscription). Premier admin : `python scripts/create_admin.py email@exemple.com "Nom"`.
- Limitation de débit (Redis) sur les routes d'authentification ; échec de Redis = requête autorisée + alerte dans les journaux.
- Clés API : `dak_live_` + 256 bits aléatoires, stockées en HMAC-SHA256, affichées une seule fois, révocables, 20 clés actives max par compte. Dépendance `get_api_key_principal` prête pour les routes `/v1/*` (Phase 4).
- Journal d'audit (`audit_logs`) sans secret. Migration `0001`.
- Récupération de mot de passe : **aucun service e-mail n'est configuré**. En `APP_ENV=development` le lien s'affiche sur la sortie d'erreur du serveur ; ailleurs rien n'est envoyé (un avertissement est journalisé). À brancher sur un fournisseur e-mail réel (`app/core/email.py`).
- Routes : `/api/v1/auth/{register,login,logout,me,forgot-password,reset-password}`, `/api/v1/account/{profile,password}` (PUT), `DELETE /api/v1/account`, `/api/v1/keys` (GET, POST, DELETE `/{id}`). Réponses en camelCase comme attendu par le frontend. Erreurs : `{"error": {message, type, code, request_id}}`.
- Pas encore : préférences utilisateur (`/account/preferences`), contact (`/contact`).

## Validation
Les tests Pytest (`pytest`) couvrent auth, CSRF, limitation de débit, réinitialisation, clés API, rôles, et la cohérence migration/modèles. **Ils ont été écrits dans un environnement sans FastAPI/SQLAlchemy installés : ils n'ont pas encore été exécutés.** Seules la compilation et les primitives de sécurité (scrypt, jetons, clés) ont été exécutées. Lancez `pytest` avant de considérer la phase validée.

## Pas encore fait
Registre de modèles, Ollama/Code AI, portefeuille, Model Manager, connexion au frontend. Aucune route `/v1/*`.

## Démarrage local
```bash
cd backend
cp .env.example .env            # puis adapter SECRET_KEY
docker compose up -d postgres redis
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python scripts/check_env.py
uvicorn app.main:app --reload   # http://localhost:8000/docs
alembic upgrade head
python scripts/create_admin.py vous@exemple.com "Votre nom"
pytest
```
Tout dans Docker : `docker compose up --build`.

Nouvelle migration : `alembic revision --autogenerate -m "msg"` (relire le fichier généré) puis `alembic upgrade head`.

Ollama (Phase 4) : installé séparément sur la machine ; jamais exposé aux clients.
