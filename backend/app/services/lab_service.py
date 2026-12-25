"""Laboratoire : conversations privées, envoi de messages au VRAI routeur d'inférence, tests de modèles, diagnostics.

Aucun routeur supplémentaire : on réutilise `model_router.resolve` (Inference Router + fournisseurs), la facturation
`inference_service` et la passerelle `chat._handle`. Aucune réponse n'est jamais fabriquée."""
import asyncio
import json
import logging
import os
import time
import uuid
from collections.abc import Callable

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.exceptions import AppError, NotFoundError
from app.core.time import utcnow
from app.database.models import (Generation, InferenceProvider, LabConversation, LabMessage, Model, ModelTest,
                                 PricingRule, ProviderModel, User)
from app.database.models.model_registry import ModelStatus
from app.engines.base import ChatMessage, EngineError, GenerationParams
from app.services import lab_rules as rules
from app.services import pricing_service, provider_service
from app.services.model_router import ResolvedModel, resolve

logger = logging.getLogger(__name__)
TEST_TIMEOUT_S = 90


# ---------- conversations (toujours filtrées par propriétaire) ----------

def get_conversation(db: Session, user: User, conversation_id: str) -> LabConversation:
    try:
        cid = uuid.UUID(conversation_id)
    except ValueError:
        raise NotFoundError("Conversation introuvable.") from None
    conv = db.scalar(select(LabConversation).where(LabConversation.id == cid, LabConversation.user_id == user.id))
    if conv is None:  # inexistante OU appartenant à quelqu'un d'autre : même réponse
        raise NotFoundError("Conversation introuvable.")
    return conv


def create_conversation(db: Session, user: User, model_slug: str) -> LabConversation:
    count = db.scalar(select(func.count()).select_from(LabConversation).where(LabConversation.user_id == user.id)) or 0
    if count >= rules.MAX_CONVERSATIONS_PER_USER:
        raise AppError("Limite de conversations atteinte : supprimez-en avant d'en créer une nouvelle.",
                       code="conversation_limit", status_code=429)
    model = db.scalar(select(Model).where(Model.slug == model_slug, Model.is_public.is_(True)))
    if model is None:
        raise NotFoundError("Ce modèle n'existe pas ou n'est pas publié.")
    if model.category not in rules.CHAT_CATEGORIES:
        raise AppError("Ce modèle se teste en mode génération (image/vidéo), pas en conversation.", code="task_incompatible")
    conv = LabConversation(user_id=user.id, model_slug=model_slug, updated_at=utcnow())
    db.add(conv)
    db.flush()
    return conv


def messages_of(db: Session, conv: LabConversation) -> list[LabMessage]:
    return list(db.scalars(select(LabMessage).where(LabMessage.conversation_id == conv.id).order_by(LabMessage.created_at)))


# ---------- catalogue du laboratoire ----------

def latest_tests(db: Session) -> dict[str, ModelTest]:
    last = select(ModelTest.model_slug.label("s"), func.max(ModelTest.created_at).label("m")).group_by(ModelTest.model_slug).subquery()
    rows = db.scalars(select(ModelTest).join(last, and_(ModelTest.model_slug == last.c.s, ModelTest.created_at == last.c.m)))
    return {t.model_slug: t for t in rows}


def _links(db: Session) -> dict[uuid.UUID, list[tuple[InferenceProvider, ProviderModel]]]:
    out: dict = {}
    for p, pm in db.execute(select(InferenceProvider, ProviderModel).join(ProviderModel, ProviderModel.provider_id == InferenceProvider.id)
                            .order_by(ProviderModel.priority)):
        out.setdefault(pm.model_id, []).append((p, pm))
    return out


def lab_models(db: Session) -> list[dict]:
    """Modèles publiés avec leur disponibilité RÉELLE (statut + fournisseur utilisable), jamais de donnée de démonstration."""
    models = db.scalars(select(Model).where(Model.is_public.is_(True)).order_by(Model.category, Model.name)).all()
    links, tests = _links(db), latest_tests(db)
    rules_by_model = {r.model_id: r for r in db.scalars(select(PricingRule))}
    now = utcnow()
    out = []
    for m in models:
        linked = links.get(m.id, [])
        usable = [(p, pm) for p, pm in linked if provider_service.is_usable(p, now)]
        reason, provider = None, None
        if m.status != ModelStatus.AVAILABLE.value:
            reason = f"Modèle non disponible (statut : {m.status})."
        elif linked and not usable:
            reason = "Aucun fournisseur d'inférence disponible pour ce modèle."
        elif m.category not in rules.CHAT_CATEGORIES:
            reason = "Génération par tâche asynchrone : utilisez le mode image/vidéo."
        if usable:
            p = usable[0][0]
            provider = {"slug": p.slug, "name": p.name, "kind": p.kind}
        elif not linked:
            provider = {"slug": None, "name": "Moteur par défaut du backend (Ollama)", "kind": "ollama"}
        t = tests.get(m.slug)
        pr = rules_by_model.get(m.id)
        out.append({
            "id": m.slug, "name": m.name, "category": m.category, "description": m.description,
            "capabilities": list(m.capabilities or []), "status": m.status, "usable": reason is None,
            "unavailable_reason": reason, "provider": provider,
            "tasks": [{"key": t_.key, "label": t_.label, "needs_language": t_.needs_language} for t_ in rules.tasks_for(m.category)],
            "pricing": (lambda o: o.model_dump(by_alias=True, exclude_none=True) if o else None)(pricing_service.to_out(pr)),
            "last_test_ok": t.ok if t else None, "last_test_at": t.created_at if t else None,
        })
    return out


