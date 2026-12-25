# DARK AI CLOUD LAB

Pages : `/dashboard/lab` (utilisateur), `/admin/diagnostics` (admin). API : `/api/v1/lab/*`, `/api/v1/admin/lab/*`.

## Chemin d'une requête
Navigateur → session (cookie) → limite de débit par utilisateur → conversation du propriétaire uniquement →
`lab_service.preflight` (modèle publié, disponible, tâche compatible, fournisseur utilisable ET joignable) →
`model_router.resolve` (Inference Router existant) → `chat._handle` (réservation, appel du moteur, règlement du solde) → message enregistré.
Aucun second routeur. Aucun repli vers un autre modèle : si le modèle choisi est indisponible, erreur explicite.

## Ce qui est réel / ce qui ne l'est pas
- Texte et code : réel dès qu'un modèle est `available` et relié à un fournisseur joignable. Facturé comme le playground.
- Image et vidéo : le lab réutilise les lecteurs existants, mais aucun moteur image/vidéo n'est intégré → aucun modèle utilisable ; le lab l'indique et n'affiche aucun résultat.
- Audio : aucun modèle ni moteur dans le registre → section vide explicite.
- Fichiers : aucun envoi de fichier (aucun modèle intégré ne les accepte) ; l'analyse de documents se fait par texte collé (8 000 caractères).
- Pas de streaming dans le lab (la réponse est enregistrée d'un bloc) ; « Arrêter » interrompt l'attente côté navigateur, pas le fournisseur.
- Redis : utilisé pour la limitation de débit (existant). Les statuts du test global sont en mémoire du processus ; aucune donnée permanente n'est dans Redis.

## Types de tests
| Type | Où | Ce que cela prouve |
|---|---|---|
| Unitaire pur | `test_lab_rules.py`, `test_provider_rules.py` | la logique, rien d'autre |
| Intégration simulée | `test_lab.py`, `test_providers.py` (FakeEngine) | routes, base, routeur, facturation ; **pas** une génération réelle |
| Intégration / inférence réelle | `scripts/pilot_e2e.py` et le bouton « Tester » de `/admin/diagnostics` | un vrai moteur a répondu (enregistré dans `model_tests`) |

Un modèle n'est « fonctionnel » (diagnostics) qu'avec un test réel réussi enregistré en base ET le statut `available`.
