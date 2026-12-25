import os

from fastapi import APIRouter, Depends
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.dependencies import require_admin
from app.core.exceptions import AppError, NotFoundError
from app.database.models import InferenceProvider, Model, ProviderModel, User
from app.database.session import get_db
from app.schemas.providers import (ProviderCreate, ProviderKindOut, ProviderModelLink, ProviderOut, ProviderTestOut,
                                   ProviderUpdate)
from app.services import audit_service, provider_rules as rules, provider_service as svc

router = APIRouter(prefix="/api/v1/admin/providers", tags=["admin : fournisseurs d'inférence"])
OUT = dict(response_model_by_alias=True)


def render(db: Session, p: InferenceProvider) -> ProviderOut:
    spec = rules.KINDS[p.kind]
    links = db.execute(select(Model.slug, ProviderModel.remote_name, ProviderModel.priority)
                       .join(ProviderModel, ProviderModel.model_id == Model.id)
                       .where(ProviderModel.provider_id == p.id).order_by(ProviderModel.priority)).all()
    return ProviderOut(
        slug=p.slug, name=p.name, kind=p.kind, kind_name=spec.name, routable=spec.routable, base_url=p.base_url,
        secret_env=p.secret_env, secret_configured=(p.secret_env in os.environ) if p.secret_env else None,
        config=p.config or {}, hardware=rules.hardware_view(p.hardware), resources=p.resources or {},
        free_limits=spec.free_limits, streaming=spec.streaming, enabled=p.enabled, status=p.last_status,
        last_checked_at=p.last_checked_at, last_error=p.last_error, errors=list(p.errors or []),
        suspended_until=p.suspended_until,
        models=[{"model_slug": s, "remote_name": r, "priority": pr} for s, r, pr in links])


@router.get("/kinds", response_model=list[ProviderKindOut], **OUT)
def kinds(_: User = Depends(require_admin)):
    return [ProviderKindOut(key=k.key, name=k.name, routable=k.routable, categories=list(k.categories),
                            streaming=k.streaming, free_limits=k.free_limits, notes=k.notes) for k in rules.KINDS.values()]


@router.get("", response_model=list[ProviderOut], **OUT)
def list_providers(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(InferenceProvider).order_by(InferenceProvider.created_at)).all()
    return [render(db, p) for p in rows]


@router.post("", response_model=ProviderOut, status_code=201, **OUT)
def create_provider(body: ProviderCreate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    p = svc.create(db, slug=body.slug, name=body.name, kind=body.kind, base_url=body.base_url,
                   secret_env=body.secret_env, config=body.config, hardware=body.hardware)
    audit_service.record(db, "provider.create", actor_id=admin.id, target_type="provider", target_id=p.slug,
                         details={"kind": p.kind})
    db.commit()
    return render(db, p)


@router.patch("/{slug}", response_model=ProviderOut, **OUT)
def update_provider(slug: str, body: ProviderUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    p = svc.get(db, slug)
    if body.name is not None:
        p.name = body.name.strip()
    if body.hardware is not None:
        p.hardware = {k: v for k, v in rules.hardware_view(body.hardware).items() if v is not None}
    if body.config is not None and p.kind == "zerogpu":
        try:
            p.config = rules.validate_gradio_config(body.config)
        except ValueError as exc:
            raise AppError(str(exc), code="invalid_provider") from exc
    if body.enabled is not None:
        if body.enabled:
            if not rules.KINDS[p.kind].routable:
                raise AppError("Ce fournisseur n'est pas connectable : il ne peut pas être activé.", code="provider_not_routable")
            if p.last_status != "online":
                raise AppError("Testez la connexion avec succès avant d'activer ce fournisseur.", code="provider_not_tested")
        p.enabled = body.enabled
    audit_service.record(db, "provider.update", actor_id=admin.id, target_type="provider", target_id=p.slug,
                         details={"enabled": p.enabled})
    db.commit()
    return render(db, p)


@router.delete("/{slug}", status_code=204)
def delete_provider(slug: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    p = svc.get(db, slug)
    db.execute(delete(ProviderModel).where(ProviderModel.provider_id == p.id))
    db.delete(p)
    audit_service.record(db, "provider.delete", actor_id=admin.id, target_type="provider", target_id=slug)
    db.commit()


@router.post("/{slug}/test", response_model=ProviderTestOut, **OUT)
async def test_provider(slug: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    p = svc.get(db, slug)
    result = await svc.probe(db, p)
    if result["status"] != "online" and p.enabled:
        p.enabled = False  # un fournisseur qui ne répond plus ne reçoit plus de requêtes clients
    audit_service.record(db, "provider.test", actor_id=admin.id, target_type="provider", target_id=slug,
                         details={"status": result["status"]})
    db.commit()
    return ProviderTestOut(status=result["status"], detail=result["detail"], provider=render(db, p))


@router.put("/{slug}/models", response_model=ProviderOut, **OUT)
def link_model(slug: str, body: ProviderModelLink, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    p = svc.get(db, slug)
    spec = rules.KINDS[p.kind]
    if not spec.routable:
        raise AppError("Ce fournisseur n'est pas connectable : aucun modèle ne peut lui être associé.", code="provider_not_routable")
    model = db.scalar(select(Model).where(Model.slug == body.model_slug))
    if model is None:
        raise NotFoundError("Modèle introuvable.")
    if model.category not in spec.categories:
        raise AppError(f"Ce fournisseur ne prend pas en charge la catégorie « {model.category} ».", code="provider_category_mismatch")
    link = db.scalar(select(ProviderModel).where(ProviderModel.provider_id == p.id, ProviderModel.model_id == model.id))
    if link is None:
        link = ProviderModel(provider_id=p.id, model_id=model.id)
        db.add(link)
    link.remote_name, link.priority = body.remote_name, body.priority
    audit_service.record(db, "provider.link_model", actor_id=admin.id, target_type="provider", target_id=slug,
                         details={"model": model.slug})
    db.commit()
    return render(db, p)


@router.delete("/{slug}/models/{model_slug}", response_model=ProviderOut, **OUT)
def unlink_model(slug: str, model_slug: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    p = svc.get(db, slug)
    model = db.scalar(select(Model).where(Model.slug == model_slug))
    if model is not None:
        db.execute(delete(ProviderModel).where(ProviderModel.provider_id == p.id, ProviderModel.model_id == model.id))
    audit_service.record(db, "provider.unlink_model", actor_id=admin.id, target_type="provider", target_id=slug,
                         details={"model": model_slug})
    db.commit()
    return render(db, p)
