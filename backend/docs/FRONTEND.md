# Connexion du frontend au backend

## Activer le mode réel

Dans `frontend/.env.local` :

```
NEXT_PUBLIC_USE_MOCKS=false
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

Dans `backend/.env`, `CORS_ORIGINS` doit contenir l'origine du frontend (ex. `http://localhost:3000`) :
la session est un cookie HttpOnly et toute requête modifiante est refusée si l'en-tête `Origin` n'est pas autorisé.

En mode démonstration (`NEXT_PUBLIC_USE_MOCKS` ≠ `false`), aucune requête n'est envoyée et les données sont signalées comme fictives.

## Créer un administrateur

```
cd backend && python scripts/create_admin.py
```

## Routes utilisées

| Écran | Route backend |
|---|---|
| Connexion, inscription, déconnexion, session | `/api/v1/auth/*` |
| Profil, mot de passe, suppression | `/api/v1/account/*` |
| Catalogue + tarifs | `GET /api/v1/models` (champ `pricing`, `null` = « Tarif non configuré ») |
| Clés API | `/api/v1/keys` |
| Portefeuille, transactions, usage | `/api/v1/wallet`, `/transactions`, `/usage`, `/usage/recent` |
| Playground texte/code | `POST /api/v1/playground/chat` (session, même facturation que `/v1`) |
| Playground image/vidéo | `/api/v1/playground/{images,videos}/generations`, `/jobs/{id}`, `/jobs/{id}/files/{n}` (session ; les fichiers sont chargés avec le cookie : même site requis) |
| Admin : modèles, tarifs, utilisateurs, infra, Model Manager | `/api/v1/admin/*` |

L'API publique `/v1/chat/completions` reste réservée aux clés `dak_live_…`.

## Fonctionnalités sans route backend (message explicite, jamais de faux succès)

- Recharge en ligne (aucun fournisseur de paiement) : les crédits sont ajoutés par un administrateur.
- Préférences du compte, formulaire de contact.
- Admin : vue d'ensemble, transactions globales, générations, paramètres de la plateforme.
- Infrastructure : l'état des moteurs et des modèles est réel ; CPU/GPU/mémoire/file d'attente ne sont pas collectés et donc non affichés.
- Tarification admin : seuls les tarifs par modèle sont enregistrés (valeurs par défaut et plafonds ignorés).
- Création de modèle depuis l'admin : licence « inconnue » ; la publication est refusée par le backend tant que la licence commerciale n'est pas « oui ».
- Images/vidéos : tâches asynchrones prêtes (`docs/ASYNC.md`) mais aucun moteur intégré : le playground affiche l'erreur réelle du serveur. L'image de référence vidéo n'est pas prise en charge.

## Validation

Le frontend n'a pas pu être compilé dans l'environnement de développement (pas d'accès réseau) :
exécuter `npm install && npm run typecheck && npm run lint && npm run build` dans `frontend/`.
