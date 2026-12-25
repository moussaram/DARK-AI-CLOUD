import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.time import utcnow
from app.database.base import Base


class InferenceProvider(Base):
    """Serveur capable d'exécuter des modèles. Le jeton n'est JAMAIS stocké : seul le NOM de la variable
    d'environnement Render qui le contient (secret_env) l'est."""

    __tablename__ = "inference_providers"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(16))  # ollama | zerogpu | colab_manual
    base_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    secret_env: Mapped[str | None] = mapped_column(String(64), nullable=True)
    config: Mapped[dict] = mapped_column(JSON, default=dict)  # ex. appel Gradio d'un Space
    hardware: Mapped[dict] = mapped_column(JSON, default=dict)  # DÉCLARÉ par l'admin ; clé absente = non documenté
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)

    last_status: Mapped[str] = mapped_column(String(16), default="unknown")  # unknown|online|offline|error|quota_exhausted|manual
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    resources: Mapped[dict] = mapped_column(JSON, default=dict)  # ce que le fournisseur a réellement communiqué
    errors: Mapped[list] = mapped_column(JSON, default=list)  # 20 dernières erreurs {at, message}
    suspended_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ProviderModel(Base):
    __tablename__ = "provider_models"
    __table_args__ = (UniqueConstraint("provider_id", "model_id", name="uq_provider_model"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    provider_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("inference_providers.id", ondelete="CASCADE"), index=True)
    model_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("models.id", ondelete="CASCADE"), index=True)
    remote_name: Mapped[str | None] = mapped_column(String(200), nullable=True)  # tag Ollama côté serveur
    priority: Mapped[int] = mapped_column(Integer, default=100)  # plus petit = essayé d'abord
