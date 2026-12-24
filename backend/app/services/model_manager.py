"""Model Manager : actions prédéfinies (aucune commande shell, aucun code distant exécuté).
verify / download / cancel / deploy / stop / delete, sur des moteurs de liste blanche."""
import asyncio
import logging
import time
import shutil
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.time import utcnow
from app.database.models import AuditLog, DownloadJob, Model, ModelDeployment, ModelFile, ModelVersion, User
from app.database.models.model_registry import CommercialUse, ModelStatus, SourceProvider
from app.engines.base import ChatMessage, EngineError, GenerationParams, InferenceEngine, ManagedEngine
from app.schemas.manager import ActionResultOut, CheckOut, DownloadState, ManagedModelOut
from app.services import audit_service, hardware, model_health
from app.services import resource_planner as planner
from app.services.hf_client import HuggingFaceClient, SourceError
from app.services.model_registry import get_model, transition
from app.services.model_router import engine_model_name
from app.workers.runner import Runner

logger = logging.getLogger(__name__)
S = ModelStatus
ACTIVE_JOB = ("queued", "running")
UNPINNED = {"main", "master", "HEAD"}


class ManagerError(AppError):
    status_code = 409
    code = "manager_conflict"


@dataclass
class Check:
    name: str
    status: str  # ok | warning | fail
    detail: str


# ---------- chemins sûrs ----------

def models_root() -> Path:
    return (get_settings().storage_dir / "models").resolve()


def model_dir(slug: str) -> Path:
    path = (models_root() / slug).resolve()
    if not path.is_relative_to(models_root()) or path == models_root():
        raise ManagerError("Chemin de stockage invalide.", code="invalid_path")
    return path


def _latest_version(model: Model) -> ModelVersion | None:
    return model.versions[-1] if model.versions else None


def _engine_or_fail(model: Model, engines: Callable[[str], InferenceEngine]) -> InferenceEngine:
    return engines(model.engine_key)  # lève EngineNotIntegratedError (501) si non intégré


# ---------- contrôles préalables ----------

