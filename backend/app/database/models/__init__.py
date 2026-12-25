# Importer ici chaque modèle pour qu'Alembic les détecte (Base.metadata).
from app.database.models.api_key import ApiKey
from app.database.models.audit_log import AuditLog
from app.database.models.catalog import CatalogEntry
from app.database.models.billing import Generation, Payment, PricingRule, UsageRecord, Wallet, WalletLedger
from app.database.models.lab import LabConversation, LabMessage, ModelTest
from app.database.models.media import MediaJob
from app.database.models.manager import DownloadJob, ModelDeployment
from app.database.models.provider import InferenceProvider, ProviderModel
from app.database.models.model_registry import Engine, Model, ModelFile, ModelVersion
from app.database.models.user import PasswordResetToken, User, UserSession

__all__ = [
    "ApiKey", "AuditLog", "CatalogEntry", "DownloadJob", "Engine", "Generation", "InferenceProvider", "LabConversation", "LabMessage", "MediaJob", "ModelTest", "Model", "ModelDeployment", "ModelFile", "ModelVersion", "PasswordResetToken", "Payment", "ProviderModel",
    "PricingRule", "UsageRecord", "User", "UserSession", "Wallet", "WalletLedger",
]
