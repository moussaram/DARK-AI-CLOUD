# DARK AI CLOUD — Backend

API FastAPI (Python 3.12), PostgreSQL, Redis. **État : Phases 1 à 8 écrites (fondations, authentification/API Keys, registre des modèles, Code AI/Ollama, facturation, Model Manager, connexion frontend, préparation image/vidéo). Voir « Validation » ci-dessous.**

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

## Phase 5 — portefeuille et facturation
- Montants en **micro-crédits entiers** (1 crédit = 1 000 000), jamais de flottants en base. Tables : `wallets` (CHECK : solde ≥ 0, réservé ≥ 0, réservé ≤ solde), `wallet_ledger` (journal immuable, clé d'idempotence unique), `pricing_rules`, `generations`, `usage_records` (tarif figé au moment de l'appel), `payments` (réservé aux futurs webhooks ; **aucun prestataire de paiement n'est choisi ni branché**). Migration `0003`.
- Cycle d'un appel `/v1/*` : **réservation** (coût max = tokens d'entrée estimés + `max_tokens` borné, par défaut `DEFAULT_MAX_TOKENS`) validée en base **avant** l'appel moteur → appel → **règlement** (libération de la réservation puis débit du coût réel selon les compteurs du moteur ; à défaut estimation, marquée `usage_estimated`) ; en cas d'échec ou d'annulation, **libération totale**, rien n'est débité. Si le coût réel dépasse le solde disponible, le débit est plafonné et l'écart tracé (`uncollected_micro`). Coût = tokens_entrée/1000 × prix_entrée + tokens_sortie/1000 × prix_sortie, arrondi au micro-crédit supérieur.
- Streaming : règlement à la fin du flux, y compris si le client coupe (partiel estimé). Filet de sécurité pour les réservations orphelines : `POST /api/v1/admin/billing/release-stale` (à brancher sur un cron).
- Idempotence : en-tête `Idempotency-Key` sur `/v1/*` (rejouer = 409, aucun second débit) et sur le crédit admin (rejouer = 200, aucun second crédit).
- **Aucun modèle n'est utilisable sans tarif actif** (`pricing_not_configured`) ; aucun prix par défaut n'est inventé. Les crédits ne sont jamais ajoutés sur déclaration du frontend : uniquement par un admin (`POST /api/v1/admin/users/{id}/credit`, audité) en attendant les paiements validés par webhook authentifié.
- Routes : `GET /api/v1/wallet` (`balance` = disponible, `pending` = réservé), `/transactions`, `/usage`, `/usage/recent`, admin : `GET /api/v1/admin/pricing`, `PUT /api/v1/admin/pricing/models/{slug}`, `GET /api/v1/admin/users`, `PATCH …/users/{id}/status`, `POST …/users/{id}/credit`. Le catalogue public expose `pricing` (ou `null`).
- Limites connues : remboursement d'une génération disponible dans le service (`refund_generation`) mais sans route ; images/vidéos non facturées (non exposées) ; les totaux d'usage ne déduisent pas les remboursements.

## Phase 6 — Model Manager
Routes admin : `GET /api/v1/admin/model-manager` (format `ManagedModel` du frontend) et `POST /api/v1/admin/model-manager/{slug}/{action}` avec `action ∈ verify | download | cancel | deploy | stop | delete` (liste blanche ; tout autre mot → 422). Aucune commande shell n'est exécutable (le module n'utilise ni `subprocess` ni `os.system`, un test le vérifie). Chaque action est auditée.
- **verify** : contrôles bloquants/avertissements — licence (usage commercial `yes` obligatoire), provenance, moteur intégré, espace disque (×1,1 + marge `DISK_MARGIN_GB`), RAM de la machine du backend, GPU (avertissement seulement : le moteur peut tourner ailleurs), révision Hugging Face épinglée. Pour Hugging Face, découvre les fichiers distants : **privilégie safetensors** (GGUF unique pour Ollama, quantification à préciser si plusieurs), **jamais de pickle**. Rend aussi la vérification d'intégrité locale (présence/taille) d'un modèle installé.
- **download** : Ollama → `pull` via l'API d'Ollama (empreintes vérifiées par Ollama) ; Hugging Face → fichiers sélectionnés téléchargés depuis l'hôte fixe huggingface.co à une **révision épinglée**, avec contrôle **taille + sha256** (fichier supprimé si invalide), écriture dans `storage/models/<slug>/<version>/`. Progression et erreurs dans `download_jobs`. Tâches exécutées en processus (`workers/runner.py`) ; l'état étant en base, un redémarrage marque les tâches interrompues `failed`. Pour passer à RQ/Celery, réimplémenter l'interface `Runner`.
- **cancel** : annule la tâche (si elle tourne dans ce processus, sinon nettoie l'état).
- **deploy** : teste réellement le modèle (même sonde que `check-health`) avant de passer `available` ; échec → `failed` avec détail. **Limite : seul le déploiement de modèles Ollama est intégré** ; l'import de poids Hugging Face (GGUF) dans Ollama n'est pas développé (réponse `501 deploy_not_supported`).
- **stop** : `stopped` + déchargement mémoire côté Ollama (best effort). **delete** : retire le modèle du moteur (sauf si un autre enregistrement utilise le même tag ; si le moteur est injoignable, rien n'est supprimé), efface le dossier de stockage (chemin validé), supprime l'enregistrement ; refusé si `available`/`deploying`/téléchargement actif.
- `HF_TOKEN` (optionnel) reste côté serveur, n'est jamais journalisé ni renvoyé. Migration `0004`.
- Pas de création de modèle via `POST /model-manager` : utiliser `POST /api/v1/admin/models`. Aucun téléchargement n'est jamais lancé automatiquement.

## Phase 7 — connexion du frontend
Voir `docs/FRONTEND.md` (mode réel, routes utilisées, fonctionnalités sans route). Route `POST /api/v1/playground/chat` : playground par session.

## Phase 8 — image / vidéo (architecture)
Voir `docs/ASYNC.md`. Tâches asynchrones image/vidéo complètes (table `media_jobs`, réservation forfaitaire, worker, annulation, téléchargement, récupération au démarrage), testées avec un faux moteur de test ; **aucun moteur réel intégré**, donc aucune génération en production.

## Ressources matérielles
Voir `docs/RESSOURCES.md` : détection RAM/CPU/GPU/disque, choix GPU/CPU, recommandations de modèles légers, garde-fous disque, nettoyage.

## Déploiement
Voir `docs/RENDER.md` (Blueprint `render.yaml`, chemins Dockerfile, variables).

## Validation
Les tests Pytest (`pytest`) couvrent auth, CSRF, registre des modèles, facturation, Model Manager (faux moteur et faux Hugging Face, jamais le vrai réseau), limitation de débit, réinitialisation, clés API, rôles, et la cohérence migration/modèles. **Ils ont été écrits dans un environnement sans FastAPI/SQLAlchemy installés : ils n'ont pas encore été exécutés.** Seules la compilation et les primitives de sécurité (scrypt, jetons, clés) ont été exécutées. Lancez `pytest` avant de considérer la phase validée.

## Pas encore fait
Moteurs image/vidéo/texte vLLM, paiements réels, import de poids Hugging Face dans un moteur.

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
