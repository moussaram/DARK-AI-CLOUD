import asyncio
from collections.abc import Callable

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.api.dependencies import get_engine_factory, get_session_maker, require_admin
from app.core.exceptions import AppError, NotFoundError
from app.database.models import Model, ModelTest, User
from app.database.session import get_db
from app.schemas.lab import DiagnosticOut, ModelTestOut, TestAllStatus
from app.services import audit_service
from app.services import lab_service as svc

router = APIRouter(prefix="/api/v1/admin/lab", tags=["admin : tests et diagnostics des modèles"])
OUT = dict(response_model_by_alias=True)
MAX_GLOBAL_TEST = 20


def test_out(t: ModelTest) -> dict:
    return {"model": t.model_slug, "category": t.category, "provider": t.provider_slug, "task": t.task, "ok": t.ok,
            "duration_ms": t.duration_ms, "prompt_tokens": t.prompt_tokens, "completion_tokens": t.completion_tokens,
            "output_excerpt": t.output_excerpt, "error_code": t.error_code, "error_message": t.error_message,
            "created_at": t.created_at}


@router.get("/diagnostics", response_model=list[DiagnosticOut], **OUT)
def diagnostics(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    return [{**d, "last_test": test_out(d["last_test"]) if d["last_test"] else None} for d in svc.diagnostics(db)]


@router.post("/models/{slug}/test", response_model=ModelTestOut, **OUT)
async def test_model(slug: str, admin: User = Depends(require_admin), db: Session = Depends(get_db),
                     engines: Callable = Depends(get_engine_factory)):
    """Test d'inférence réel (non facturé au client). Le résultat, succès ou échec, est enregistré."""
    model = db.scalar(select(Model).where(Model.slug == slug))
    if model is None:
        raise NotFoundError("Modèle introuvable.")
    row = await svc.run_model_test(db, model, engines, admin.id)
    audit_service.record(db, "model.lab_test", actor_id=admin.id, target_type="model", target_id=slug, details={"ok": row.ok})
    db.commit()
    return test_out(row)


@router.get("/models/{slug}/tests", response_model=list[ModelTestOut], **OUT)
def model_tests(slug: str, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(ModelTest).where(ModelTest.model_slug == slug).order_by(ModelTest.created_at.desc()).limit(30))
    return [test_out(t) for t in rows]


@router.post("/test-all", response_model=TestAllStatus, status_code=202, **OUT)
async def test_all(background: BackgroundTasks, admin: User = Depends(require_admin), db: Session = Depends(get_db),
                   engines: Callable = Depends(get_engine_factory), maker: sessionmaker = Depends(get_session_maker)):
    """Teste les modèles « available » (20 au plus, 2 requêtes simultanées au maximum pour ménager les quotas)."""
    if svc.RUN["running"]:
        raise AppError("Un test global est déjà en cours.", code="test_already_running", status_code=409)
    slugs = list(db.scalars(select(Model.slug).where(Model.status == "available").order_by(Model.slug).limit(MAX_GLOBAL_TEST)))
    if not slugs:
        raise AppError("Aucun modèle disponible à tester.", code="nothing_to_test")
    svc.RUN.update(running=True, done=0, total=len(slugs))
    audit_service.record(db, "model.lab_test_all", actor_id=admin.id, details={"count": len(slugs)})
    db.commit()
    background.add_task(svc.run_all, maker, engines, admin.id, slugs, 2)
    return svc.RUN


@router.get("/test-all/status", response_model=TestAllStatus, **OUT)
def test_all_status(_: User = Depends(require_admin)):
    return svc.RUN
