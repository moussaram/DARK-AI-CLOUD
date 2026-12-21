from collections.abc import Callable

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_engine_factory, require_admin
from app.database.models import User
from app.database.session import get_db
from app.engines.base import EngineNotIntegratedError
from app.engines.registry import ENGINE_SPECS
from app.schemas.infra import EngineStatusOut, HealthReportOut, InstalledModelOut
from app.services import model_health, model_registry

router = APIRouter(prefix="/api/v1/admin", tags=["admin : infrastructure"])


@router.get("/infrastructure/engines", response_model=list[EngineStatusOut], response_model_by_alias=True)
async def engines_status(_: User = Depends(require_admin), engines: Callable = Depends(get_engine_factory)):
    """État réel de chaque moteur. Les métriques CPU/GPU/mémoire ne sont pas encore collectées."""
    out = []
    for spec in ENGINE_SPECS.values():
        try:
            engine = engines(spec.key)
        except EngineNotIntegratedError:
            out.append(EngineStatusOut(key=spec.key, name=spec.name, integrated=False, status="not_integrated",
                                       detail="Adaptateur non intégré."))
            continue
        online = await engine.is_available()
        out.append(EngineStatusOut(key=spec.key, name=spec.name, integrated=True,
                                   status="online" if online else "offline",
                                   detail="Joignable." if online else "Injoignable."))
    return out


@router.get("/engines/{key}/installed", response_model=list[InstalledModelOut], response_model_by_alias=True)
async def installed_models(key: str, _: User = Depends(require_admin), engines: Callable = Depends(get_engine_factory)):
    """Modèles réellement présents sur le moteur (détection des modèles locaux)."""
    return [InstalledModelOut(name=m.name, size_bytes=m.size_bytes) for m in await engines(key).list_models()]


@router.post("/models/{slug}/check-health", response_model=HealthReportOut, response_model_by_alias=True)
async def check_health(slug: str, admin: User = Depends(require_admin), db: Session = Depends(get_db),
                       engines: Callable = Depends(get_engine_factory)):
    """Teste réellement le modèle (moteur joignable, modèle installé, génération minimale) et met à jour
    son statut : « available » seulement si tout fonctionne ; un modèle disponible qui échoue passe « failed »."""
    model = model_registry.get_model(db, slug)
    engine = engines(model.engine_key)
    reachable, installed, operational, detail = await model_health.probe(model, engine)
    return model_health.apply(db, admin, model, reachable, installed, operational, detail)


@router.post("/billing/release-stale")
def release_stale(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Libère les réservations de générations abandonnées (> 30 min). À appeler aussi depuis un cron."""
    from app.services import billing_service

    return {"released": billing_service.release_stale_generations(db)}
