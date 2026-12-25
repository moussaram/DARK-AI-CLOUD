"""Choisit le moteur et le nom de modèle à utiliser pour un identifiant public."""
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, ServiceUnavailableError
from app.database.models import Model
from app.database.models.model_registry import ModelStatus, SourceProvider
from app.engines.base import InferenceEngine
from app.services import provider_service


@dataclass(frozen=True)
class ResolvedModel:
    model: Model
    engine: InferenceEngine
    engine_model: str
    provider_slug: str | None = None  # None : moteur par défaut du backend


def engine_model_name(model: Model) -> str:
    """Nom du modèle côté moteur : le tag Ollama de la source, sinon l'identifiant technique."""
    if model.engine_key == "ollama" and model.source_provider == SourceProvider.OLLAMA.value and model.source_repo:
        return model.source_repo
    return model.slug


def resolve(db: Session, slug: str, categories: set[str], engine_factory: Callable[[str], InferenceEngine],
            provider_builder: Callable | None = None) -> ResolvedModel:
    model = db.scalar(select(Model).where(Model.slug == slug, Model.is_public.is_(True)))
    if model is None:
        raise AppError(f"Le modèle « {slug} » n'existe pas.", code="model_not_found", status_code=404)
    if model.category not in categories:
        raise AppError(f"Le modèle « {slug} » ne prend pas en charge cette route.", code="model_category_mismatch")
    if model.status != ModelStatus.AVAILABLE.value:
        raise ServiceUnavailableError(f"Le modèle « {slug} » n'est pas disponible actuellement.", code="model_unavailable")
    chosen = provider_service.select_provider(db, model)  # Inference Router
    if chosen is None:  # aucun fournisseur associé : chemin historique (moteur Ollama configuré par l'environnement)
        return ResolvedModel(model=model, engine=engine_factory(model.engine_key), engine_model=engine_model_name(model))
    provider, link = chosen
    engine = provider_service.TrackedEngine((provider_builder or provider_service.build_engine)(provider), provider.slug)
    return ResolvedModel(model=model, engine=engine, engine_model=link.remote_name or engine_model_name(model),
                         provider_slug=provider.slug)
