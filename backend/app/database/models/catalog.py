import uuid
from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, DateTime, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.time import utcnow
from app.database.base import Base


class CatalogEntry(Base):
    """Fiche technique d'UNE version précise d'un modèle. `datasheet` vient exclusivement de l'API Hugging Face
    (aucune valeur saisie ou estimée) ; tant qu'elle n'est pas synchronisée, la fiche n'est pas publique."""

    __tablename__ = "catalog_entries"
    __table_args__ = (
        CheckConstraint("category IN ('text', 'code', 'image', 'video')", name="category_valid"),
        CheckConstraint("sync_status IN ('pending', 'synced', 'not_found', 'error')", name="sync_status_valid"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    repo: Mapped[str] = mapped_column(String(200), unique=True)
    category: Mapped[str] = mapped_column(String(8), index=True)
    family: Mapped[str] = mapped_column(String(64))
    sync_status: Mapped[str] = mapped_column(String(12), default="pending", index=True)
    sync_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    datasheet: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
