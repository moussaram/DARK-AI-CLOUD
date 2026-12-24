import os
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core import dburl

_DEV_SECRET = "change-me-in-development-only"


def _is_loopback(url: str) -> bool:
    host = url.split("://", 1)[-1].split("/", 1)[0].rsplit("@", 1)[-1].split(":", 1)[0]
    return host in {"localhost", "127.0.0.1", "::1", "[::1]", "ollama"}  # « ollama » : service Docker Compose interne


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    log_level: str = "INFO"
    secret_key: str = _DEV_SECRET
    database_url: str = "postgresql+psycopg://darkai:darkai@localhost:5432/darkai"
    # Optionnel : URL directe (sans pooler) pour Alembic. Par défaut déduite de DATABASE_URL (Neon : sans « -pooler »).
    migration_database_url: str | None = None
    # Création du PREMIER administrateur au démarrage (offres sans accès Shell). Voir docs/ADMIN_BOOTSTRAP.md.
    # À supprimer des variables d'environnement une fois le compte créé.
    admin_bootstrap_email: str | None = None
    admin_bootstrap_name: str = "Administrateur"
    admin_bootstrap_password: SecretStr | None = None
    redis_url: str = "redis://localhost:6379/0"
    cors_origins: str = "http://localhost:3000"
    ollama_base_url: str = "http://localhost:11434"  # serveur d'inférence : local OU distant (https + jeton)
    engine_auth_token: str | None = None  # jeton Bearer attendu par le reverse proxy devant le serveur d'inférence
    storage_dir: Path = Path("./storage")
    hf_token: str | None = None  # secret serveur (jamais exposé, jamais journalisé)
    hf_base_url: str = "https://huggingface.co"
    catalog_auto_sync: bool = True  # lit les fiches des modèles sur Hugging Face au démarrage (hors tests)
    ollama_models_dir: Path | None = None  # dossier des modèles d'Ollama, si accessible (vérification d'espace disque)
    disk_margin_gb: float = 2.0
    # Si le moteur d'IA tourne sur une AUTRE machine (ou dans un conteneur limité), déclarer ses ressources :
    # elles remplacent alors la détection de la machine du backend.
    engine_host_ram_gb: float | None = None
    engine_host_vram_gb: float | None = None
    engine_host_cpu_cores: int | None = None
    media_retention_days: int = 7  # durée de conservation des fichiers image/vidéo générés
    temp_file_max_age_minutes: int = 60  # âge minimal d'un fichier .part orphelin avant nettoyage
    frontend_base_url: str = "http://localhost:3000"

    # Sessions et mots de passe
    session_cookie_name: str = "dak_session"
    session_ttl_hours: int = 24 * 7
    password_reset_ttl_minutes: int = 60
    password_scrypt_log_n: int = 17  # coût scrypt (N = 2**valeur) ; réduit uniquement dans les tests

    default_max_tokens: int = 1024  # plafond de sortie appliqué (et réservé) si le client n'en donne pas
    api_default_rate_limit_per_minute: int = 60  # clés API sans limite propre

    # Limitation de débit (requêtes par fenêtre)
    auth_rate_limit: int = 10
    auth_rate_window_seconds: int = 600

    @field_validator("app_env")
    @classmethod
    def _check_env(cls, value: str) -> str:
        if value not in {"development", "test", "production"}:
            raise ValueError("APP_ENV doit valoir development, test ou production")
        return value

    @field_validator("database_url", "migration_database_url")
    @classmethod
    def _prepare_database_url(cls, value: str | None) -> str | None:
        """Neon/Render/Heroku : « postgres(ql):// » → psycopg 3 ; Neon : TLS exigé (sslmode=require)."""
        return None if value is None else dburl.prepare(value)

    @model_validator(mode="after")
    def _check_production_secret(self) -> "Settings":
        if self.app_env == "production" and (self.secret_key == _DEV_SECRET or len(self.secret_key) < 32):
            raise ValueError("SECRET_KEY doit être défini (32 caractères minimum) en production")
        if self.app_env == "production" and dburl.is_local(self.database_url):
            raise ValueError("DATABASE_URL n'est pas défini : en production, indiquez l'URL de la base PostgreSQL "
                             "(sur Render : « Internal Database URL »)")
        if self.app_env == "production" and self.ollama_base_url.startswith("http://") and not _is_loopback(self.ollama_base_url):
            raise ValueError("OLLAMA_BASE_URL : un serveur d'inférence distant doit utiliser https:// (le jeton et les "
                             "requêtes ne doivent pas circuler en clair)")
        return self

    @property
    def on_render(self) -> bool:
        """Vrai sur Render : disque éphémère, aucun GPU. Les poids ne doivent jamais y être téléchargés."""
        return os.environ.get("RENDER", "").lower() == "true"

    @property
    def alembic_database_url(self) -> str:
        return self.migration_database_url or dburl.direct_url(self.database_url)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def cookie_secure(self) -> bool:
        return self.is_production

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
