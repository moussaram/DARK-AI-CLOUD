# Gestion des ressources matérielles

Objectif : tirer le meilleur parti de la machine **sans la saturer**. Rien n'est installé automatiquement.

## Détection
`services/hardware.py` : RAM totale et **disponible**, cœurs CPU, GPU NVIDIA (nom, VRAM totale/libre via une commande
`nvidia-smi` fixe), espace disque libre. Ce sont les ressources de la machine du **backend**. Si Ollama/vLLM tourne
ailleurs (ou dans un conteneur limité), déclarer `ENGINE_HOST_RAM_GB`, `ENGINE_HOST_VRAM_GB`,
`ENGINE_HOST_CPU_CORES` : ces valeurs priment (jamais devinées à distance).

## Règles (`services/resource_planner.py`)
- RAM requise = `minRamGb` de la version, sinon estimation `taille × 1,25 + 1 Go` ; VRAM ≈ `taille × 1,2`.
- **GPU** utilisé seulement si la VRAM libre couvre le modèle ; sinon **CPU** si la RAM le permet ; sinon « trop lourd ».
- RAM installée insuffisante → bloquant ; RAM *disponible* insuffisante ou CPU < 4 cœurs sur un gros modèle → avertissement.
- Disque : `taille × 1,1 + DISK_MARGIN_GB` doit être libre, vérifié avant le téléchargement **et** avant chaque fichier
  Hugging Face (arrêt propre avec message si l'espace manque).
- Le déploiement est refusé (`insufficient_resources`) si le modèle est « trop lourd ».
- « Trop lourd » propose toujours : modèle plus léger/quantifié, GPU externe à la demande (non configuré : à brancher
  via un moteur distant), ou report de l'installation.

## Routes admin
- `GET /api/v1/admin/hardware` — ressources détectées/déclarées.
- `GET /api/v1/admin/model-recommendations` — modèles de code (catalogue Qwen2.5-Coder, tailles Ollama vérifiées) avec
  verdict `ok | tight | too_heavy`, mode GPU/CPU, raisons ; recommande le plus capable qui tient, usage commercial
  confirmé. **Licences à re-vérifier à la source** avant production. Le 3B est exclu (licence de recherche).
- `GET /api/v1/admin/storage` — usage disque, dossiers de modèles (dont orphelins), fichiers temporaires, médias expirés.
- `POST /api/v1/admin/storage/cleanup` — supprime les `.part` orphelins (> `TEMP_FILE_MAX_AGE_MINUTES`, hors
  téléchargement actif), les résultats image/vidéo plus vieux que `MEDIA_RETENTION_DAYS`, et, sur demande
  (`{"removeOrphans": true}`), les dossiers sans modèle enregistré. Un modèle enregistré se supprime avec l'action
  « delete » du Model Manager. Chaque nettoyage est audité.

## Limites
Les estimations de RAM/VRAM sont indicatives (le contexte long consomme plus). Seul NVIDIA est détecté (pas AMD/Apple).
Les tailles des modèles Ollama sont gérées côté moteur : l'espace n'est vérifié que si `OLLAMA_MODELS_DIR` est configuré.