# ---------- envoi d'un message ----------

async def preflight(db: Session, model_slug: str, task_key: str, language: str | None, engines: Callable,
                    provider_builder: Callable | None = None) -> tuple[ResolvedModel, str]:
    """Modèle existant, publié, disponible, tâche compatible, fournisseur configuré ET joignable."""
    model = db.scalar(select(Model).where(Model.slug == model_slug, Model.is_public.is_(True)))
    if model is None:
        raise NotFoundError(f"Le modèle « {model_slug} » n'existe pas ou n'est pas publié.")
    try:
        task = rules.check_task(model.category, task_key)
        system = rules.system_prompt(task, language)
    except ValueError as exc:
        raise AppError(str(exc), code="task_incompatible") from exc
    target = resolve(db, model_slug, set(rules.CHAT_CATEGORIES), engines, provider_builder)  # 404 / 503 explicites
    try:
        reachable = await asyncio.wait_for(target.engine.is_available(), 10)
    except (TimeoutError, EngineError):
        reachable = False
    if not reachable:
        where = f"Le fournisseur « {target.provider_slug} »" if target.provider_slug else "Le moteur d'inférence"
        raise AppError(f"{where} est injoignable : le modèle ne peut pas répondre pour le moment.",
                       code="provider_unreachable", status_code=503)
    return target, system


def _error_fields(exc: Exception) -> tuple[str, str]:
    return getattr(exc, "code", "error"), getattr(exc, "message", None) or str(exc)[:500]


async def send_message(db: Session, user: User, conv: LabConversation, *, content: str, model_slug: str | None, task_key: str,
                       language: str | None, temperature: float, max_tokens: int | None, request, engines: Callable,
                       maker: sessionmaker, idem: str | None, provider_builder: Callable | None = None) -> LabMessage:
    from app.api.routes.chat import _handle  # import tardif : les routes dépendent déjà de ce module
    from app.schemas.openai import ChatCompletionRequest, Message

    slug = model_slug or conv.model_slug
    existing = messages_of(db, conv)
    if len(existing) >= rules.MAX_MESSAGES_PER_CONVERSATION:
        raise AppError("Conversation trop longue : créez une nouvelle conversation.", code="conversation_full", status_code=429)
    target, system = await preflight(db, slug, task_key, language, engines, provider_builder)

    history = [(m.role, m.content) for m in existing if m.status == "ok" and m.content]
    context = rules.build_context(history, content)
    messages = ([Message(role="system", content=system)] if system else []) + [Message(role=r, content=c) for r, c in context]
    body = ChatCompletionRequest(model=slug, messages=messages, temperature=temperature, max_tokens=max_tokens, stream=False)

    db.add(LabMessage(conversation_id=conv.id, role="user", content=content, task=task_key, model_slug=slug))
    if not existing:
        conv.title = rules.title_from(content)
    conv.model_slug, conv.updated_at = slug, utcnow()
    db.commit()

    started = time.perf_counter()
    try:
        response = await _handle(body, request, db, (None, user), engines, maker, idem, chat=True)
    except (AppError, EngineError) as exc:
        db.rollback()
        code, message = _error_fields(exc)
        with maker() as s:
            s.add(LabMessage(conversation_id=conv.id, role="assistant", content="", task=task_key, model_slug=slug,
                             provider_slug=target.provider_slug, status="error", error_code=code, error_message=message,
                             duration_ms=int((time.perf_counter() - started) * 1000)))
            s.commit()
        raise
    duration = int((time.perf_counter() - started) * 1000)
    data = json.loads(response.body)
    usage = data.get("usage") or {}
    gen = db.scalar(select(Generation).where(Generation.request_id == request.state.request_id, Generation.user_id == user.id))
    msg = LabMessage(conversation_id=conv.id, role="assistant", content=data["choices"][0]["message"]["content"], task=task_key,
                     model_slug=slug, provider_slug=target.provider_slug, status="ok", duration_ms=duration,
                     prompt_tokens=gen.prompt_tokens if gen else usage.get("prompt_tokens"),
                     completion_tokens=gen.completion_tokens if gen else usage.get("completion_tokens"),
                     usage_estimated=bool(gen.usage_estimated) if gen else False,
                     cost_micro=int(gen.cost_micro) if gen and gen.cost_micro is not None else None)
    db.add(msg)
    conv.updated_at = utcnow()
    db.commit()
    return msg


# ---------- tests d'inférence réels (administration) ----------

