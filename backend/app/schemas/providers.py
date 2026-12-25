from datetime import datetime

from pydantic import Field

from app.schemas.common import CamelModel


class ProviderKindOut(CamelModel):
    key: str
    name: str
    routable: bool
    categories: list[str]
    streaming: bool
    free_limits: str
    notes: str


class ProviderModelOut(CamelModel):
    model_slug: str
    remote_name: str | None
    priority: int


class ProviderOut(CamelModel):
    slug: str
    name: str
    kind: str
    kind_name: str
    routable: bool
    base_url: str | None
    secret_env: str | None
    secret_configured: bool | None  # la variable d'environnement existe-t-elle ? (jamais sa valeur)
    config: dict
    hardware: dict  # déclaré par l'admin ; null = non documenté
    resources: dict  # communiqué par le fournisseur lors du dernier test
    quota_remaining: None = None  # aucun fournisseur géré n'expose son solde par API : toujours non documenté
    free_limits: str
    streaming: bool
    enabled: bool
    status: str
    last_checked_at: datetime | None
    last_error: str | None
    errors: list[dict]
    suspended_until: datetime | None
    models: list[ProviderModelOut]


class ProviderCreate(CamelModel):
    slug: str = Field(min_length=3, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    kind: str
    base_url: str | None = Field(default=None, max_length=300)
    secret_env: str | None = Field(default=None, max_length=64)
    config: dict | None = None
    hardware: dict | None = None


class ProviderUpdate(CamelModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    enabled: bool | None = None
    hardware: dict | None = None
    config: dict | None = None


class ProviderModelLink(CamelModel):
    model_slug: str
    remote_name: str | None = Field(default=None, max_length=200)
    priority: int = Field(default=100, ge=1, le=1000)


class ProviderTestOut(CamelModel):
    status: str
    detail: str
    provider: ProviderOut
