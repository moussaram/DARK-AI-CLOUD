"""Fournisseurs d'inférence : CRUD, construction du connecteur, test de connexion, sélection (Inference Router)."""
import logging
import os
from datetime import timedelta

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, NotFoundError, ServiceUnavailableError
from app.core.time import utcnow
from app.database.models import InferenceProvider, Model, ProviderModel
from app.engines.base import EngineError, EngineNotIntegratedError, InferenceEngine, ProviderQuotaExceededError
from app.engines.code.ollama import OllamaEngine
from app.engines.gradio_space import GradioSpaceEngine
from app.services import provider_rules as rules

logger = logging.getLogger(__name__)
QUOTA_COOLDOWN = timedelta(hours=1)  # évite de rappeler un fournisseur dont le quota gratuit est épuisé
MAX_ERRORS = 20


def get(db: Session, slug: str) -> InferenceProvider:
    p = db.scalar(select(InferenceProvider).where(InferenceProvider.slug == slug))
    if p is None:
        raise NotFoundError("Fournisseur introuvable.")
    return p


def token_of(p: InferenceProvider) -> str | None:
    return os.environ.get(p.secret_env) if p.secret_env else None


def build_engine(p: InferenceProvider) -> InferenceEngine:
    """Connecteur réel du fournisseur ; erreur explicite pour tout ce qui n'est pas connectable."""
    spec = rules.KINDS.get(p.kind)
    if spec is None or not spec.routable:
        raise EngineNotIntegratedError("Ce type de fournisseur ne peut pas servir de requêtes clients.")
    if p.kind == "ollama":
        return OllamaEngine(p.base_url, auth_token=token_of(p))
    return GradioSpaceEngine(p.base_url, p.config, token=token_of(p))


def note_error(db: Session, p: InferenceProvider, message: str, *, quota: bool = False) -> None:
    p.last_error = message
    p.errors = ([{"at": utcnow().isoformat(), "message": message}] + list(p.errors or []))[:MAX_ERRORS]
    if quota:
        p.last_status = "quota_exhausted"
        p.suspended_until = utcnow() + QUOTA_COOLDOWN
    elif p.last_status == "online":
        p.last_status = "error"


def create(db: Session, *, slug: str, name: str, kind: str, base_url: str | None, secret_env: str | None,
           config: dict | None, hardware: dict | None) -> InferenceProvider:
    if kind not in rules.KINDS:
        raise AppError("Type de fournisseur inconnu.", code="invalid_provider")
    try:
        slug = rules.validate_slug(slug)
        url = rules.validate_base_url(kind, base_url)
        env = rules.validate_secret_env(secret_env)
        cfg = rules.validate_gradio_config(config) if kind == "zerogpu" else {}
    except ValueError as exc:
        raise AppError(str(exc), code="invalid_provider") from exc
    if db.scalar(select(InferenceProvider.id).where(InferenceProvider.slug == slug)):
        raise AppError("Cet identifiant de fournisseur existe déjà.", code="provider_exists", status_code=409)
    declared = {k: v for k, v in rules.hardware_view(hardware).items() if v is not None}
    status = "manual" if kind == "colab_manual" else "unknown"
    p = InferenceProvider(slug=slug, name=name.strip()[:120], kind=kind, base_url=url, secret_env=env, config=cfg,
                          hardware=declared, enabled=False, last_status=status, resources={}, errors=[])
    db.add(p)
    return p


async def probe(db: Session, p: InferenceProvider, engine: InferenceEngine | None = None) -> dict:
    """Test de connexion RÉEL. Les ressources enregistrées sont uniquement ce que le fournisseur a renvoyé."""
    p.last_checked_at = utcnow()
    spec = rules.KINDS[p.kind]
    if not spec.routable:
        p.last_status = "manual"
        return {"status": "manual", "detail": "Fournisseur manuel : aucune connexion possible."}
    if p.suspended_until and p.suspended_until > utcnow() and p.last_status == "quota_exhausted":
        return {"status": "quota_exhausted", "detail": "Quota épuisé : nouvel essai possible après le délai de suspension."}
    engine = engine or build_engine(p)
    resources: dict = {}
    try:
        if not await engine.is_available():
            p.last_status = "offline"
            note_error(db, p, "Serveur injoignable.")
            p.last_status = "offline"
            return {"status": "offline", "detail": "Serveur injoignable."}
        if p.kind == "ollama":
            resources["installedModels"] = [m.name for m in await engine.list_models()]
            running = await engine.running()
            resources["loadedModels"] = [m.get("name") for m in running]
        else:
            resources["endpoints"] = await engine.endpoints()
            resources.update(await _space_runtime(p))
    except ProviderQuotaExceededError as exc:
        note_error(db, p, str(exc), quota=True)
        return {"status": "quota_exhausted", "detail": str(exc)}
    except (EngineError, httpx.HTTPError) as exc:
        note_error(db, p, f"Test échoué : {exc}")
        p.last_status = "error"
        return {"status": "error", "detail": p.last_error}
    p.resources = resources
    p.last_status, p.last_error = "online", None
    return {"status": "online", "detail": "Connexion réussie.", "resources": resources}


