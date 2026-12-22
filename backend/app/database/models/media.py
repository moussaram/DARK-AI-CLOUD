import uuid
from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.time import utcnow
from app.database.base import Base


class MediaJob(Base):
    """Tâche asynchrone image/vidéo. Le prompt n'est pas conservé ; les fichiers sont sous STORAGE_DIR/media."""

    __tablename__ = "media_jobs"
    __table_args__ = (
        CheckConstraint("status IN ('queued', 'running', 'completed', 'failed', 'cancelled')", name="status_valid"),
        CheckConstraint("category IN ('image', 'video')", name="category_valid"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    generation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("generations.id"), unique=True)
    model_slug: Mapped[str] = mapped_column(String(64))
    category: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(12), default="queued", index=True)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    engine_job_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    files: Mapped[list] = mapped_column(JSON, default=list)  # noms relatifs : 0.png, 1.png…
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
