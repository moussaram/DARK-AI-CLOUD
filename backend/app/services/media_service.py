"""Tâches asynchrones image/vidéo : création (réservation du forfait) → exécution en arrière-plan
(soumission, interrogation du moteur, écriture des fichiers) → règlement ou libération.

Rien n'est simulé : sans moteur intégré, aucun modèle image/vidéo ne peut être « available »."""
import asyncio
import logging
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.exceptions import AppError, NotFoundError, ServiceUnavailableError
from app.core.time import utcnow
from app.database.models import ApiKey, MediaJob, Model, User
from app.database.models.model_registry import ModelStatus
from app.engines.base import EngineError, MediaEngine, MediaParams
from app.services import billing_service as billing
from app.services import pricing_service
from app.services.model_router import engine_model_name

logger = logging.getLogger(__name__)

ALLOWED_EXT = {"png", "jpg", "jpeg", "webp", "mp4", "webm"}
CONTENT_TYPES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp",
                 "mp4": "video/mp4", "webm": "video/webm"}
POLL_INTERVAL_SECONDS = 2.0
JOB_TIMEOUT_SECONDS = 3600.0
ACTIVE = ("queued", "running")


@dataclass(frozen=True)
class MediaTarget:
    model: Model
    engine: MediaEngine
    engine_model: str


def resolve_media(db: Session, slug: str, category: str, factory: Callable[[str], MediaEngine]) -> MediaTarget:
    model = db.scalar(select(Model).where(Model.slug == slug, Model.is_public.is_(True)))
    if model is None:
        raise AppError(f"Le modèle « {slug} » n'existe pas.", code="model_not_found", status_code=404)
    if model.category != category:
        raise AppError(f"Le modèle « {slug} » ne prend pas en charge cette route.", code="model_category_mismatch")
    if model.status != ModelStatus.AVAILABLE.value:
        raise ServiceUnavailableError(f"Le modèle « {slug} » n'est pas disponible actuellement.", code="model_unavailable")
    return MediaTarget(model, factory(model.engine_key), engine_model_name(model))


def create_job(db: Session, *, user: User, key: ApiKey, target: MediaTarget, params: MediaParams, request_id: str,
               idempotency_key: str | None) -> tuple[MediaJob, int]:
    model = target.model
    cost = pricing_service.unit_price_micro(db, model) * (params.count if model.category == "image" else 1)
    gen = billing.begin_generation(db, user_id=user.id, api_key_id=key.id, model_id=model.id, model_slug=model.slug,
                                   category=model.category, request_id=request_id, is_stream=False,
                                   reserve_micro=cost, idempotency_key=idempotency_key)
    job = MediaJob(user_id=user.id, generation_id=gen.id, model_slug=model.slug, category=model.category)
    db.add(job)
    db.commit()
    return job, cost


def media_root() -> Path:
    return get_settings().storage_dir / "media"


def _finish(maker: sessionmaker[Session], job_id: uuid.UUID, status: str, error: str | None = None) -> None:
    with maker() as db:
        job = db.get(MediaJob, job_id)
        if job is None or job.status in ("completed", "failed", "cancelled"):
            return
        job.status, job.error_code, job.finished_at = status, error, utcnow()
        if status in ("failed", "cancelled"):
            billing.fail_generation(db, job.generation_id, error or status)
        db.commit()


async def run_job(maker: sessionmaker[Session], engine: MediaEngine, job_id: uuid.UUID, engine_model: str,
                  params: MediaParams, cost_micro: int, *, interval: float | None = None,
                  timeout: float | None = None) -> None:
    interval = POLL_INTERVAL_SECONDS if interval is None else interval
    deadline = time.monotonic() + (JOB_TIMEOUT_SECONDS if timeout is None else timeout)
    engine_job_id: str | None = None
    try:
        with maker() as db:
            job = db.get(MediaJob, job_id)
            if job is None or job.status != "queued":
                return
            job.status = "running"
            db.commit()
        engine_job_id = await engine.submit(engine_model, params)
        with maker() as db:
            db.get(MediaJob, job_id).engine_job_id = engine_job_id[:128]
            db.commit()
        while True:
            state = await engine.poll(engine_job_id)
            if state.state == "completed":
                break
            if state.state == "failed":
                _finish(maker, job_id, "failed", "engine_error")
                return
            with maker() as db:
                job = db.get(MediaJob, job_id)
                if job.status == "cancelled":  # annulée entre-temps par l'utilisateur
                    await engine.cancel(engine_job_id)
                    return
                job.progress = max(0, min(99, state.progress))
                db.commit()
            if time.monotonic() > deadline:
                await engine.cancel(engine_job_id)
                _finish(maker, job_id, "failed", "timeout")
                return
            await asyncio.sleep(interval)

        files = [(ext.lower().lstrip("."), data) for ext, data in state.files if ext.lower().lstrip(".") in ALLOWED_EXT]
        if params.duration_seconds is None:  # image : jamais plus de fichiers que demandé (et donc facturé)
            files = files[: params.count]
        if not files:
            _finish(maker, job_id, "failed", "empty_result")
            return
        folder = media_root() / str(job_id)
        folder.mkdir(parents=True, exist_ok=True)
        names = []
        for index, (ext, data) in enumerate(files):
            name = f"{index}.{ext}"
            (folder / name).write_bytes(data)
            names.append(name)
        with maker() as db:
            job = db.get(MediaJob, job_id)
            if job.status == "cancelled":
                return
            if billing.settle_generation_flat(db, job.generation_id, cost_micro=cost_micro) is None:
                return  # réservation déjà libérée (échec/annulation concurrente) : rien n'est livré ni débité
            job.status, job.progress, job.files, job.finished_at = "completed", 100, names, utcnow()
            db.commit()
    except asyncio.CancelledError:
        _finish(maker, job_id, "cancelled", "cancelled")
        if engine_job_id:
            await engine.cancel(engine_job_id)
        raise
    except EngineError as exc:
        _finish(maker, job_id, "failed", exc.code)
    except Exception:  # noqa: BLE001
        logger.exception("Tâche média en erreur")
        _finish(maker, job_id, "failed", "internal_error")


def get_job(db: Session, user: User, job_id: uuid.UUID, category: str | None = None) -> MediaJob:
    job = db.get(MediaJob, job_id)
    if job is None or job.user_id != user.id or (category and job.category != category):
        raise NotFoundError("Tâche introuvable.", code="job_not_found")
    return job


def cancel_job(db: Session, maker: sessionmaker[Session], user: User, job_id: uuid.UUID, runner) -> MediaJob:
    job = get_job(db, user, job_id)
    if job.status not in ACTIVE:
        raise AppError("Cette tâche est déjà terminée.", code="job_not_cancellable", status_code=409)
    _finish(maker, job.id, "cancelled", "cancelled")
    runner.cancel(job.id)
    db.refresh(job)
    return job


def recover_interrupted(db: Session) -> int:
    """Au démarrage : les tâches actives n'ont plus de processus qui les suit → échec et libération."""
    jobs = list(db.scalars(select(MediaJob).where(MediaJob.status.in_(ACTIVE))))
    for job in jobs:
        job.status, job.error_code, job.finished_at = "failed", "interrupted", utcnow()
        billing.fail_generation(db, job.generation_id, "interrupted")
    db.commit()
    return len(jobs)
