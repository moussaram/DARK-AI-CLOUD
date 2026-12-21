import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import JSON, BigInteger, Boolean, CheckConstraint, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.time import utcnow
from app.database.base import Base


class ModelCategory(StrEnum):
    TEXT = "text"
    CODE = "code"
    IMAGE = "image"
    VIDEO = "video"


class ModelStatus(StrEnum):
    REGISTERED = "registered"
    VERIFYING = "verifying"
    DOWNLOADING = "downloading"
    INSTALLED = "installed"
    DEPLOYING = "deploying"
    AVAILABLE = "available"
    STOPPED = "stopped"
    FAILED = "failed"


class CommercialUse(StrEnum):
    YES = "yes"
    NO = "no"
    UNKNOWN = "unknown"


class SourceProvider(StrEnum):
    HUGGINGFACE = "huggingface"
    OLLAMA = "ollama"
    LOCAL = "local"


def _in(column: str, enum: type[StrEnum]) -> str:
    return f"{column} IN ({', '.join(repr(e.value) for e in enum)})"


class Engine(Base):
    __tablename__ = "engines"

    key: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(64))
    categories: Mapped[list] = mapped_column(JSON, default=list)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class Model(Base):
    __tablename__ = "models"
    __table_args__ = (
        CheckConstraint(_in("category", ModelCategory), name="category_valid"),
        CheckConstraint(_in("status", ModelStatus), name="status_valid"),
        CheckConstraint(_in("license_commercial_use", CommercialUse), name="license_commercial_valid"),
        CheckConstraint(_in("source_provider", SourceProvider), name="provider_valid"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True)  # identifiant technique public
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(16), index=True)
    engine_key: Mapped[str] = mapped_column(ForeignKey("engines.key"))
    status: Mapped[str] = mapped_column(String(16), default=ModelStatus.REGISTERED.value, index=True)
    is_public: Mapped[bool] = mapped_column(Boolean, default=False)  # affiché dans le catalogue public

    source_provider: Mapped[str] = mapped_column(String(16))
    source_repo: Mapped[str | None] = mapped_column(String(200), nullable=True)
    license_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    license_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    license_commercial_use: Mapped[str] = mapped_column(String(8), default=CommercialUse.UNKNOWN.value)
    provenance_notes: Mapped[str] = mapped_column(Text, default="")

    capabilities: Mapped[list] = mapped_column(JSON, default=list)
    features: Mapped[list] = mapped_column(JSON, default=list)
    use_cases: Mapped[list] = mapped_column(JSON, default=list)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    engine: Mapped[Engine] = relationship()
    versions: Mapped[list["ModelVersion"]] = relationship(
        back_populates="model", cascade="all, delete-orphan", order_by="ModelVersion.created_at"
    )


class ModelVersion(Base):
    __tablename__ = "model_versions"
    __table_args__ = (UniqueConstraint("model_id", "version"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    model_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("models.id", ondelete="CASCADE"), index=True)
    version: Mapped[str] = mapped_column(String(64))
    revision: Mapped[str | None] = mapped_column(String(64), nullable=True)  # commit/tag figé de la source
    quantization: Mapped[str | None] = mapped_column(String(32), nullable=True)
    parameters_billion: Mapped[float | None] = mapped_column(Float, nullable=True)
    context_length: Mapped[int | None] = mapped_column(Integer, nullable=True)
    min_ram_gb: Mapped[float | None] = mapped_column(Float, nullable=True)
    min_vram_gb: Mapped[float | None] = mapped_column(Float, nullable=True)
    disk_size_gb: Mapped[float | None] = mapped_column(Float, nullable=True)
    requires_gpu: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    model: Mapped[Model] = relationship(back_populates="versions")
    files: Mapped[list["ModelFile"]] = relationship(cascade="all, delete-orphan", order_by="ModelFile.path")


class ModelFile(Base):
    __tablename__ = "model_files"
    __table_args__ = (UniqueConstraint("version_id", "path"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("model_versions.id", ondelete="CASCADE"), index=True)
    path: Mapped[str] = mapped_column(String(300))  # relatif au dossier du modèle, jamais absolu
    size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    file_format: Mapped[str | None] = mapped_column(String(16), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
