from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.dependencies import require_admin
from app.database.models import User
from app.database.session import get_db
from app.engines.registry import ENGINE_SPECS
from app.schemas.models import (AdminModelOut, EngineOut, FileCreate, ModelCreate, ModelUpdate, VersionCreate)
from app.services import model_registry as svc

router = APIRouter(prefix="/api/v1/admin", tags=["admin : modèles"])
R = dict(response_model=AdminModelOut, response_model_by_alias=True)


@router.get("/engines", response_model=list[EngineOut], response_model_by_alias=True)
def list_engines(_: User = Depends(require_admin)):
    """Liste blanche des moteurs. Présence dans cette liste ≠ moteur installé."""
    return [EngineOut(key=s.key, name=s.name, categories=list(s.categories), description=s.description)
            for s in ENGINE_SPECS.values()]


@router.get("/models", response_model=list[AdminModelOut], response_model_by_alias=True)
def list_models(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    return [svc.to_admin(m) for m in svc.list_models(db)]


@router.post("/models", status_code=201, **R)
def create_model(body: ModelCreate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return svc.to_admin(svc.create_model(db, admin, body))


@router.get("/models/{slug}", **R)
def get_model(slug: str, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    return svc.to_admin(svc.get_model(db, slug))


@router.patch("/models/{slug}", **R)
def update_model(slug: str, body: ModelUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return svc.to_admin(svc.update_model(db, admin, slug, body))


@router.delete("/models/{slug}", status_code=204)
def delete_model(slug: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    svc.delete_model(db, admin, slug)
    return Response(status_code=204)


@router.post("/models/{slug}/versions", status_code=201, **R)
def add_version(slug: str, body: VersionCreate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return svc.to_admin(svc.add_version(db, admin, slug, body))


@router.post("/models/{slug}/versions/{version}/files", status_code=201, **R)
def add_file(slug: str, version: str, body: FileCreate, admin: User = Depends(require_admin),
             db: Session = Depends(get_db)):
    return svc.to_admin(svc.add_file(db, admin, slug, version, body))
