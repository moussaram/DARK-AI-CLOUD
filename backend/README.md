# DARK AI CLOUD — Backend

API FastAPI (Python 3.12), PostgreSQL, Redis. **État : Phases 1 (fondations), 2 (authentification, API Keys) 3 (registre des modèles) et 4 (Code AI / Ollama) écrites. Voir « Validation » ci-dessous.**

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

## Phase 3 — registre des modèles
- Tables `engines`, `models`, `model_versions`, `model_files` (migration `0002`).
- Un modèle : identifiant technique (slug), catégorie (`text|code|image|video`), moteur **de la liste blanche** (`ollama`, `vllm`, `comfyui`, `diffusers` — figurer dans la liste ne veut pas dire « installé »), source (`huggingface` / `ollama` / `local`), licence + usage commercial (`yes|no|unknown`), provenance, métadonnées d'affichage, versions (quantification, contexte, RAM/VRAM/disque requis) et fichiers déclarés (chemin relatif sûr, taille, sha256).
- États : `registered → verifying → downloading → installed → deploying → available → stopped`, `failed`. Transitions contrôlées par `services/model_registry.transition`. **Aucune route ne permet de forcer `available`** : ce statut sera posé uniquement par un déploiement vérifié (Phase 6).
- Publication au catalogue public refusée si la licence n'est pas renseignée avec usage commercial `yes`.
- Fichiers pickle (`.pt`, `.pth`, `.bin`, `.ckpt`, `.pkl`) refusés ; chemins avec `..` ou absolus refusés.
- Suppression autorisée uniquement pour `registered` / `failed` (les autres cas passeront par le Model Manager, qui supprimera aussi les fichiers).
- Routes publiques : `GET /api/v1/models`, `GET /api/v1/models/{slug}` (format `AIModel` du frontend ; statut public : `available`, `maintenance` (arrêté), `planned` (enregistré), sinon `not_connected`).
- Routes admin (rôle `admin`, audit) : `GET /api/v1/admin/engines`, `GET|POST /api/v1/admin/models`, `GET|PATCH|DELETE /api/v1/admin/models/{slug}`, `POST …/versions`, `POST …/versions/{version}/files`. Le format admin diffère de l'ancien type `AdminModelRecord` du frontend : adaptation prévue en Phase 7.
- Les tarifs par modèle arrivent en Phase 5 (`pricing_rules`).

## Phase 4 — Code AI
- Interface `InferenceEngine` (`engines/base.py`) ; adaptateur Ollama (`engines/code/ollama.py` : disponibilité, modèles installés, chat, complétion, streaming NDJSON, erreurs normalisées, compteurs de tokens quand fournis). Les routes ne connaissent pas Ollama.
- API publique OpenAI-compatible, authentifiée par clé API (scope `inference`, limite par clé, 60 req/min par défaut) : `POST /v1/chat/completions`, `POST /v1/completions`, avec `stream: true` (SSE). Image/vidéo : routes non exposées (aucune simulation).
- Un modèle n'est servi que s'il est publié **et** `available`. `POST /api/v1/admin/models/{slug}/check-health` teste réellement le modèle (moteur joignable, installé, génération d'un token) avant de le passer `available` ; un modèle disponible qui échoue passe `failed`. `GET /api/v1/admin/infrastructure/engines` et `GET /api/v1/admin/engines/{key}/installed` donnent l'état réel.
- Choix des modèles, installation d'Ollama, exemples : voir [docs/CODE_AI.md](docs/CODE_AI.md). **Aucun modèle n'est téléchargé automatiquement ; je n'ai pas pu tester avec un vrai Ollama** (tests via faux moteur et transport HTTP simulé).
- Pas encore : facturation/usage (Phase 5), téléchargement/déploiement par le Model Manager (Phase 6).

## Validation
Les tests Pytest (`pytest`) couvrent auth, CSRF, registre des modèles, limitation de débit, réinitialisation, clés API, rôles, et la cohérence migration/modèles. **Ils ont été écrits dans un environnement sans FastAPI/SQLAlchemy installés : ils n'ont pas encore été exécutés.** Seules la compilation et les primitives de sécurité (scrypt, jetons, clés) ont été exécutées. Lancez `pytest` avant de considérer la phase validée.

## Pas encore fait
portefeuille, Model Manager, connexion au frontend. Aucune route `/v1/*`.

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
