import uuid

from sqlalchemy.orm import Session

from app.database.models import AuditLog


def record(db: Session, action: str, *, actor_id: uuid.UUID | None = None, target_type: str | None = None,
           target_id: str | None = None, details: dict | None = None) -> None:
    """Ajoute une entrée d'audit à la transaction en cours (ne jamais y mettre de secret)."""
    db.add(AuditLog(actor_id=actor_id, action=action, target_type=target_type, target_id=target_id, details=details or {}))
