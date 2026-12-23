from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import require_admin
from app.api.routes.catalog import pricing_for
from app.core.config import get_settings
from app.database.models import CatalogEntry, User
from app.database.models.model_registry import CommercialUse, ModelCategory, SourceProvider
from app.database.session import get_db, get_session_factory
from app.schemas.common import CamelModel
from app.schemas.models import ModelCreate
from app.services import audit_service, catalog_service as svc
from app.services import model_registry

router = APIRouter(prefix="/api/v1/admin/catalog", tags=["admin : catalogue"])


class EntryCreate(CamelModel):
    repo: str = Field(max_length=200)
    category: ModelCategory
    family: str = Field(min_length=2, max_length=64)


class RegisterBody(CamelModel):
    engine: str


@router.get("")
def list_all(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Toutes les entrées, y compris non synchronisées / introuvables (invisibles côté client)."""
    svc.ensure_seeded(db)
    q = select(CatalogEntry).order_by(CatalogEntry.category, CatalogEntry.family, CatalogEntry.repo)
    return [svc.to_out(db, e, admin=True, pricing=pricing_for(db, e)) for e in db.scalars(q)]


@router.post("/sync", status_code=202)
def start_sync(background: BackgroundTasks, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    settings = get_settings()
    audit_service.record(db, "catalog.sync", actor_id=admin.id, target_type="catalog")
    db.commit()
    background.add_task(svc.sync_all, get_session_factory(), settings.hf_base_url,
                        settings.hf_token)
    return svc.progress() | {"running": True}


@router.get("/sync/status")
def sync_status(_: User = Depends(require_admin)):
    return svc.progress()


@router.post("/entries", status_code=201)
def add_entry(body: EntryCreate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    entry = svc.add_entry(db, body.repo.strip(), body.category.value, body.family.strip())
    audit_service.record(db, "catalog.add", actor_id=admin.id, target_type="catalog", target_id=entry.slug)
    db.commit()
    return svc.to_out(db, entry, admin=True)


@router.post("/{slug}/register", status_code=201)
def register_model(slug: str, body: RegisterBody, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Enregistre la version dans le registre (statut « registered », non public, aucun téléchargement).
    Le tarif se règle ensuite dans la page Tarifs ; l'installation passe par le Model Manager."""
    entry = db.scalar(select(CatalogEntry).where(CatalogEntry.slug == slug, CatalogEntry.sync_status == "synced"))
    if entry is None:
        raise svc.CatalogError("Fiche introuvable ou non synchronisée.")
    if svc.registry_model(db, entry.repo):
        raise svc.CatalogError("Cette version est déjà dans le registre.", status_code=409)
    d = entry.datasheet
    lic = d.get("license") or {}
    model = model_registry.create_model(db, admin, ModelCreate(
        slug=entry.slug[:62].rstrip("-"), name=(d.get("officialName") or entry.repo)[:120],
        description=(d.get("description") or "")[:2000], category=ModelCategory(entry.category), engine=body.engine,
        source_provider=SourceProvider.HUGGINGFACE, source_repo=entry.repo, license_name=(lic.get("name") or None),
        license_url=lic.get("url"), license_commercial_use=CommercialUse(lic.get("commercialUse") or "unknown"),
        provenance_notes="Créé depuis la fiche du catalogue (métadonnées Hugging Face)."))
    return {"slug": model.slug, "status": model.status}
