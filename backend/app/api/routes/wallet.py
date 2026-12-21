from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.models import User
from app.database.session import get_db
from app.schemas.billing import RecentRequestOut, TransactionOut, UsageOut, WalletOut
from app.services import usage_service

router = APIRouter(prefix="/api/v1", tags=["portefeuille et usage"])
A = dict(response_model_by_alias=True)


@router.get("/wallet", response_model=WalletOut, **A)
def wallet(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Solde disponible et crédits réservés. Les crédits ne sont ajoutés que par le backend (paiement validé ou admin)."""
    return usage_service.wallet_out(db, user)


@router.get("/transactions", response_model=list[TransactionOut], **A)
def transactions(limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0),
                 user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return usage_service.list_transactions(db, user, limit, offset)


@router.get("/usage", response_model=UsageOut, **A)
def usage(days: int = Query(30, ge=1, le=90), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return usage_service.usage_summary(db, user, days)


@router.get("/usage/recent", response_model=list[RecentRequestOut], **A)
def recent(limit: int = Query(20, ge=1, le=100), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return usage_service.recent_requests(db, user, limit)