async def _space_runtime(p: InferenceProvider) -> dict:
    """État du Space via l'API Hub (stage, matériel). Valeurs absentes = non documentées."""
    space_id = (p.config or {}).get("space_id")
    if not space_id:
        return {}
    headers = {"Authorization": f"Bearer {token_of(p)}"} if token_of(p) else {}
    async with httpx.AsyncClient(timeout=10.0, headers=headers) as c:
        r = await c.get(f"https://huggingface.co/api/spaces/{space_id}/runtime")
    if r.status_code != 200:
        return {}
    data = r.json()
    return {"spaceStage": data.get("stage"), "spaceHardware": (data.get("hardware") or {}).get("current")}


def is_usable(p: InferenceProvider, now) -> bool:
    return bool(p.enabled and rules.KINDS[p.kind].routable and p.last_status == "online"
                and not (p.suspended_until and p.suspended_until > now))


def usable_providers(db: Session, model: Model) -> tuple[bool, list[tuple[InferenceProvider, ProviderModel]]]:
    """(le modèle a-t-il des associations, fournisseurs utilisables triés par priorité)."""
    rows = db.execute(select(InferenceProvider, ProviderModel).join(ProviderModel, ProviderModel.provider_id == InferenceProvider.id)
                      .where(ProviderModel.model_id == model.id).order_by(ProviderModel.priority)).all()
    now = utcnow()
    ok = [(p, pm) for p, pm in rows if is_usable(p, now)]
    return bool(rows), ok


def select_provider(db: Session, model: Model) -> tuple[InferenceProvider, ProviderModel] | None:
    """Inference Router : None si le modèle n'est lié à aucun fournisseur (chemin historique : Ollama global).
    Si des fournisseurs sont associés mais qu'aucun n'est utilisable : erreur claire, jamais de substitution."""
    linked, ok = usable_providers(db, model)
    if not linked:
        return None
    if not ok:
        raise ServiceUnavailableError(f"Aucun fournisseur d'inférence disponible pour « {model.slug} ».",
                                      code="no_provider_available")
    return ok[0]


def _record_error(slug: str, exc: Exception) -> None:
    """Enregistre l'échec d'un appel client (session dédiée : la requête HTTP est déjà en cours)."""
    from app.database.session import get_session_factory

    try:
        with get_session_factory()() as db:
            p = db.scalar(select(InferenceProvider).where(InferenceProvider.slug == slug))
            if p is not None:
                note_error(db, p, str(exc)[:300], quota=isinstance(exc, ProviderQuotaExceededError))
                db.commit()
    except Exception:  # noqa: BLE001 - le suivi ne doit jamais masquer l'erreur d'origine
        logger.exception("provider error tracking failed")


class TrackedEngine(InferenceEngine):
    """Délègue au connecteur et mémorise les erreurs (et la suspension en cas de quota épuisé)."""

    def __init__(self, inner: InferenceEngine, slug: str, recorder=_record_error):
        self.key, self._inner, self._slug, self._rec = inner.key, inner, slug, recorder

    async def is_available(self) -> bool:
        return await self._inner.is_available()

    async def list_models(self):
        return await self._inner.list_models()

    async def _guard(self, coro):
        try:
            return await coro
        except EngineError as exc:
            self._rec(self._slug, exc)
            raise

    async def chat(self, model, messages, params):
        return await self._guard(self._inner.chat(model, messages, params))

    async def complete(self, model, prompt, params):
        return await self._guard(self._inner.complete(model, prompt, params))

    async def _tracked_stream(self, stream):
        try:
            async for chunk in stream:
                yield chunk
        except EngineError as exc:
            self._rec(self._slug, exc)
            raise

    def chat_stream(self, model, messages, params):
        return self._tracked_stream(self._inner.chat_stream(model, messages, params))

    def complete_stream(self, model, prompt, params):
        return self._tracked_stream(self._inner.complete_stream(model, prompt, params))
