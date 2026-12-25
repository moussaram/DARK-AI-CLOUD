# Fournisseurs d'inférence (budget 0 €)

Admin : **Infrastructure → Serveurs d'inférence** (`/admin/infrastructure/providers`).
API : `/api/v1/admin/providers` (admin uniquement).

## Principe
- Un fournisseur est une configuration en base. **Aucun jeton n'y est stocké** : on enregistre le *nom* d'une variable
  d'environnement Render qui doit commencer par `PROVIDER_` (ex. `PROVIDER_PC_RAM`). Les clients et le frontend ne voient jamais sa valeur.
- Un fournisseur est créé **désactivé**. On ne peut l'activer qu'après un test de connexion réussi ; un test qui échoue le désactive.
- **Inference Router** (`services/provider_service.select_provider`, appelé par `model_router.resolve`) :
  - modèle sans fournisseur associé → chemin historique (moteur Ollama de l'environnement) ;
  - modèle associé → premier fournisseur activé, « en ligne », non suspendu, par priorité ;
  - aucun utilisable → erreur `503 no_provider_available`. **Jamais** de repli vers un autre modèle ni vers un service payant.
- Quota épuisé détecté → le fournisseur est suspendu 1 h (aucun appel inutile) et l'erreur est journalisée (20 dernières).

## État réel des connecteurs
| Type | État | Détail |
|---|---|---|
| `ollama` (PC local / serveur distant, https) | **Connecteur réel** | santé, liste, génération, streaming. Testé en unitaire avec faux moteur ; test réel : `scripts/pilot_e2e.py` |
| `zerogpu` (Space Gradio `*.hf.space`) | **Préparé, jamais exécuté contre un vrai Space** | appel HTTP Gradio documenté (`/gradio_api/call/{api_name}`), pas de streaming, pas de décompte de tokens |
| `colab_manual` | **Non connectable (volontairement)** | voir ci-dessous |

## ZeroGPU — ce que dit la documentation (huggingface.co/docs/hub/spaces-zerogpu, vérifiée le 24/12/2026)
- Quota GPU **quotidien par compte** : 2 min non authentifié, 3,5 min compte gratuit, 25 min PRO (valeurs susceptibles de changer).
  Réinitialisation 24 h après la première utilisation GPU. Le solde restant **n'est pas lisible par API** : affiché « Information non documentée ».
- Chaque Space Gradio est appelable par API (`gradio_client` ou HTTP), avec un jeton Hugging Face ; son schéma d'appel est propre au Space,
  d'où la configuration JSON (`api_name`, `inputs`, `output_index`).
- Des utilisateurs signalent que le quota via l'API ne se comporte pas toujours comme en interactif : ne pas en faire une base de production.
- Ne pas contourner les quotas, ne pas créer plusieurs comptes.
- 3,5 min de GPU par jour ne permettent pas de servir des clients payants : usage = expérimentation.

## Google Colab gratuit — pourquoi il n'est pas connecté à la passerelle
Le FAQ officiel (research.google.com/colaboratory/faq.html) interdit notamment « file hosting, media serving, or other web service offerings
not related to interactive compute », « connecting to remote proxies », et prévoit la coupure des runtimes gratuits qui contournent
l'interface notebook. Exposer un modèle de Colab à des clients par un tunnel violerait ces conditions, et les sessions sont de toute façon
temporaires (GPU, durée et inactivité non garanties). Colab ne sert donc qu'à des essais **interactifs lancés à la main**.

## Exemple : PC avec Ollama
1. Lancer `docker-compose.inference.yml` (voir `INFERENCE_SERVER.md`), exposer en https (tunnel ou domaine) avec jeton Bearer.
2. Render → variable `PROVIDER_PC_RAM` = jeton.
3. Admin : ajouter un fournisseur `ollama`, tester, activer, associer le modèle avec son tag Ollama (ex. `qwen2.5-coder:1.5b`).
