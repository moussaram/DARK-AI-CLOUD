import uuid

from fastapi import APIRouter, Depends, Header, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import require_admin
from app.core.exceptions import AppError, NotFoundError
from app.core.money import from_micro, to_micro
from app.database.models import User, Wallet
from app.database.session import get_db
from app.schemas.billing import AdminUserOut, CreditRequest, UserStatusIn
from app.services import audit_service, auth_service, billing_service, usage_service

router = APIRouter(prefix="/api/v1/admin/users", tags=["admin : utilisateurs"])


def _out(user: User, wallet: Wallet | None, requests: int) -> AdminUserOut:
    return AdminUserOut(id=user.id, name=user.name, email=user.email, created_at=user.created_at,
                        balance=from_micro(wallet.balance_micro if wallet else 0), requests=requests,
                        status="active" if user.is_active else "suspended")


@router.get("", response_model=list[AdminUserOut], response_model_by_alias=True)
def list_users(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    wallets = {w.user_id: w for w in db.scalars(select(Wallet))}
    counts = usage_service.request_counts(db)
    return [_out(u, wallets.get(u.id), counts.get(u.id, 0)) for u in db.scalars(select(User).order_by(User.created_at))]


def _target(db: Session, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("Utilisateur introuvable.")
    return user


@router.post("/{user_id}/credit", status_code=201)
def credit_user(user_id: uuid.UUID, body: CreditRequest, response: Response, admin: User = Depends(require_admin),
                db: Session = Depends(get_db),
                idempotency_key: str = Header(alias="Idempotency-Key", min_length=8, max_length=64)):
    """Crédit manuel par un administrateur (audité, idempotent). Les paiements réels passeront par des webhooks."""
    user = _target(db, user_id)
    entry, replayed = billing_service.credit(db, user.id, to_micro(body.amount),
                                             idempotency_key=f"admin:{user.id}:{idempotency_key}",
                                             description=f"Crédit administrateur : {body.reason}")
    if not replayed:
        audit_service.record(db, "wallet.admin_credit", actor_id=admin.id, target_type="user", target_id=str(user.id),
                             details={"amount_micro": entry.amount_micro, "reason": body.reason})
    db.commit()
    response.status_code = 200 if replayed else 201
    return {"balance": from_micro(entry.balance_after_micro), "replayed": replayed}


@router.patch("/{user_id}/status", response_model=AdminUserOut, response_model_by_alias=True)
def set_status(user_id: uuid.UUID, body: UserStatusIn, admin: User = Depends(require_admin),
               db: Session = Depends(get_db)):
    user = _target(db, user_id)
    if user.id == admin.id:
        raise AppError("Vous ne pouvez pas suspendre votre propre compte.", code="cannot_suspend_self", status_code=409)
    user.is_active = body.status == "active"
    if not user.is_active:
        auth_service.revoke_all_sessions(db, user.id)
    audit_service.record(db, "user.status_change", actor_id=admin.id, target_type="user", target_id=str(user.id),
                         details={"status": body.status})
    db.commit()
    return _out(user, billing_service.get_wallet(db, user.id), usage_service.request_counts(db).get(user.id, 0))
