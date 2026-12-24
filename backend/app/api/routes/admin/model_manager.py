from collections.abc import Callable

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session, sessionmaker

from app.api.dependencies import get_engine_factory, get_runner, get_session_maker, require_admin
from app.database.models import User
from app.database.session import get_db
from app.schemas.manager import ActionResultOut, CheckOut, ManagedModelOut, ManagerAction
from app.services import model_manager as mgr
from app.services.hf_client import HuggingFaceClient, get_hf_client
from app.services.model_registry import get_model
from app.workers.runner import Runner

router = APIRouter(prefix="/api/v1/admin/model-manager", tags=["admin : model manager"])


@router.get("", response_model=list[ManagedModelOut], response_model_by_alias=True)
def list_managed(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    return mgr.list_managed(db)


@router.get("/{slug}/logs")
def model_logs(slug: str, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    return mgr.logs(db, get_model(db, slug))


@router.get("/{slug}/resources")
async def model_resources(slug: str, _: User = Depends(require_admin), db: Session = Depends(get_db),
                          engines: Callable = Depends(get_engine_factory)):
    return await mgr.resources(get_model(db, slug), engines)


@router.post("/{slug}/{action}", response_model=ActionResultOut, response_model_by_alias=True)
async def run_action(slug: str, action: ManagerAction, response: Response, admin: User = Depends(require_admin),
                     db: Session = Depends(get_db), engines: Callable = Depends(get_engine_factory),
                     runner: Runner = Depends(get_runner), maker: sessionmaker = Depends(get_session_maker),
                     hf: HuggingFaceClient = Depends(get_hf_client)):
    """Actions prédéfinies uniquement (liste blanche) : aucune commande arbitraire n'est exécutable."""
    model = get_model(db, slug)
    checks = job_id = None
    message = ""

    if action == "verify":
        checks = [CheckOut(name=c.name, status=c.status, detail=c.detail) for c in await mgr.verify(db, admin, model, engines, hf)]
        message = "Vérification terminée."
    elif action == "download":
        job = await mgr.start_download(db, admin, model, engines, runner, maker, hf)
        job_id, message = job.id, "Téléchargement lancé."
        response.status_code = 202
    elif action == "restart":
        report = await mgr.restart(db, admin, model, engines)
        message = report.detail
    elif action == "test":
        result = await mgr.test_inference(db, admin, model, engines)
        message = "Test d'inférence réussi." if result["ok"] else f"Test d'inférence échoué : {result['error']}"
    elif action == "cancel":
        mgr.cancel(db, admin, model, runner)
        message = "Annulation demandée."
    elif action == "deploy":
        report = await mgr.deploy(db, admin, model, engines)
        message = report.detail
    elif action == "stop":
        await mgr.stop(db, admin, model, engines)
        message = "Modèle arrêté."
    elif action == "delete":
        await mgr.delete(db, admin, model, engines)
        return ActionResultOut(model=None, message="Modèle et fichiers supprimés.")

    db.expire_all()  # les tâches de fond utilisent leurs propres sessions
    return ActionResultOut(model=mgr.to_managed(db, get_model(db, slug)), checks=checks, job_id=job_id, message=message)
