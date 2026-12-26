from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import CatalogEntry
from app.database.session import get_db
from app.services import catalog_service as svc

router = APIRouter(prefix="/api/v1/catalog", tags=["catalogue"])
CACHE = "public, max-age=60"  # le catalogue change rarement : évite de réveiller la base à chaque visite


@router.get("")
def list_catalog(response: Response,
                 category: str | None = Query(default=None, pattern="^(text|code|image|video)$"),
                 db: Session = Depends(get_db)):
    """Une entrée par version de modèle. Seules les fiches synchronisées depuis Hugging Face sont publiques."""
    q = select(CatalogEntry).where(CatalogEntry.sync_status == "synced").order_by(
        CatalogEntry.category, CatalogEntry.family, CatalogEntry.repo)
    if category:
        q = q.where(CatalogEntry.category == category)
    response.headers["Cache-Control"] = CACHE
    return svc.render(db, list(db.scalars(q)), summary=True)  # liste allégée : la fiche complète est dans le détail


@router.get("/{slug}")
def get_entry(slug: str, response: Response, db: Session = Depends(get_db)):
    entry = db.scalar(select(CatalogEntry).where(CatalogEntry.slug == slug, CatalogEntry.sync_status == "synced"))
    if entry is None:
        raise svc.CatalogError("Fiche introuvable.")
    response.headers["Cache-Control"] = CACHE
    return svc.render(db, [entry])[0]