def preflight(model: Model, engines: Callable[[str], InferenceEngine], *, for_download: bool) -> list[Check]:
    checks: list[Check] = []
    add = lambda n, s, d: checks.append(Check(n, s, d))  # noqa: E731
    version = _latest_version(model)

    if model.license_commercial_use == CommercialUse.YES.value and model.license_name:
        add("Licence", "ok", f"{model.license_name} : usage commercial confirmé.")
    else:
        add("Licence", "fail", "Usage commercial non confirmé : renseignez la licence après lecture de la source.")

    if model.source_provider == SourceProvider.LOCAL.value:
        add("Provenance", "warning", "Modèle local : aucune source distante à vérifier.")
    elif model.source_repo:
        add("Provenance", "ok", f"{model.source_provider} : {model.source_repo}")
    else:
        add("Provenance", "fail", "Dépôt source manquant.")

    try:
        _engine_or_fail(model, engines)
        add("Moteur", "ok", f"« {model.engine_key} » intégré.")
    except EngineError as exc:
        add("Moteur", "fail", str(exc))

    settings_ = get_settings()
    if settings_.on_render and for_download and model.source_provider == SourceProvider.HUGGINGFACE.value:
        add("Hébergement", "fail", "Téléchargement local refusé : le disque de Render est éphémère et sans GPU. "
                                   "Installez le modèle sur le serveur d'inférence (Ollama distant) et non sur le backend.")
    elif settings_.on_render and model.source_provider == SourceProvider.OLLAMA.value and \
            settings_.ollama_base_url.startswith(("http://localhost", "http://127.0.0.1")):
        add("Serveur d'inférence", "fail", "Aucun serveur d'inférence distant n'est configuré (OLLAMA_BASE_URL pointe "
                                           "sur localhost, inexistant sur Render). Voir docs/INFERENCE_SERVER.md.")

    if version is None:
        add("Version", "fail", "Aucune version déclarée : ajoutez une version (taille, RAM, quantification).")
        return checks
    if model.source_provider == SourceProvider.HUGGINGFACE.value:
        if not version.revision or version.revision in UNPINNED:
            add("Révision", "fail" if for_download else "warning",
                "Épinglez une révision précise (hash de commit ou tag) : « main » peut changer.")
        else:
            add("Révision", "ok", version.revision)

    # espace disque
    if version.disk_size_gb:
        settings = get_settings()
        target = settings.ollama_models_dir if model.source_provider == SourceProvider.OLLAMA.value else models_root()
        if target is None:
            add("Espace disque", "warning", "Dossier des modèles Ollama non configuré (OLLAMA_MODELS_DIR) : non vérifié.")
        else:
            free, need = hardware.free_disk_gb(Path(target)), version.disk_size_gb * 1.1 + settings.disk_margin_gb
            add("Espace disque", "ok" if free >= need else "fail", f"{free:.1f} Go libres, {need:.1f} Go nécessaires.")
    else:
        add("Espace disque", "warning", "Taille non renseignée : non vérifié.")

    # matériel : comparaison des besoins aux ressources, choix du mode d'exécution (GPU/CPU)
    prof = hardware.profile()
    fit = planner.assess(planner.Needs(version.disk_size_gb, version.min_ram_gb, version.requires_gpu), prof)
    ram_reasons = [r for r in fit.reasons if "RAM" in r or "Exigence de RAM" in r]
    if fit.ram_needed_gb is None:
        add("Mémoire", "warning", "Exigence de RAM non renseignée : non vérifiée.")
    elif any("insuffisante :" in r and "RAM" in r for r in fit.reasons):
        add("Mémoire", "fail", " ".join(ram_reasons) + " Choisissez un modèle plus léger ou quantifié.")
    elif ram_reasons:
        add("Mémoire", "warning", " ".join(ram_reasons))
    else:
        estimated = "" if version.min_ram_gb else " (estimé d'après la taille)"
        add("Mémoire", "ok", f"{prof.ram_total_gb or 0:.1f} Go de RAM, {fit.ram_needed_gb:.1f} Go requis{estimated}.")
    gpu_reasons = [r for r in fit.reasons if "GPU" in r or "VRAM" in r]
    if version.requires_gpu:
        if fit.verdict == "too_heavy" and prof.gpus:
            add("GPU", "fail", " ".join(gpu_reasons) + " Modèle plus léger ou GPU externe à envisager.")
        elif not prof.gpus:
            add("GPU", "warning", "Aucun GPU détecté sur la machine du backend (ignorez si le moteur tourne ailleurs "
                                  "et déclarez ENGINE_HOST_VRAM_GB).")
        else:
            add("GPU", "ok", " ".join(gpu_reasons))
    if prof.cpu_cores is not None and prof.cpu_cores < planner.WEAK_CPU_CORES and fit.mode == "cpu":
        add("Processeur", "warning", f"{prof.cpu_cores} cœurs : l'exécution sur CPU sera lente.")
    if fit.mode:
        add("Exécution", "ok", "GPU" if fit.mode == "gpu" else "CPU (aucun GPU suffisant disponible).")
    return checks


def _blocking(checks: list[Check]) -> list[Check]:
    return [c for c in checks if c.status == "fail"]


# ---------- découverte des fichiers distants ----------

def select_files(model: Model, version: ModelVersion, remote) -> list:
    """Privilégie safetensors ; GGUF pour Ollama ; jamais de pickle. Lève une erreur claire si ambigu."""
    by_ext = lambda ext: [f for f in remote if f.path.lower().endswith(ext)]  # noqa: E731
    if model.engine_key == "ollama":
        ggufs = by_ext(".gguf")
        if version.quantization:
            ggufs = [f for f in ggufs if version.quantization.lower() in f.path.lower()]
        if len(ggufs) != 1:
            raise ManagerError("Fichier GGUF introuvable ou ambigu : précisez la quantification de la version.",
                               code="file_selection_ambiguous")
        return ggufs
    weights = by_ext(".safetensors")
    if not weights:
        raise ManagerError("Aucun fichier safetensors disponible (les formats pickle sont refusés).",
                           code="no_safe_weights")
    extra = [f for f in remote if f.path in {"config.json", "generation_config.json"} or f.path.startswith("tokenizer")]
    return weights + [f for f in extra if f not in weights]


