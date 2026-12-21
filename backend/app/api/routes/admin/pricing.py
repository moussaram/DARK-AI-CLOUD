from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import require_admin
from app.database.models import User
from app.database.session import get_db
from app.schemas.billing import PricingEntryOut, PricingIn
from app.services import pricing_service

router = APIRouter(prefix="/api/v1/admin/pricing", tags=["admin : tarification"])


@router.get("", response_model=list[PricingEntryOut], response_model_by_alias=True)
def list_pricing(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    return pricing_service.list_entries(db)


@router.put("/models/{slug}", response_model=PricingEntryOut, response_model_by_alias=True)
def set_pricing(slug: str, body: PricingIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Définit les tarifs (en crédits). Sans tarif actif, un modèle texte/code ne peut pas être appelé."""
    return pricing_service.set_pricing(db, admin, slug, body)
