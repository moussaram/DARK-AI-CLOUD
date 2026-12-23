# Catalogue de fiches techniques (une fiche par version)

Chaque version précise d'un modèle (ex. Qwen2.5-Coder 7B Instruct, Llama 3.1 70B Instruct, FLUX.1 [dev], Wan2.2 T2V A14B)
a **sa propre fiche** : `GET /api/v1/catalog` (liste) et `GET /api/v1/catalog/{slug}` (détail), publics.

## D'où viennent les données
- `app/data/catalog_seed.py` ne contient que des **identifiants de dépôts Hugging Face** à interroger, aucune caractéristique.
- La synchronisation (`catalog_service.sync_all`) lit l'API officielle `huggingface.co/api/models/<repo>?blobs=true` et la
  model card : date de création du dépôt, auteur, paramètres (`safetensors.total`), précisions, taille des fichiers de poids
  (somme des tailles listées), licence (identifiant SPDX / nom / lien), contexte et architecture (`config.json`), accès restreint (gated).
- Champ absent à la source = `null` = **« Information non documentée »** dans l'interface. Rien n'est estimé.
- **Exigences matérielles (RAM, CPU, GPU, VRAM)** : Hugging Face ne les publie pas, elles restent non documentées ; seule la
  taille des poids est affichée, comme borne inférieure de mémoire (calcul de somme, non officiel).
- **Usage commercial** : « oui » seulement pour apache-2.0, mit, bsd-2/3 ; « non » pour cc-by-nc-* ; tout le reste
  (licences « other », OpenRAIL, licences communautaires) = **non déterminé** : lire le texte de la licence (lien affiché).
- Seules les fiches **synchronisées avec succès** sont publiques. Un dépôt introuvable (`not_found`) ou en erreur reste visible
  seulement de l'administrateur.

## Mise à jour
- Au démarrage (hors tests), un thread synchronise en arrière-plan les fiches jamais synchronisées ou vieilles de plus de 7 jours
  (`CATALOG_AUTO_SYNC=false` pour désactiver). Le serveur doit pouvoir joindre `huggingface.co` (Render : oui).
- Admin : `POST /api/v1/admin/catalog/sync` (relance), `GET /api/v1/admin/catalog/sync/status` (progression).
- Nouvelle version publiée après la liste initiale : `POST /api/v1/admin/catalog/entries {repo, category, family}`, puis synchroniser.
- `HF_TOKEN` (optionnel) augmente les quotas de l'API Hugging Face.

## Installation, déploiement, prix
- « Statut d'installation » et « statut de déploiement » reflètent le registre réel (`Non installé` tant que la version n'est pas enregistrée).
- `POST /api/v1/admin/catalog/{slug}/register {engine}` crée la version dans le registre (statut `registered`, non publique, aucun
  téléchargement). Le **prix** se règle ensuite dans Tarifs ; l'installation passe par le Model Manager.
- Tant qu'aucun tarif n'est configuré : « Tarif non configuré ».
