"""Routes images/vidéos de l'API publique : architecture uniquement, AUCUNE génération simulée.

Tant qu'aucun moteur d'image/vidéo (ComfyUI, Diffusers…) n'est intégré, un modèle de ces catégories ne peut
jamais être « available » : ces routes répondent donc 404 (modèle inconnu) ou 503 (modèle indisponible),
et 501 si un moteur est référencé sans adaptateur. Rien n'est facturé, rien n'est généré.
"""
from collections.abc import Callable

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.dependencies import get_engine_factory, require_inference_key
from app.core.exceptions import AppError
from app.database.session import get_db
from app.engines.base import EngineNotIntegratedError
from app.services.model_router import resolve

router = APIRouter(prefix="/v1", tags=["API publique : image et vidéo (non intégrées)"])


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
    resolution: str = Field(default="720p", max_length=16)


@router.post("/images/generations")
def generate_images(body: ImageRequest, db: Session = Depends(get_db), _principal=Depends(require_inference_key),
                    engines: Callable = Depends(get_engine_factory)):
    resolve(db, body.model, {"image"}, engines)
    raise EngineNotIntegratedError("Aucun moteur d'image n'est intégré.")


@router.post("/videos/generations")
def generate_video(body: VideoRequest, db: Session = Depends(get_db), _principal=Depends(require_inference_key),
                   engines: Callable = Depends(get_engine_factory)):
    resolve(db, body.model, {"video"}, engines)
    raise EngineNotIntegratedError("Aucun moteur vidéo n'est intégré.")


@router.get("/videos/{job_id}")
def get_video_job(job_id: str, _principal=Depends(require_inference_key)):
    # Aucune tâche asynchrone ne peut exister tant qu'aucun moteur vidéo n'est intégré.
    raise AppError("Tâche introuvable.", code="job_not_found", status_code=404)
