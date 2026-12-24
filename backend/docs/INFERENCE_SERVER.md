# Serveur d'inférence séparé

| Composant | Rôle | Où |
|---|---|---|
| **Backend DARK AI CLOUD** | authentification, catalogue, API Gateway, facturation, administration | Render (offre gratuite OK) |
| **Serveur d'inférence** (Ollama) | téléchargement, stockage persistant et exécution des modèles | PC local, serveur distant ou GPU loué |

Le backend ne télécharge **jamais** de poids sur Render (disque éphémère, pas de GPU) : sur Render, une installation de poids
Hugging Face est refusée (« Hébergement »), et un modèle Ollama exige un `OLLAMA_BASE_URL` distant.

## Mise en route
1. Sur la machine d'inférence : `docker compose -f docker-compose.inference.yml up -d` (voir l'en-tête du fichier : `INFERENCE_DOMAIN`, `ENGINE_TOKEN`).
   Ollama n'est pas publié ; seule la passerelle Caddy écoute et exige `Authorization: Bearer <jeton>`. Les modèles vivent dans le volume `ollama-models` (persistant).
2. Sur Render (service backend → Environment) :
   - `OLLAMA_BASE_URL=https://gpu.exemple.com`
   - `ENGINE_AUTH_TOKEN=<même jeton>`
   - `ENGINE_HOST_RAM_GB`, `ENGINE_HOST_VRAM_GB`, `ENGINE_HOST_CPU_CORES` : ressources **de la machine d'inférence** (Ollama ne les expose pas) pour que les contrôles d'installation soient justes.
3. En production, `http://` vers un hôte distant est refusé au démarrage (le jeton ne doit pas circuler en clair).
4. Test local gratuit : `docker compose up` du projet (Ollama sur la même machine, `OLLAMA_BASE_URL=http://localhost:11434`).

## Sécurité
- Le jeton n'est jamais journalisé ni renvoyé ; les clients n'ont accès qu'à `/v1/*` avec leur clé `dak_live_…`.
- Le serveur d'inférence peut aussi n'être joignable que par VPN/tunnel (Tailscale, Cloudflare Tunnel) : mettez alors l'URL privée dans `OLLAMA_BASE_URL`.

## Test réel de bout en bout
`scripts/pilot_e2e.py` exécute contre une vraie instance : vérifications, téléchargement, déploiement, inférence, publication,
tarif, clé API, appel `/v1/chat/completions` (normal + streaming), facturation, erreurs, puis `--persistence` après redémarrage.
