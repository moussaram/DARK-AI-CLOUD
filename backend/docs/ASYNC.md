# Image / vidéo : architecture asynchrone (Phase 8)

**État honnête : aucun moteur image/vidéo n'est intégré** (ComfyUI, Diffusers, vLLM restent dans la liste blanche
sans adaptateur). Toute l'architecture ci-dessous est en place et testée avec un faux moteur de test, mais en
production un modèle image/vidéo ne peut pas être `available` : les routes répondent 404 (modèle inconnu),
503 (indisponible / tarif absent) ou 501 (moteur non intégré), sans rien réserver ni facturer.

## Flux

1. `POST /v1/images/generations` ou `/v1/videos/generations` (clé `dak_live_…`) — ou la même route sous
   `/api/v1/playground/…` (session du dashboard). Réponse **202** avec `job_id`.
2. Le modèle doit être public, de la bonne catégorie, `available`, avec un tarif forfaitaire
   (`perImage` / `perVideo`). Le forfait (n images × prix, ou 1 vidéo) est **réservé** avant toute soumission.
3. `workers/runner.py` exécute `media_service.run_job` hors requête : `MediaEngine.submit` → `poll` (toutes les 2 s,
   timeout 1 h) → écriture des fichiers sous `STORAGE_DIR/media/<job_id>/` (noms générés par le serveur).
4. Succès : forfait débité (plafonné au solde), jamais plus de fichiers que demandé. Échec, timeout,
   annulation ou redémarrage : réservation intégralement libérée, rien n'est débité.
5. Suivi : `GET /v1/jobs/{id}` (ou `/v1/videos/{id}`), résultat : `GET /v1/jobs/{id}/files/{n}`,
   annulation : `DELETE /v1/jobs/{id}`. Une tâche n'est visible que par son propriétaire.

États : `queued → running → completed | failed | cancelled`. Le prompt n'est pas conservé.
Au démarrage, les tâches actives sont marquées `failed` (`interrupted`) et leur réservation libérée.

## Intégrer un vrai moteur

1. Implémenter `MediaEngine` (`engines/base.py`) dans `app/engines/image/` ou `video/`.
2. Le renvoyer depuis `engines/factory.get_media_engine`.
3. Rendre le modèle `available` uniquement après un vrai `check-health` (jamais forcé).
4. Pour de gros volumes, remplacer `InProcessRunner` par une file (RQ/Celery) en gardant l'interface `Runner`.

Limites connues : l'image de référence pour la vidéo n'est pas prise en charge ; les fichiers sont servis par
l'API (pas d'URL signée / stockage objet).