async def run_model_test(db: Session, model: Model, engines: Callable, actor_id: uuid.UUID | None,
                         provider_builder: Callable | None = None) -> ModelTest:
    """Appelle réellement le moteur avec un prompt minimal. Un échec avant l'appel est enregistré avec sa raison."""
    row = ModelTest(model_slug=model.slug, category=model.category, task="ping" if model.category != "code" else "code_function",
                    ok=False, created_by=actor_id)
    started = time.perf_counter()
    try:
        if model.category not in rules.CHAT_CATEGORIES:
            raise AppError("Aucun moteur image/vidéo n'est intégré : test d'inférence impossible.", code="engine_not_integrated")
        chosen = provider_service.select_provider(db, model)
        if chosen is None:
            engine, remote = engines(model.engine_key), None
            from app.services.model_router import engine_model_name
            remote = engine_model_name(model)
        else:
            provider, link = chosen
            row.provider_slug = provider.slug
            engine = (provider_builder or provider_service.build_engine)(provider)
            from app.services.model_router import engine_model_name
            remote = link.remote_name or engine_model_name(model)
        if not await asyncio.wait_for(engine.is_available(), 10):
            raise AppError("Serveur d'inférence injoignable.", code="provider_unreachable")
        started = time.perf_counter()
        result = await asyncio.wait_for(
            engine.chat(remote, [ChatMessage("user", rules.test_prompt(model.category))], GenerationParams(temperature=0, max_tokens=120)),
            TEST_TIMEOUT_S)
        row.duration_ms = int((time.perf_counter() - started) * 1000)
        if not result.content.strip():
            raise AppError("Le modèle a répondu sans contenu.", code="empty_output")
        row.ok, row.output_excerpt = True, result.content[:400]
        row.prompt_tokens, row.completion_tokens = result.usage.prompt_tokens, result.usage.completion_tokens
    except TimeoutError:
        row.error_code, row.error_message = "timeout", f"Aucune réponse en {TEST_TIMEOUT_S} s."
        row.duration_ms = int((time.perf_counter() - started) * 1000)
    except (AppError, EngineError) as exc:
        row.error_code, row.error_message = _error_fields(exc)
        row.duration_ms = row.duration_ms or int((time.perf_counter() - started) * 1000)
    db.add(row)
    db.commit()
    return row


RUN = {"running": False, "done": 0, "total": 0}


async def run_all(maker: sessionmaker, engines: Callable, actor_id, slugs: list[str], concurrency: int = 2) -> None:
    """Test global : concurrence plafonnée pour protéger les quotas des fournisseurs."""
    RUN.update(running=True, done=0, total=len(slugs))
    sem = asyncio.Semaphore(max(1, min(concurrency, 3)))

    async def one(slug: str) -> None:
        async with sem:
            try:
                with maker() as s:
                    model = s.scalar(select(Model).where(Model.slug == slug))
                    if model is not None:
                        await run_model_test(s, model, engines, actor_id)
            except Exception:  # noqa: BLE001 - un modèle en échec ne doit pas arrêter les autres
                logger.exception("model test crashed: %s", slug)
            finally:
                RUN["done"] += 1

    try:
        await asyncio.gather(*(one(s) for s in slugs))
    finally:
        RUN["running"] = False


# ---------- diagnostics ----------

def diagnostics(db: Session) -> list[dict]:
    models = db.scalars(select(Model).order_by(Model.category, Model.name)).all()
    links, tests, now = _links(db), latest_tests(db), utcnow()
    settings = get_settings()
    out = []
    for m in models:
        issues: list[str] = []
        linked = links.get(m.id, [])
        if m.status != ModelStatus.AVAILABLE.value:
            issues.append(f"Statut « {m.status} » : modèle non disponible.")
        if m.category not in rules.CHAT_CATEGORIES:
            issues.append("Aucun moteur image/vidéo intégré.")
        for p, _ in linked:
            if not p.enabled:
                issues.append(f"Fournisseur « {p.slug} » désactivé.")
            if p.secret_env and p.secret_env not in os.environ:
                issues.append(f"Fournisseur « {p.slug} » : variable {p.secret_env} absente (jeton non configuré).")
            if p.last_status != "online":
                issues.append(f"Fournisseur « {p.slug} » : {p.last_status}.")
            if p.suspended_until and p.suspended_until > now:
                issues.append(f"Fournisseur « {p.slug} » suspendu (quota).")
        if not linked and m.category in rules.CHAT_CATEGORIES and settings.on_render and "localhost" in settings.ollama_base_url:
            issues.append("Aucun fournisseur associé et le moteur par défaut est local : injoignable depuis Render.")
        t = tests.get(m.slug)
        misconf = any("variable" in i or "désactivé" in i or "Aucun fournisseur associé" in i for i in issues)
        out.append({"model": m.slug, "name": m.name, "category": m.category, "status": m.status,
                    "providers": [p.slug for p, _ in linked], "functional": bool(t and t.ok and m.status == "available"),
                    "misconfigured": misconf, "issues": issues, "last_test": t})
    return out
