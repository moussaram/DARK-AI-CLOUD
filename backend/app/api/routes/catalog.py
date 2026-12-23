from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import CatalogEntry
from app.database.session import get_db
from app.services import catalog_service as svc
from app.services import pricing_service

router = APIRouter(prefix="/api/v1/catalog", tags=["catalogue"])


def pricing_for(db, entry):
    model = svc.registry_model(db, entry.repo)
    out = pricing_service.to_out(pricing_service.rule_for(db, model.id)) if model else None
    return out.model_dump(by_alias=True, exclude_none=True) if out else None


@router.get("")
def list_catalog(category: str | None = Query(default=None, pattern="^(text|code|image|video)$"),
                 db: Session = Depends(get_db)):
    """Une entrée par version de modèle. Seules les fiches synchronisées depuis Hugging Face sont publiques."""
    q = select(CatalogEntry).where(CatalogEntry.sync_status == "synced").order_by(
        CatalogEntry.category, CatalogEntry.family, CatalogEntry.repo)
    if category:
        q = q.where(CatalogEntry.category == category)
    return [svc.to_out(db, e, pricing=pricing_for(db, e)) for e in db.scalars(q)]


@router.get("/{slug}")
def get_entry(slug: str, db: Session = Depends(get_db)):
    entry = db.scalar(select(CatalogEntry).where(CatalogEntry.slug == slug, CatalogEntry.sync_status == "synced"))
    if entry is None:
        raise svc.CatalogError("Fiche introuvable.")
    return svc.to_out(db, entry, pricing=pricing_for(db, entry))
