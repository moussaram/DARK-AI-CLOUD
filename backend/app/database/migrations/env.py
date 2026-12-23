from alembic import context
from sqlalchemy import create_engine, pool

from app.core import dburl
from app.core.config import get_settings
from app.database import models  # noqa: F401 - enregistre les modèles
from app.database.base import Base

config = context.config
target_metadata = Base.metadata
url = get_settings().alembic_database_url  # connexion directe (pas de pooler) pour les migrations


def run_migrations_offline() -> None:
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(url, poolclass=pool.NullPool, **{k: v for k, v in dburl.engine_kwargs(url).items() if k == "connect_args"})
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
