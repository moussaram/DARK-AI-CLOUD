"""API publique image/vidéo : tâches asynchrones. Aucune génération simulée.

POST → 202 + job_id ; GET /v1/jobs/{id} pour suivre ; GET /v1/jobs/{id}/files/{n} pour récupérer le résultat.
Tant qu'aucun moteur n'est intégré, un modèle image/vidéo ne peut pas être « available » : 404 (inconnu),
503 (indisponible) ou 501 (moteur non intégré). Rien n'est facturé dans ces cas."""
import uuid
from collections.abc import Callable

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session, sessionmaker

from app.api.dependencies import (get_current_user, get_media_engine_factory, get_runner, get_session_maker,
                                  require_inference_key)
from app.core.config import get_settings
from app.core.rate_limit import RateLimitBackend, enforce, get_rate_limit_backend
from app.core.exceptions import NotFoundError
from app.database.models import MediaJob, User
from app.database.session import get_db
from app.engines.base import MediaParams
from app.services import media_service as svc

IdemHeader = Header(default=None, alias="Idempotency-Key", min_length=8, max_length=64)


class ImageRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    model: str = Field(min_length=1, max_length=64)
    prompt: str = Field(min_length=1, max_length=4000)
    size: str = Field(default="1024x1024", pattern=r"^\d{2,4}x\d{2,4}$")
    n: int = Field(default=1, ge=1, le=4)


class VideoRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    model: str = Field(min_length=1, max_length=64)
    prompt: str = Field(min_length=1, max_length=4000)
    duration_seconds: int = Field(default=5, ge=1, le=30)
    resolution: str = Field(default="720p", pattern=r"^\d{3,4}p$")


def _out(job: MediaJob, base: str) -> dict:
    return {
        "id": str(job.id), "job_id": str(job.id), "object": "media.job", "model": job.model_slug,
        "category": job.category, "status": job.status, "progress": job.progress, "error": job.error_code,
        "files": [f"{base}/jobs/{job.id}/files/{i}" for i in range(len(job.files or []))],
        # Compatibilité frontend : URL du premier fichier une fois la tâche terminée.
        "url": f"{base}/jobs/{job.id}/files/0" if job.status == "completed" and job.files else None,
    }


def session_principal(user: User = Depends(get_current_user),
                      backend: RateLimitBackend = Depends(get_rate_limit_backend)):
    """Dashboard : authentification par session (cookie), sans clé API (api_key_id = NULL)."""
    enforce(backend, f"playground:{user.id}", get_settings().api_default_rate_limit_per_minute, 60)
    return None, user


def build_router(prefix: str, principal_dep, base: str, tags: list[str]) -> APIRouter:
    router = APIRouter(prefix=prefix, tags=tags)

    async def start(body, category: str, params: MediaParams, request: Request, db: Session, principal,
                    factory: Callable, maker: sessionmaker, runner, idem: str | None):
        user, key = principal[1], principal[0]
        target = svc.resolve_media(db, body.model, category, factory)
        job, cost = svc.create_job(db, user=user, key=key, target=target, params=params,
                                   request_id=request.state.request_id, idempotency_key=idem)
        work = lambda: svc.run_job(maker, target.engine, job.id, target.engine_model, params, cost)  # noqa: E731
        await runner.submit(job.id, work)
        db.refresh(job)
        return JSONResponse(_out(job, base), status_code=202)

    @router.post("/images/generations", status_code=202)
    async def generate_images(body: ImageRequest, request: Request, db: Session = Depends(get_db),
                              principal=Depends(principal_dep), factory: Callable = Depends(get_media_engine_factory),
                              maker: sessionmaker = Depends(get_session_maker), runner=Depends(get_runner),
                              idempotency_key: str | None = IdemHeader):
        params = MediaParams(prompt=body.prompt, count=body.n, size=body.size)
        return await start(body, "image", params, request, db, principal, factory, maker, runner, idempotency_key)

    @router.post("/videos/generations", status_code=202)
    async def generate_video(body: VideoRequest, request: Request, db: Session = Depends(get_db),
                             principal=Depends(principal_dep), factory: Callable = Depends(get_media_engine_factory),
                             maker: sessionmaker = Depends(get_session_maker), runner=Depends(get_runner),
                             idempotency_key: str | None = IdemHeader):
        params = MediaParams(prompt=body.prompt, duration_seconds=body.duration_seconds, resolution=body.resolution)
        return await start(body, "video", params, request, db, principal, factory, maker, runner, idempotency_key)

    @router.get("/jobs/{job_id}")
    def get_job(job_id: uuid.UUID, db: Session = Depends(get_db), principal=Depends(principal_dep)):
        return _out(svc.get_job(db, principal[1], job_id), base)

    @router.get("/videos/{job_id}")
    def get_video_job(job_id: uuid.UUID, db: Session = Depends(get_db), principal=Depends(principal_dep)):
        return _out(svc.get_job(db, principal[1], job_id, "video"), base)

    @router.delete("/jobs/{job_id}")
    def cancel_job(job_id: uuid.UUID, db: Session = Depends(get_db), principal=Depends(principal_dep),
                   maker: sessionmaker = Depends(get_session_maker), runner=Depends(get_runner)):
        return _out(svc.cancel_job(db, maker, principal[1], job_id, runner), base)

    @router.get("/jobs/{job_id}/files/{index}")
    def download(job_id: uuid.UUID, index: int, db: Session = Depends(get_db), principal=Depends(principal_dep)):
        job = svc.get_job(db, principal[1], job_id)
        if job.status != "completed" or not 0 <= index < len(job.files or []):
            raise NotFoundError("Fichier introuvable.", code="file_not_found")
        name = job.files[index]  # nom généré par le serveur (« 0.png ») : jamais fourni par le client
        path = svc.media_root() / str(job.id) / name
        if not path.is_file():
            raise NotFoundError("Fichier introuvable.", code="file_not_found")
        return FileResponse(path, media_type=svc.CONTENT_TYPES.get(name.rsplit(".", 1)[-1], "application/octet-stream"))

    return router


router = build_router("/v1", require_inference_key, "/v1", ["API publique : image et vidéo"])
playground_router = build_router("/api/v1/playground", session_principal, "/api/v1/playground",
                                 ["playground : image et vidéo"])