async def discover_files(db: Session, model: Model, version: ModelVersion, hf: HuggingFaceClient) -> None:
    remote = await hf.list_files(model.source_repo, version.revision)
    chosen = select_files(model, version, remote)
    known = {f.path for f in version.files}
    for f in chosen:
        if f.path not in known:
            ext = f.path.rsplit(".", 1)[-1].lower()
            version.files.append(ModelFile(path=f.path, size_bytes=f.size, sha256=f.sha256,
                                           file_format=ext if ext in {"safetensors", "gguf", "json"} else None))
    if version.disk_size_gb is None and all(f.size for f in chosen):
        version.disk_size_gb = round(sum(f.size for f in chosen) / 1e9, 2)


# ---------- action : verify ----------

async def verify(db: Session, actor: User, model: Model, engines, hf: HuggingFaceClient) -> list[Check]:
    status = S(model.status)
    if status not in {S.REGISTERED, S.INSTALLED, S.FAILED}:
        raise ManagerError("Vérification impossible : le modèle est en cours de traitement ou déployé.",
                           code="invalid_state")
    back = S.INSTALLED if status == S.INSTALLED else S.REGISTERED
    transition(db, model, S.VERIFYING)
    try:
        checks = preflight(model, engines, for_download=False)
        version = _latest_version(model)
        if (model.source_provider == SourceProvider.HUGGINGFACE.value and version and version.revision
                and version.revision not in UNPINNED and not version.files and not _blocking(checks)):
            await discover_files(db, model, version, hf)
            checks.append(Check("Fichiers", "ok", f"{len(version.files)} fichier(s) retenu(s) (sans pickle)."))
        if status == S.INSTALLED and version and version.files:
            checks.extend(_check_local_files(model, version))
        elif model.source_provider == SourceProvider.LOCAL.value and version and version.files:
            local = _check_local_files(model, version)
            checks.extend(local)
            if not _blocking(checks) and all(c.status == "ok" for c in local):
                back = S.INSTALLED  # fichiers locaux présents et conformes
    except BaseException:
        transition(db, model, back)
        db.commit()
        raise
    transition(db, model, back)
    audit_service.record(db, "model.verify", actor_id=actor.id, target_type="model", target_id=model.slug,
                         details={"failed": [c.name for c in _blocking(checks)]})
    db.commit()
    return checks


def _check_local_files(model: Model, version: ModelVersion) -> list[Check]:
    out = []
    base = model_dir(model.slug) / version.version
    for f in version.files:
        path = (base / f.path).resolve()
        if not path.is_relative_to(base.resolve()) or not path.is_file():
            out.append(Check(f"Fichier {f.path}", "fail", "Absent du stockage."))
        elif f.size_bytes is not None and path.stat().st_size != f.size_bytes:
            out.append(Check(f"Fichier {f.path}", "fail", "Taille différente de celle déclarée."))
        else:
            out.append(Check(f"Fichier {f.path}", "ok", "Présent."))
    return out


# ---------- action : download ----------

def active_job(db: Session, model: Model) -> DownloadJob | None:
    return db.scalar(select(DownloadJob).where(DownloadJob.model_id == model.id, DownloadJob.status.in_(ACTIVE_JOB)))


def latest_job(db: Session, model: Model) -> DownloadJob | None:
    return db.scalar(select(DownloadJob).where(DownloadJob.model_id == model.id)
                     .order_by(DownloadJob.created_at.desc()).limit(1))


