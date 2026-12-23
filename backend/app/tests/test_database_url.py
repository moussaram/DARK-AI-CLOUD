from app.core import dburl

POOLED = "postgresql://user:p%40ss@ep-cool-123-pooler.eu-central-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
DIRECT = "postgresql://user:p%40ss@ep-cool-123.eu-central-1.aws.neon.tech/neondb"


def test_neon_url_is_converted_to_psycopg3_and_keeps_secrets_untouched():
    url = dburl.prepare(POOLED)
    assert url.startswith("postgresql+psycopg://user:p%40ss@ep-cool-123-pooler.eu-central-1.aws.neon.tech/neondb?")
    assert "sslmode=require" in url and "channel_binding=require" in url


def test_postgres_scheme_alias_is_accepted():
    assert dburl.normalize("postgres://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert dburl.normalize("postgresql+psycopg://u:p@h/db") == "postgresql+psycopg://u:p@h/db"


def test_tls_is_added_for_neon_when_missing_and_never_weakened():
    assert dburl.prepare(DIRECT).endswith("sslmode=require")
    assert dburl.prepare(DIRECT + "?sslmode=verify-full").count("sslmode=verify-full") == 1
    assert dburl.prepare("postgresql://u:p@postgres:5432/db") == "postgresql+psycopg://u:p@postgres:5432/db"


def test_migrations_use_direct_endpoint_not_pooler():
    assert "-pooler" not in dburl.direct_url(dburl.prepare(POOLED))
    assert dburl.direct_url(dburl.prepare(DIRECT)) == dburl.prepare(DIRECT)
    assert "p%40ss" in dburl.direct_url(dburl.prepare(POOLED))


def test_engine_kwargs_for_neon_handle_sleep_and_pgbouncer():
    pooled = dburl.engine_kwargs(dburl.prepare(POOLED))
    assert pooled["pool_pre_ping"] and pooled["pool_recycle"] <= 300
    assert pooled["connect_args"]["prepare_threshold"] is None and pooled["connect_args"]["connect_timeout"] >= 10
    direct = dburl.engine_kwargs(dburl.prepare(DIRECT))
    assert "prepare_threshold" not in direct["connect_args"] and direct["connect_args"]["keepalives"] == 1


def test_local_and_sqlite_urls_get_no_remote_tuning():
    assert dburl.engine_kwargs("postgresql+psycopg://a:b@localhost:5432/d") == {"pool_pre_ping": True}
    assert dburl.engine_kwargs("sqlite+pysqlite:///:memory:") == {"pool_pre_ping": True}
    assert dburl.is_local("postgresql+psycopg://a:b@localhost/d") and not dburl.is_local(POOLED)


def test_settings_normalize_url_and_refuse_localhost_in_production():
    import pytest

    from app.core.config import Settings

    neon = Settings(_env_file=None, app_env="production", secret_key="x" * 40, database_url=DIRECT)
    assert neon.database_url.startswith("postgresql+psycopg://") and "sslmode=require" in neon.database_url
    assert neon.alembic_database_url == neon.database_url
    pooled = Settings(_env_file=None, database_url=POOLED)
    assert "-pooler" not in pooled.alembic_database_url
    with pytest.raises(ValueError, match="DATABASE_URL"):
        Settings(_env_file=None, app_env="production", secret_key="x" * 40,
                 database_url="postgresql://u:p@localhost:5432/db")
