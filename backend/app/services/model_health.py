"""Vérifie qu'un modèle est réellement opérationnel sur son moteur, puis met à jour son statut.
Un modèle n'est « available » que si : moteur joignable, modèle installé côté moteur, et une génération
minimale réussit."""
from collections import deque
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.database.models import Model, User
from app.database.models.model_registry import ModelStatus
from app.engines.base import ChatMessage, EngineError, GenerationParams, InferenceEngine
from app.services import audit_service
from app.services.model_registry import TRANSITIONS, transition
from app.services.model_router import engine_model_name

# États gérés par le Model Manager (opérations en cours) ou décidés par l'admin : on n'y touche pas.
_UNTOUCHED = {ModelStatus.VERIFYING, ModelStatus.DOWNLOADING, ModelStatus.DEPLOYING, ModelStatus.STOPPED}


@dataclass
class HealthReport:
    reachable: bool
    installed: bool
    operational: bool
    status: str
    detail: str


async def probe(model: Model, engine: InferenceEngine) -> tuple[bool, bool, bool, str]:
    """(joignable, installé, opérationnel, détail) — appels réseau uniquement, aucune écriture."""
    if not await engine.is_available():
        return False, False, False, "Moteur injoignable."
    tag = engine_model_name(model)
    try:
        names = {m.name for m in await engine.list_models()}
    except EngineError as exc:
        return False, False, False, str(exc)
    installed = tag in names or (":" not in tag and f"{tag}:latest" in names)
    if not installed:
        return True, False, False, f"Le modèle « {tag} » n'est pas installé sur le moteur."
    try:
        await engine.chat(tag, [ChatMessage("user", "ping")], GenerationParams(temperature=0, max_tokens=1))
    except EngineError as exc:
        return True, True, False, f"Le modèle est installé mais la génération a échoué : {exc}"
    return True, True, True, "Modèle opérationnel."


def _path(current: ModelStatus, target: ModelStatus) -> list[ModelStatus]:
    queue, seen = deque([(current, [])]), {current}
    while queue:
        state, path = queue.popleft()
        if state == target:
            return path
        for nxt in TRANSITIONS[state]:
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, path + [nxt]))
    return []


def apply(db: Session, actor: User, model: Model, reachable: bool, installed: bool, operational: bool,
          detail: str) -> HealthReport:
    current = ModelStatus(model.status)
    if current not in _UNTOUCHED:
        if operational and current != ModelStatus.AVAILABLE:
            for step in _path(current, ModelStatus.AVAILABLE):
                transition(db, model, step)
        elif not operational and current == ModelStatus.AVAILABLE:
            transition(db, model, ModelStatus.FAILED)
    audit_service.record(db, "model.health_check", actor_id=actor.id, target_type="model", target_id=model.slug,
                         details={"operational": operational, "status": model.status})
    db.commit()
    return HealthReport(reachable, installed, operational, model.status, detail)