async def start_download(db: Session, actor: User, model: Model, engines, runner: Runner, maker: sessionmaker,
                         hf: HuggingFaceClient) -> DownloadJob:
    if S(model.status) not in {S.REGISTERED, S.FAILED}:
        raise ManagerError("Téléchargement impossible dans l'état actuel du modèle.", code="invalid_state")
    if model.source_provider == SourceProvider.LOCAL.value:
        raise ManagerError("Un modèle local n'a rien à télécharger : déposez les fichiers puis lancez « verify ».",
                           code="nothing_to_download")
    if active_job(db, model):
        raise ManagerError("Un téléchargement est déjà en cours.", code="job_active")
    blocking = _blocking(preflight(model, engines, for_download=True))
    if blocking:
        raise ManagerError("Téléchargement refusé : " + " ".join(f"[{c.name}] {c.detail}" for c in blocking),
                           code="preflight_failed")
    version = _latest_version(model)
    is_hf = model.source_provider == SourceProvider.HUGGINGFACE.value
    if is_hf and not version.files:
        await discover_files(db, model, version, hf)
        db.flush()
    engine = None
    if not is_hf:
        engine = _engine_or_fail(model, engines)
        if not isinstance(engine, ManagedEngine):
            raise ManagerError("Ce moteur ne gère pas le téléchargement de modèles.", code="not_managed")

    transition(db, model, S.DOWNLOADING)
    job = DownloadJob(model_id=model.id, created_by=actor.id, kind="hf_download" if is_hf else "ollama_pull",
                      status="queued")
    db.add(job)
    audit_service.record(db, "model.download_start", actor_id=actor.id, target_type="model", target_id=model.slug)
    db.commit()
    job_id = job.id
    work = (lambda: _run_hf(maker, job_id, hf)) if is_hf else (lambda: _run_pull(maker, job_id, engine))
    await runner.submit(job_id, work)
    db.refresh(job)
    return job


def _set_job(maker: sessionmaker, job_id: uuid.UUID, **fields) -> None:
    with maker() as db:
        job = db.get(DownloadJob, job_id)
        for k, v in fields.items():
            setattr(job, k, v)
        db.commit()


def _finish(maker: sessionmaker, job_id: uuid.UUID, outcome: str, error: str | None = None) -> None:
    """Termine la tâche et fait avancer le modèle : completed → installed, failed → failed, cancelled → registered."""
    with maker() as db:
        job = db.get(DownloadJob, job_id)
        model = db.get(Model, job.model_id)
        job.status, job.error, job.finished_at = outcome, error, utcnow()
        if outcome == "completed":
            job.progress = 100
        if S(model.status) == S.DOWNLOADING:
            target = {"completed": S.INSTALLED, "failed": S.FAILED, "cancelled": S.REGISTERED}[outcome]
            transition(db, model, target)
        db.commit()


async def _run_pull(maker: sessionmaker, job_id: uuid.UUID, engine) -> None:
    with maker() as db:
        job = db.get(DownloadJob, job_id)
        tag = engine_model_name(db.get(Model, job.model_id))
        job.status = "running"
        db.commit()
    last = -1
    try:
        async for p in engine.pull(tag):
            if p.total:
                pct = min(99, int(p.completed * 100 / p.total))
                if pct != last:
                    last = pct
                    _set_job(maker, job_id, progress=pct, bytes_done=p.completed, bytes_total=p.total)
        _finish(maker, job_id, "completed")
    except asyncio.CancelledError:
        _finish(maker, job_id, "cancelled")
        raise
    except EngineError as exc:
        _finish(maker, job_id, "failed", str(exc)[:500])
    except Exception:  # noqa: BLE001
        logger.exception("Pull Ollama en erreur")
        _finish(maker, job_id, "failed", "Erreur interne pendant le téléchargement.")


