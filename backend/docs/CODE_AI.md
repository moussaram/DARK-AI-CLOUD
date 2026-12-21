# Code AI — Ollama, choix des modèles, utilisation

## 1. Installer Ollama (hors Docker, recommandé)
Linux : `curl -fsSL https://ollama.com/install.sh | sh` — macOS/Windows : installeur sur https://ollama.com.
Vérifier : `curl http://localhost:11434/api/tags`. Ollama écoute en local ; **ne l'exposez jamais publiquement** : seul le backend l'appelle (`OLLAMA_BASE_URL`).
Avec `docker compose`, le backend joint Ollama de la machine hôte via `http://host.docker.internal:11434`.

## 2. Choisir un modèle (aucun téléchargement automatique)
Tailles de téléchargement de `qwen2.5-coder` relevées sur la page Ollama (quantification par défaut) :

| Tag | Téléchargement | Ordre de grandeur de RAM libre conseillée* |
|---|---|---|
| `qwen2.5-coder:0.5b` | 398 Mo | 2 Go |
| `qwen2.5-coder:1.5b` | 986 Mo | 4 Go |
| `qwen2.5-coder:3b` | 1,9 Go | 6 Go |
| `qwen2.5-coder:7b` | 4,7 Go | 8–12 Go |
| `qwen2.5-coder:14b` | 9,0 Go | 16–24 Go |
| `qwen2.5-coder:32b` | 20 Go | 32 Go+ (GPU conseillé) |

\* Estimation de ma part (poids + contexte), **pas une mesure** ; sur CPU seul, la génération est lente (surtout ≥ 7b).

Familles à comparer (licences à **relire sur la fiche officielle de chaque modèle avant de vendre** ; ce tableau est indicatif) :

| Famille | Licence (d'après mes connaissances, à vérifier) | Remarque |
|---|---|---|
| Qwen2.5-Coder | Apache-2.0 pour la plupart des tailles ; la taille 3b est sous une licence de recherche Qwen (usage commercial non garanti) | Bon rapport qualité/taille, plusieurs tailles |
| DeepSeek-Coder | Licence « DeepSeek » (usage commercial permis avec restrictions d'usage) | Lire les restrictions |
| StarCoder2 | BigCode OpenRAIL-M (usage commercial permis avec restrictions d'usage) | Orienté complétion de code |

Le registre refuse de publier un modèle dont la licence n'est pas renseignée avec « usage commercial : oui ».
Recommandation de départ pour une machine modeste : **`qwen2.5-coder:1.5b`** (test) puis `7b` si ≥ 16 Go de RAM. Donnez-moi la RAM, le CPU, le GPU/VRAM et l'espace disque de votre machine pour un choix précis.

## 3. Installer et enregistrer un modèle
```bash
ollama pull qwen2.5-coder:1.5b          # téléchargement par vous, explicite
```
Enregistrer dans DARK AI CLOUD (connecté en admin ; remplacez `$COOKIE`/Origin selon votre client) :
```bash
curl -X POST http://localhost:8000/api/v1/admin/models -H 'Content-Type: application/json' \
  -H 'Origin: http://localhost:3000' -b cookies.txt -d '{
  "slug":"dark-code-01","name":"Dark Code 01","category":"code","engine":"ollama",
  "sourceProvider":"ollama","sourceRepo":"qwen2.5-coder:1.5b",
  "licenseName":"Apache-2.0","licenseCommercialUse":"yes",
  "version":{"version":"1.0","quantization":"Q4_K_M","parametersBillion":1.5}}'
curl -X POST http://localhost:8000/api/v1/admin/models/dark-code-01/check-health -H 'Origin: http://localhost:3000' -b cookies.txt
curl -X PATCH http://localhost:8000/api/v1/admin/models/dark-code-01 -H 'Content-Type: application/json' \
  -H 'Origin: http://localhost:3000' -b cookies.txt -d '{"isPublic":true}'
```
`check-health` vérifie réellement : Ollama joignable, tag installé, une génération d'un token réussie. Ce n'est qu'alors que le statut devient `available`.

### Avec le Model Manager (téléchargement depuis l'API)
Au lieu de `ollama pull` à la main : `POST /api/v1/admin/model-manager/dark-code-01/verify` (contrôles), puis `/download` (Ollama télécharge le tag source), puis `/deploy` (test réel → `available`). `/stop` et `/delete` pour arrêter ou retirer. Rien n'est téléchargé sans cette demande explicite.

## 3 bis. Tarifs et crédits (obligatoires)
Un modèle sans tarif actif répond `503 pricing_not_configured`, et un compte sans crédits `402 insufficient_credits`.
```bash
# tarif en crédits (valeurs à décider par vous)
curl -X PUT http://localhost:8000/api/v1/admin/pricing/models/dark-code-01 -H 'Content-Type: application/json' \
  -H 'Origin: http://localhost:3000' -b cookies.txt -d '{"inputPer1kTokens": 0.1, "outputPer1kTokens": 0.3}'
# créditer un utilisateur (en-tête Idempotency-Key obligatoire)
curl -X POST http://localhost:8000/api/v1/admin/users/<USER_ID>/credit -H 'Content-Type: application/json' \
  -H 'Origin: http://localhost:3000' -H 'Idempotency-Key: credit-0001' -b cookies.txt -d '{"amount": 10, "reason": "Test"}'
```

## 4. Utiliser l'API (clé `dak_live_…` créée depuis le tableau de bord)
```bash
curl http://localhost:8000/v1/chat/completions -H "Authorization: Bearer $DARK_AI_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"dark-code-01","messages":[{"role":"user","content":"Écris une fonction Python qui inverse une chaîne"}]}'
```
Ajoutez `"stream": true` pour le flux SSE (`data: {...}` puis `data: [DONE]`). `/v1/completions` accepte `{"model","prompt"}`.
Depuis une application : le SDK OpenAI fonctionne avec `base_url="http://localhost:8000/v1"` et votre clé.

Erreurs normalisées : `{"error":{"message","type","code","request_id"}}` — `model_not_found` (404), `model_unavailable` (503), `engine_unavailable` (503), `invalid_api_key` (401), `rate_limit_exceeded` (429).

## 5. Limites actuelles
- `usage` est renvoyé tel que fourni par Ollama (`null` s'il ne l'indique pas) ; la facturation estime alors les tokens (voir README).
- Les appels DB sont synchrones dans des routes asynchrones (courts) ; à surveiller sous forte charge.
- vLLM, ComfyUI et Diffusers ne sont pas intégrés : leurs modèles répondent `501 engine_not_integrated`.
