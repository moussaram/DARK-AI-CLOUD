# Architecture asynchrone (préparation Texte / Image / Vidéo)

État actuel : **seul Ollama (Code AI) est intégré**. Aucune génération d'image ou de vidéo n'est simulée.

- `POST /v1/images/generations`, `POST /v1/videos/generations`, `GET /v1/videos/{job_id}` existent et sont
  authentifiées par clé API, mais un modèle image/vidéo ne peut pas être `available` sans adaptateur
  de moteur : réponse 404 (inconnu), 503 (indisponible) ou 501 (moteur non intégré). Rien n'est facturé.
- Les moteurs `vllm` (texte), `comfyui` et `diffusers` sont dans la liste blanche mais sans adaptateur.

## Pour intégrer un moteur

1. Écrire l'adaptateur dans `app/engines/<catégorie>/` et l'enregistrer dans `engines/factory.py`.
2. Image/vidéo (longues) : créer la tâche (`generations`, statut `queued`), réserver le coût, l'exécuter hors
   requête via `workers/runner.py` (ou une file Redis/worker dédié), puis régler (succès) ou libérer (échec)
   avec `billing_service`, comme pour le texte. `GET /v1/videos/{job_id}` lit l'état en base.
3. Stocker les fichiers générés sous `STORAGE_DIR` (jamais dans git), avec URL signée à durée limitée.
4. Un modèle ne passe `available` qu'après `check-health` réel.
