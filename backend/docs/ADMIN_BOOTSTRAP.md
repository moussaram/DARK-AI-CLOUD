# Premier administrateur sans Shell (Render gratuit)

Au démarrage (après `alembic upgrade head`, exécuté par `scripts/start.sh`), le backend crée **un** administrateur
s'il n'en existe **aucun**, à partir de ces variables d'environnement :

| Variable | Rôle |
|---|---|
| `ADMIN_BOOTSTRAP_EMAIL` | e-mail de connexion |
| `ADMIN_BOOTSTRAP_NAME` | nom affiché (défaut « Administrateur ») |
| `ADMIN_BOOTSTRAP_PASSWORD` | mot de passe (même politique que l'inscription : 8 à 128 caractères, robuste) |

## Procédure
1. Render → service → Environment : ajouter les 3 variables, sauvegarder (redéploiement automatique).
2. Dans les logs, chercher « compte administrateur créé ».
3. Se connecter sur `/login`.
4. **Supprimer les 3 variables** dans Render. L'application démarre normalement sans elles.

## Garanties
- Mot de passe jamais journalisé (les erreurs ne citent que le nom des champs), jamais en clair en base (scrypt, `hash_password`), masqué dans `repr(settings)`.
- Un seul administrateur créé : si un admin existe déjà, rien n'est fait (son mot de passe n'est jamais modifié).
- Un compte existant non administrateur n'est jamais promu automatiquement (refus journalisé).
- Aucune route HTTP ne permet de créer un administrateur.
- Variables absentes/incomplètes/invalides : simple avertissement, le démarrage continue.
- Deux instances simultanées : l'unicité de l'e-mail empêche le doublon.
- Aucune migration : aucun changement de schéma (migrations 0001–0005 inchangées).