async def _run_hf(maker: sessionmaker, job_id: uuid.UUID, hf: HuggingFaceClient) -> None:
    with maker() as db:
        job = db.get(DownloadJob, job_id)
        model = db.get(Model, job.model_id)
        version = _latest_version(model)
        slug, repo, revision, vname = model.slug, model.source_repo, version.revision, version.version
        files = [(f.id, f.path, f.size_bytes, f.sha256) for f in version.files]
        total = sum(s or 0 for _, _, s, _ in files) or None
        job.status, job.bytes_total = "running", total
        db.commit()
    done, last = 0, -1

    def on_bytes(n: int) -> None:
        nonlocal done, last
        done += n
        pct = min(99, int(done * 100 / total)) if total else 0
        if pct != last:
            last = pct
            _set_job(maker, job_id, progress=pct, bytes_done=done)

    try:
        base = model_dir(slug) / vname
        for file_id, path, size, sha in files:
            free = hardware.free_disk_gb(base)
            if size and free < size / 1e9 + get_settings().disk_margin_gb:
                raise ManagerError(f"Espace disque insuffisant pour « {path} » ({free:.1f} Go libres) : "
                                   "téléchargement interrompu. Libérez de l'espace puis relancez.",
                                   code="disk_full")
            digest, real_size = await hf.download(repo, revision, path, base / path, on_bytes, size, sha)
            with maker() as db:
                f = db.get(ModelFile, file_id)
                f.sha256, f.size_bytes, f.verified_at = digest, real_size, utcnow()
                db.commit()
        _finish(maker, job_id, "completed")
    except asyncio.CancelledError:
        _finish(maker, job_id, "cancelled")
        raise
    except AppError as exc:
        _finish(maker, job_id, "failed", exc.message[:500])
    except Exception:  # noqa: BLE001
        logger.exception("Téléchargement HF en erreur")
        _finish(maker, job_id, "failed", "Erreur interne pendant le téléchargement.")


# ---------- action : cancel ----------

def cancel(db: Session, actor: User, model: Model, runner: Runner) -> None:
    job = active_job(db, model)
    if job is None:
        raise ManagerError("Aucun téléchargement en cours.", code="no_active_job")
    audit_service.record(db, "model.download_cancel", actor_id=actor.id, target_type="model", target_id=model.slug)
    db.commit()
    if not runner.cancel(job.id):  # tâche orpheline (processus redémarré) : on termine proprement l'état
        job.status, job.error, job.finished_at = "cancelled", "Annulé.", utcnow()
        if S(model.status) == S.DOWNLOADING:
            transition(db, model, S.REGISTERED)
        db.commit()


# ---------- actions : deploy / stop ----------

async def deploy(db: Session, actor: User, model: Model, engines) -> model_health.HealthReport:
    if S(model.status) not in {S.INSTALLED, S.STOPPED, S.FAILED}:
        raise ManagerError("Déploiement impossible : le modèle doit être installé (ou arrêté).", code="invalid_state")
    if model.source_provider != SourceProvider.OLLAMA.value:
        raise AppError("Le déploiement n'est intégré que pour les modèles Ollama pour l'instant "
                       "(l'import de poids Hugging Face vers un moteur n'est pas encore développé).",
                       code="deploy_not_supported", status_code=501)
    engine = _engine_or_fail(model, engines)
    version = _latest_version(model)
    if version is not None:
        fit = planner.assess(planner.Needs(version.disk_size_gb, version.min_ram_gb, version.requires_gpu),
                             hardware.profile())
        if fit.verdict == "too_heavy":
            raise ManagerError("Déploiement refusé, ressources insuffisantes : " + " ".join(fit.reasons) + " "
                               + " ".join(fit.suggestions), code="insufficient_resources")
    transition(db, model, S.DEPLOYING)
    db.commit()
    reachable, installed, operational, detail = await model_health.probe(model, engine)
    transition(db, model, S.AVAILABLE if operational else S.FAILED)
    dep = db.scalar(select(ModelDeployment).where(ModelDeployment.model_id == model.id)) or ModelDeployment(
        model_id=model.id, engine_key=model.engine_key)
    dep.status, dep.detail, dep.last_checked_at = ("running" if operational else "failed"), detail[:300], utcnow()
    db.add(dep)
    audit_service.record(db, "model.deploy", actor_id=actor.id, target_type="model", target_id=model.slug,
                         details={"operational": operational})
    db.commit()
    return model_health.HealthReport(reachable, installed, operational, model.status, detail)


