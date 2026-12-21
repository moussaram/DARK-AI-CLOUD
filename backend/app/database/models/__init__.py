# Importer ici chaque modèle pour qu'Alembic les détecte (Base.metadata).
from app.database.models.api_key import ApiKey
from app.database.models.audit_log import AuditLog
from app.database.models.user import PasswordResetToken, User, UserSession

__all__ = ["ApiKey", "AuditLog", "PasswordResetToken", "User", "UserSession"]
