from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.models import PublicModelOut
from app.services import model_registry

router = APIRouter(prefix="/api/v1/models", tags=["modèles"])


@router.get("", response_model=list[PublicModelOut], response_model_by_alias=True)
def list_models(db: Session = Depends(get_db)):
    """Catalogue public : seuls les modèles publiés. Le statut « available » reflète un déploiement réel."""
    return [model_registry.to_public(m) for m in model_registry.list_public(db)]


@router.get("/{slug}", response_model=PublicModelOut, response_model_by_alias=True)
def get_model(slug: str, db: Session = Depends(get_db)):
    return model_registry.to_public(model_registry.get_public(db, slug))