async def stop(db: Session, actor: User, model: Model, engines) -> None:
    if S(model.status) != S.AVAILABLE:
        raise ManagerError("Seul un modèle disponible peut être arrêté.", code="invalid_state")
    engine = _engine_or_fail(model, engines)
    transition(db, model, S.STOPPED)
    if isinstance(engine, ManagedEngine):
        try:
            await engine.unload(engine_model_name(model))
        except EngineError:
            logger.warning("Déchargement du modèle impossible (moteur indisponible) : statut « stopped » conservé")
    dep = db.scalar(select(ModelDeployment).where(ModelDeployment.model_id == model.id))
    if dep:
        dep.status, dep.detail, dep.last_checked_at = "stopped", "Arrêté par un administrateur.", utcnow()
    audit_service.record(db, "model.stop", actor_id=actor.id, target_type="model", target_id=model.slug)
    db.commit()


# ---------- actions : restart, test ----------

TEST_PROMPT = "Écris en Python une fonction additionner(a, b) qui retourne la somme de a et b. Réponds uniquement par le code."


async def restart(db: Session, actor: User, model: Model, engines) -> model_health.HealthReport:
    """Décharge le modèle de la mémoire puis le redéploie (sonde de santé réelle)."""
    if S(model.status) == S.AVAILABLE:
        await stop(db, actor, model, engines)
    return await deploy(db, actor, model, engines)


async def test_inference(db: Session, actor: User, model: Model, engines) -> dict:
    """Test réel : vrai appel de génération au moteur. Le résultat (succès ou échec) est enregistré, jamais simulé.
    Ne change pas le statut du modèle : c'est `deploy` qui décide s'il est disponible."""
    if S(model.status) not in {S.INSTALLED, S.AVAILABLE, S.STOPPED, S.FAILED}:
        raise ManagerError("Test impossible : le modèle doit être installé.", code="invalid_state")
    engine = _engine_or_fail(model, engines)
    tag = engine_model_name(model)
    result: dict = {"ok": False, "prompt": TEST_PROMPT, "output": None, "latencyMs": None, "promptTokens": None,
                    "completionTokens": None, "error": None, "at": utcnow().isoformat()}
    started = time.monotonic()
    try:
        out = await engine.chat(tag, [ChatMessage("user", TEST_PROMPT)], GenerationParams(temperature=0, max_tokens=120))
        result.update(ok=bool(out.content.strip()), output=out.content[:600], promptTokens=out.usage.prompt_tokens,
                      completionTokens=out.usage.completion_tokens)
        if not result["ok"]:
            result["error"] = "Le moteur a répondu avec un texte vide."
    except EngineError as exc:
        result["error"] = str(exc)
    result["latencyMs"] = int((time.monotonic() - started) * 1000)
    dep = db.scalar(select(ModelDeployment).where(ModelDeployment.model_id == model.id)) or ModelDeployment(
        model_id=model.id, engine_key=model.engine_key)
    dep.last_test, dep.last_checked_at = result, utcnow()
    db.add(dep)
    audit_service.record(db, "model.test", actor_id=actor.id, target_type="model", target_id=model.slug,
                         details={"ok": result["ok"], "latencyMs": result["latencyMs"]})
    db.commit()
    return result


def logs(db: Session, model: Model, limit: int = 50) -> dict:
    """Journal consultable : événements d'administration du modèle et historique des téléchargements."""
    events = db.scalars(select(AuditLog).where(AuditLog.target_type == "model", AuditLog.target_id == model.slug)
                        .order_by(AuditLog.created_at.desc()).limit(limit))
    jobs = db.scalars(select(DownloadJob).where(DownloadJob.model_id == model.id)
                      .order_by(DownloadJob.created_at.desc()).limit(10))
    return {
        "events": [{"at": e.created_at.isoformat(), "action": e.action, "details": e.details} for e in events],
        "downloads": [{"status": j.status, "progress": j.progress, "error": j.error,
                       "startedAt": j.created_at.isoformat(), "finishedAt": j.finished_at.isoformat() if j.finished_at else None}
                      for j in jobs],
    }


