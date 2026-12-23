# PostgreSQL sur Neon (offre gratuite)

## Variable à ajouter dans Render (jamais dans GitHub)
Service web → Environment → `DATABASE_URL` = la « connection string » Neon, telle quelle, par exemple
`postgresql://utilisateur:motdepasse@ep-xxxx-pooler.<région>.aws.neon.tech/neondb?sslmode=require`.
Le code la convertit pour psycopg 3 et ajoute `sslmode=require` s'il manque. Aucun identifiant n'est stocké dans le dépôt.

Variables Render minimales : `APP_ENV=production`, `SECRET_KEY` (≥ 32 caractères), `DATABASE_URL`, `CORS_ORIGINS`,
`FRONTEND_BASE_URL`. Redis (`REDIS_URL`) est optionnel : sans lui, les limites de débit sont désactivées (fail-open).

## Ce qui est géré
- **Pilote** : SQLAlchemy 2 + **psycopg 3** (synchrone). asyncpg n'est pas utilisé (et n'accepterait pas `sslmode`).
- **TLS** : `sslmode=require` imposé pour les hôtes `*.neon.tech`, jamais affaibli si vous demandez `verify-full`.
- **Pooler (PgBouncer)** : endpoint `-pooler` pour l'application (limite de connexions de l'offre gratuite) ; les requêtes
  préparées côté serveur sont désactivées (`prepare_threshold=None`), incompatibles avec PgBouncer en mode transaction.
- **Migrations Alembic** : exécutées sur l'endpoint **direct** (`-pooler` retiré automatiquement ; ou
  `MIGRATION_DATABASE_URL`), au démarrage (`scripts/start.sh`), avec jusqu'à 5 tentatives espacées de 5 s.
- **Mise en veille** (Neon suspend la base après inactivité) : `pool_pre_ping`, recyclage des connexions toutes les
  4 min, keepalives TCP, `connect_timeout=15` pour absorber le réveil. La première requête après une veille peut
  prendre quelques secondes ; les connexions coupées sont remplacées automatiquement.
- **Production sans localhost** : `APP_ENV=production` refuse de démarrer si `DATABASE_URL` pointe sur localhost, et
  `start.sh` s'arrête si la variable est absente.
- Pas de SQLite : la base reste PostgreSQL (SQLite n'est utilisé que par les tests automatisés).

## Vérification
`GET /health/ready` renvoie `database: ok` quand la connexion Neon fonctionne.
Limites : l'offre gratuite plafonne le stockage et le temps de calcul ; une requête pendant le réveil peut dépasser
`pool_timeout`. Je n'ai pas pu tester contre une vraie base Neon depuis l'environnement de développement.
