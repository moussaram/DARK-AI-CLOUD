from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.models import PublicModelOut
from app.services import model_registry, pricing_service

router = APIRouter(prefix="/api/v1/models", tags=["modèles"])


def _pricing(db, model):
    out = pricing_service.to_out(pricing_service.rule_for(db, model.id))
    return out.model_dump(by_alias=True, exclude_none=True) if out else None


@router.get("", response_model=list[PublicModelOut], response_model_by_alias=True)
def list_models(db: Session = Depends(get_db)):
    """Catalogue public : seuls les modèles publiés. Le statut « available » reflète un déploiement réel."""
    return [model_registry.to_public(m, _pricing(db, m)) for m in model_registry.list_public(db)]


@router.get("/{slug}", response_model=PublicModelOut, response_model_by_alias=True)
def get_model(slug: str, db: Session = Depends(get_db)):
    model = model_registry.get_public(db, slug)
    return model_registry.to_public(model, _pricing(db, model))