async def resources(model: Model, engines) -> dict:
    """RAM/VRAM réellement occupées par les modèles chargés (Ollama /api/ps) + ressources de la machine du backend."""
    prof = hardware.profile()
    loaded, note = None, None
    try:
        engine = _engine_or_fail(model, engines)
        if hasattr(engine, "running"):
            loaded = await engine.running()
        else:
            note = "Ce moteur ne fournit pas la consommation par modèle."
    except EngineError as exc:
        note = str(exc)
    return {"loadedModels": loaded, "engineNote": note,
            "backendHost": {"ramTotalGb": prof.ram_total_gb, "ramAvailableGb": prof.ram_available_gb,
                            "cpuCores": prof.cpu_cores, "gpus": [g.name for g in prof.gpus], "declared": prof.declared},
            "hostNote": "Ces valeurs décrivent la machine du backend ; la consommation du serveur d'inférence est celle "
                        "des « modèles chargés » ci-dessus."}


# ---------- action : delete ----------

async def delete(db: Session, actor: User, model: Model, engines) -> None:
    if S(model.status) not in {S.REGISTERED, S.INSTALLED, S.STOPPED, S.FAILED}:
        raise ManagerError("Suppression impossible : arrêtez d'abord le modèle (ou attendez la fin de l'opération).",
                           code="invalid_state")
    if active_job(db, model):
        raise ManagerError("Un téléchargement est en cours : annulez-le d'abord.", code="job_active")
    slug = model.slug
    if model.source_provider == SourceProvider.OLLAMA.value and S(model.status) != S.REGISTERED:
        tag = engine_model_name(model)
        shared = db.scalar(select(Model.id).where(Model.id != model.id, Model.engine_key == model.engine_key,
                                                  Model.source_repo == model.source_repo,
                                                  Model.status != S.REGISTERED.value))
        if shared is None:  # un autre modèle enregistré utilise le même tag : on ne le supprime pas du moteur
            engine = _engine_or_fail(model, engines)
            if isinstance(engine, ManagedEngine):
                await engine.delete(tag)  # si le moteur est injoignable : erreur, rien n'est supprimé
    directory = model_dir(slug)
    if directory.exists():
        shutil.rmtree(directory)
    db.delete(model)
    audit_service.record(db, "model.delete", actor_id=actor.id, target_type="model", target_id=slug)
    db.commit()


# ---------- présentation ----------

def to_managed(db: Session, model: Model) -> ManagedModelOut:
    job = latest_job(db, model)
    dl = {"queued": "downloading", "running": "downloading", "completed": "completed", "failed": "failed",
          "cancelled": "cancelled"}[job.status] if job else "none"
    status = S(model.status)
    dep = db.scalar(select(ModelDeployment).where(ModelDeployment.model_id == model.id))
    deploy_state = {S.AVAILABLE: "deployed", S.DEPLOYING: "deploying", S.STOPPED: "stopped"}.get(status)
    if deploy_state is None:
        deploy_state = "error" if status == S.FAILED and dep and dep.status == "failed" else "not_deployed"
    version = _latest_version(model)
    formats = sorted({f.file_format for f in version.files if f.file_format}) if version else []
    return ManagedModelOut(
        id=model.slug, name=model.name, hf_repo=model.source_repo or "", model_id=model.slug,
        license=model.license_name or "Non renseignée", category=model.category,
        weights_format=", ".join(formats) or "—", engine=model.engine_key,
        download=DownloadState(status=dl, progress=100 if dl == "completed" else (job.progress if job else 0)),
        deploy=deploy_state, is_public=model.is_public, last_test=dep.last_test if dep else None)


def list_managed(db: Session) -> list[ManagedModelOut]:
    return [to_managed(db, m) for m in db.scalars(select(Model).order_by(Model.created_at))]


def recover_interrupted(db: Session) -> int:
    """Au démarrage : les téléchargements interrompus par un arrêt du processus sont marqués « failed »."""
    jobs = list(db.scalars(select(DownloadJob).where(DownloadJob.status.in_(ACTIVE_JOB))))
    for job in jobs:
        job.status, job.error, job.finished_at = "failed", "Interrompu par un redémarrage du serveur.", utcnow()
        model = db.get(Model, job.model_id)
        if model and S(model.status) == S.DOWNLOADING:
            transition(db, model, S.FAILED)
    db.commit()
    return len(jobs)
