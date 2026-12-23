"""Création du premier administrateur à partir de variables d'environnement (démarrage du backend).

Garanties : jamais de mot de passe dans les logs ni en clair en base (hachage existant) ; ne crée un compte que
s'il n'existe AUCUN administrateur ; ne modifie ni ne promeut jamais un compte existant ; aucune route publique."""
import logging

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import hash_password
from app.database.models import User
from app.schemas.auth import RegisterRequest
from app.services import audit_service, auth_service, billing_service

logger = logging.getLogger(__name__)

NOT_CONFIGURED = "not_configured"
INCOMPLETE = "incomplete"
ADMIN_EXISTS = "admin_exists"
EMAIL_IN_USE = "email_in_use"
INVALID = "invalid"
CREATED = "created"


def bootstrap_admin(db: Session, settings: Settings) -> str:
    email = (settings.admin_bootstrap_email or "").strip()
    secret = settings.admin_bootstrap_password
    password = secret.get_secret_value() if secret else ""
    if not email and not password:
        return NOT_CONFIGURED
    if not email or not password:
        logger.warning("Bootstrap administrateur ignoré : ADMIN_BOOTSTRAP_EMAIL et ADMIN_BOOTSTRAP_PASSWORD "
                       "doivent être définis ensemble.")
        return INCOMPLETE

    if db.scalar(select(User.id).where(User.role == "admin").limit(1)) is not None:
        logger.info("Bootstrap administrateur : un administrateur existe déjà, rien à faire. "
                    "Vous pouvez supprimer les variables ADMIN_BOOTSTRAP_*.")
        return ADMIN_EXISTS

    try:  # mêmes règles que l'inscription (e-mail, nom, robustesse du mot de passe)
        data = RegisterRequest(name=settings.admin_bootstrap_name, email=email, password=password)
    except ValidationError as exc:
        # Jamais str(exc) : il contient la valeur saisie (le mot de passe). Seuls les noms de champs sont journalisés.
        fields = sorted({str(err["loc"][-1]) for err in exc.errors()})
        logger.error("Bootstrap administrateur refusé : valeurs invalides pour %s.", ", ".join(fields))
        return INVALID

    if auth_service.get_user_by_email(db, data.email) is not None:
        logger.error("Bootstrap administrateur refusé : cette adresse e-mail appartient déjà à un compte "
                     "non administrateur (il n'est jamais promu automatiquement).")
        return EMAIL_IN_USE

    user = User(name=data.name, email=data.email, password_hash=hash_password(data.password), role="admin")
    db.add(user)
    try:
        db.flush()  # l'unicité de l'e-mail protège contre deux instances qui démarrent en même temps
        billing_service.create_wallet(db, user.id)
        audit_service.record(db, "admin.bootstrap", actor_id=user.id, target_type="user", target_id=str(user.id))
        db.commit()
    except Exception:  # noqa: BLE001 - course ou erreur base : on annule, rien n'est créé à moitié
        db.rollback()
        logger.warning("Bootstrap administrateur non effectué (un autre processus l'a peut-être déjà fait).")
        return ADMIN_EXISTS
    logger.info("Bootstrap administrateur : compte administrateur créé. Supprimez maintenant les variables "
                "ADMIN_BOOTSTRAP_* de l'environnement.")
    return CREATED
