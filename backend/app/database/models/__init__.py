# Importer ici chaque modèle pour qu'Alembic les détecte (Base.metadata).
from app.database.models.api_key import ApiKey
from app.database.models.audit_log import AuditLog
from app.database.models.model_registry import Engine, Model, ModelFile, ModelVersion
from app.database.models.user import PasswordResetToken, User, UserSession

__all__ = [
    "ApiKey", "AuditLog", "Engine", "Model", "ModelFile", "ModelVersion", "PasswordResetToken", "User", "UserSession",
]
