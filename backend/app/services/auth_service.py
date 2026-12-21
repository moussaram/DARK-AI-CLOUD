import uuid
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.email import EmailSender
from app.core.exceptions import AppError, AuthenticationError
from app.core.security import burn_password_check, generate_token, hash_password, hash_token, verify_password
from app.core.time import as_utc, utcnow
from app.database.models import PasswordResetToken, User, UserSession
from app.services import audit_service, billing_service


class EmailAlreadyUsedError(AppError):
    status_code = 409
    code = "email_already_registered"


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))


def register_user(db: Session, *, name: str, email: str, password: str) -> User:
    if get_user_by_email(db, email):
        raise EmailAlreadyUsedError("Un compte existe déjà avec cette adresse e-mail.")
    user = User(name=name, email=email, password_hash=hash_password(password), role="user")
    db.add(user)
    try:
        db.flush()
    except IntegrityError:  # course entre deux inscriptions simultanées
        db.rollback()
        raise EmailAlreadyUsedError("Un compte existe déjà avec cette adresse e-mail.") from None
    billing_service.create_wallet(db, user.id)
    audit_service.record(db, "user.register", actor_id=user.id, target_type="user", target_id=str(user.id))
    db.commit()
    return user


def authenticate(db: Session, *, email: str, password: str) -> User:
    user = get_user_by_email(db, email)
    if user is None:
        burn_password_check(password)
        raise AuthenticationError("E-mail ou mot de passe incorrect.")
    if not verify_password(password, user.password_hash) or not user.is_active:
        audit_service.record(db, "user.login_failed", actor_id=user.id, target_type="user", target_id=str(user.id))
        db.commit()
        raise AuthenticationError("E-mail ou mot de passe incorrect.")
    audit_service.record(db, "user.login", actor_id=user.id, target_type="user", target_id=str(user.id))
    return user


def create_session(db: Session, user: User, user_agent: str | None) -> str:
    """Crée une session serveur et renvoie le jeton (stocké uniquement sous forme de hash)."""
    token = generate_token()
    db.add(UserSession(
        user_id=user.id,
        token_hash=hash_token(token),
        user_agent=(user_agent or "")[:200] or None,
        expires_at=utcnow() + timedelta(hours=get_settings().session_ttl_hours),
    ))
    db.commit()
    return token


def get_user_for_session(db: Session, token: str) -> User | None:
    session = db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(token)))
    if session is None or session.revoked_at is not None or as_utc(session.expires_at) <= utcnow():
        return None
    user = db.get(User, session.user_id)
    return user if user and user.is_active else None


def revoke_session(db: Session, token: str) -> None:
    db.execute(
        update(UserSession)
        .where(UserSession.token_hash == hash_token(token), UserSession.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
    db.commit()


def revoke_all_sessions(db: Session, user_id: uuid.UUID, keep_token: str | None = None) -> None:
    stmt = update(UserSession).where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
    if keep_token:
        stmt = stmt.where(UserSession.token_hash != hash_token(keep_token))
    db.execute(stmt.values(revoked_at=utcnow()))


def request_password_reset(db: Session, email: str, sender: EmailSender) -> None:
    """Ne révèle jamais si l'adresse existe : la route répond toujours pareil."""
    user = get_user_by_email(db, email)
    if user is None or not user.is_active:
        return
    token = generate_token()
    db.add(PasswordResetToken(
        user_id=user.id,
        token_hash=hash_token(token),
        expires_at=utcnow() + timedelta(minutes=get_settings().password_reset_ttl_minutes),
    ))
    audit_service.record(db, "user.password_reset_requested", actor_id=user.id, target_type="user", target_id=str(user.id))
    db.commit()
    sender.send_password_reset(user.email, f"{get_settings().frontend_base_url}/reset-password?token={token}")


def reset_password(db: Session, token: str, new_password: str) -> None:
    row = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(token)))
    if row is None or row.used_at is not None or as_utc(row.expires_at) <= utcnow():
        raise AppError("Lien de réinitialisation invalide ou expiré.", code="invalid_reset_token")
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise AppError("Lien de réinitialisation invalide ou expiré.", code="invalid_reset_token")
    user.password_hash = hash_password(new_password)
    row.used_at = utcnow()
    revoke_all_sessions(db, user.id)
    audit_service.record(db, "user.password_reset", actor_id=user.id, target_type="user", target_id=str(user.id))
    db.commit()


def change_password(db: Session, user: User, current: str, new: str, keep_token: str | None) -> None:
    if not verify_password(current, user.password_hash):
        raise AuthenticationError("Mot de passe actuel incorrect.", code="wrong_password")
    user.password_hash = hash_password(new)
    revoke_all_sessions(db, user.id, keep_token)
    audit_service.record(db, "user.password_changed", actor_id=user.id, target_type="user", target_id=str(user.id))
    db.commit()


def update_profile(db: Session, user: User, name: str, email: str) -> User:
    if email != user.email and get_user_by_email(db, email):
        raise EmailAlreadyUsedError("Cette adresse e-mail est déjà utilisée.")
    user.name, user.email = name, email
    audit_service.record(db, "user.profile_updated", actor_id=user.id, target_type="user", target_id=str(user.id))
    db.commit()
    return user


def deactivate_account(db: Session, user: User) -> None:
    from app.services.api_key_service import revoke_all_keys

    user.is_active = False
    revoke_all_sessions(db, user.id)
    revoke_all_keys(db, user.id)
    audit_service.record(db, "user.deactivated", actor_id=user.id, target_type="user", target_id=str(user.id))
    db.commit()
