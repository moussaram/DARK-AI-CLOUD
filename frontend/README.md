# DARK AI CLOUD — Frontend

Frontend complet d'une plateforme SaaS de vente de modèles d'IA (Text AI, Code AI, Image AI, Video AI), à connecter plus tard à un backend FastAPI / PostgreSQL séparé.

**Ce dépôt ne contient aucun backend.** Rien n'est simulé comme « réel » : tant que le backend n'est pas branché, les données affichées sont des données de démonstration signalées comme telles, et toute action sensible (paiement, génération, déploiement, création de compte…) est refusée avec un message explicite.

## Stack

Next.js 15 (App Router) · React 19 · TypeScript strict · Tailwind CSS 3 · Lucide React · Recharts.

## Installation

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev          # http://localhost:3000
```

Vérifications avant livraison :

```bash
npm run typecheck
npm run lint
npm run build
```

> Ces commandes n'ont pas pu être exécutées lors de la création du projet (pas d'accès réseau pour installer les dépendances). Seule une vérification de syntaxe de tous les fichiers TS/TSX a été faite. Lancez-les et corrigez les éventuelles erreurs de types ou de lint.

## Variables d'environnement

| Variable | Défaut | Rôle |
|---|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000` | URL du backend FastAPI |
| `NEXT_PUBLIC_USE_MOCKS` | `true` | `true` : données de démo (dossier `mocks/`), aucune requête réseau. `false` : appels réels au backend |

Toute variable `NEXT_PUBLIC_*` est publique : n'y placez jamais de secret, clé API privée, identifiant de paiement ou secret admin.

## Architecture

```
app/            Routes (public, auth, dashboard, admin, docs)
components/     ui/ layout/ charts/ marketing/ models/ docs/ forms/ playground/ dashboard/ admin/
config/         site, navigation, api (endpoints), pricing (config temporaire, vide)
content/        Contenu de la documentation développeur (12 sections)
hooks/          useService, useCopy
lib/            utils, validation, exemples de code, notifications
mocks/          Données de démonstration (déterministes) — seul endroit où elles vivent
services/       Couche d'accès API centralisée
types/          Types partagés
```

### Couche de services

Tous les appels passent par `services/` :

- `read(live, demo)` : en mode démo renvoie les données de `mocks/` avec `source: 'demo'` ; sinon appelle le backend (`source: 'backend'`). Les pages affichent un badge « Démo » selon la source.
- `act(live)` : pour toute action (écriture, paiement, génération…). En mode démo elle lève `BackendNotConnectedError` ; l'interface affiche un avertissement, jamais un faux succès.
- Exceptions locales en démo : création/révocation de clés `dak_demo_*`, marquées comme non valides.

### Tarification

`config/pricing.ts` → `modelPricing = {}`. Aucun prix n'est présenté comme officiel : un modèle sans tarif affiche « Tarif non configuré ». Remplacez par les données du backend.

## Pages

- **Public** : `/`, `/models`, `/models/[id]`, `/pricing`, `/about`, `/contact`, `/privacy`, `/terms`
- **Auth** : `/login`, `/register`, `/forgot-password`, `/reset-password` (validation côté client uniquement ; aucune session factice)
- **Docs** : `/docs/[slug]` (introduction, authentification, clés API, endpoints texte/code/image/vidéo, erreurs, limites, etc.)
- **Dashboard** : `/dashboard` (vue d'ensemble), `models`, `models/[id]`, `playground`, `api-keys`, `usage`, `wallet`, `billing`, `settings`
- **Admin** : `/admin`, `users`, `models`, `model-manager`, `usage`, `transactions`, `pricing`, `infrastructure`, `generations`, `settings`

## Contrats d'API attendus (provisoires)

Définis dans `config/api.ts` ; ceux marqués « proposé » ne figurent pas dans le cahier des charges initial.

- Auth : `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `GET /api/v1/auth/me`
- Modèles : `GET /api/v1/models`, `GET /api/v1/models/{id}`
- Clés : `GET|POST /api/v1/keys`, `DELETE /api/v1/keys/{id}`
- Portefeuille / usage : `GET /api/v1/wallet`, `GET /api/v1/transactions`, `GET /api/v1/usage`
- Inférence : `POST /v1/chat/completions`, `POST /v1/images/generations`, `POST /v1/videos/generations`, `GET /v1/videos/{job_id}`
- Admin : `/api/v1/admin/users|models|infrastructure|overview|usage|transactions|pricing|generations|settings|model-manager`

## Ce qui fonctionne côté frontend

Navigation, responsive, formulaires et validations, tableaux (recherche, filtres, tri, pagination), graphiques, copie de code, sidebars repliables/mobiles, états de chargement/erreur/vide, notifications.

## Ce qui reste simulé (démo)

Catalogue de modèles, solde, transactions, usage, utilisateurs, infrastructure, générations, statistiques admin.

## Ce qui nécessite le backend

Authentification et sessions, contrôle d'accès admin (le frontend ne protège rien : l'interface admin le rappelle), clés API réelles, paiements/recharges, inférence réelle (texte, code, image, vidéo), gestion et déploiement de modèles (le navigateur ne télécharge rien : il ne fait que demander au backend), tarification, métriques d'infrastructure.
