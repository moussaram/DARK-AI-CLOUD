"""Adaptation de DATABASE_URL aux bases PostgreSQL gérées (Neon, Render, Heroku…). Module sans dépendance externe.

Pilote : psycopg 3 (synchrone). asyncpg n'est PAS utilisé ; s'il l'était un jour, « sslmode » devrait être traduit
en « ssl » (asyncpg ne comprend pas les paramètres libpq)."""
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

DRIVER = "postgresql+psycopg://"
NEON_SUFFIX = ".neon.tech"


def normalize(url: str) -> str:
    """postgres:// et postgresql:// (formats Neon/Render/Heroku) → pilote psycopg 3."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return DRIVER + url[len(prefix):]
    return url


def host_of(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


def is_local(url: str) -> bool:
    return host_of(url) in {"", "localhost", "127.0.0.1", "::1"}


def is_neon(url: str) -> bool:
    return host_of(url).endswith(NEON_SUFFIX)


def is_pooled(url: str) -> bool:
    """Endpoint Neon « pooler » (PgBouncer en mode transaction)."""
    return is_neon(url) and "-pooler" in host_of(url).split(".")[0]


def _with_query(url: str, **params: str) -> str:
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    for key, value in params.items():
        query.setdefault(key, value)
    return urlunsplit(parts._replace(query=urlencode(query)))


def ensure_tls(url: str) -> str:
    """Neon n'accepte que le TLS : sslmode=require est ajouté s'il manque (jamais retiré ni affaibli)."""
    return _with_query(url, sslmode="require") if is_neon(url) else url


def direct_url(url: str) -> str:
    """URL de connexion DIRECTE (sans « -pooler »), recommandée pour les migrations Alembic."""
    if not is_pooled(url):
        return url
    parts = urlsplit(url)
    netloc = parts.netloc.replace("-pooler", "", 1)
    return urlunsplit(parts._replace(netloc=netloc))


def prepare(url: str) -> str:
    return ensure_tls(normalize(url))


def engine_kwargs(url: str) -> dict:
    """Réglages du moteur SQLAlchemy pour PostgreSQL géré : reconnexion après mise en veille de la base."""
    if not url.startswith(DRIVER) or is_local(url):
        return {"pool_pre_ping": True}
    connect_args: dict = {
        "connect_timeout": 15,  # réveil à froid de Neon (quelques secondes)
        "keepalives": 1, "keepalives_idle": 30, "keepalives_interval": 10, "keepalives_count": 3,
    }
    if is_pooled(url):
        connect_args["prepare_threshold"] = None  # PgBouncer (mode transaction) : pas de requêtes préparées côté serveur
    return {
        "pool_pre_ping": True,  # teste la connexion avant usage : remplace celles coupées par la mise en veille
        "pool_recycle": 240,  # recycle avant la coupure des connexions inactives
        "pool_size": 5, "max_overflow": 5, "pool_timeout": 30,
        "connect_args": connect_args,
    }
