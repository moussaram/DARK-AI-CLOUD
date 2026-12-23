"""Catalogue de fiches techniques : une fiche par version précise de modèle.

Toutes les valeurs techniques proviennent de l'API Hugging Face (métadonnées officielles du dépôt). Une valeur absente
reste `None` : l'interface affiche « Information non documentée ». Rien n'est estimé ni saisi à la main.
Le seul calcul est la somme des tailles de fichiers de poids listées par Hugging Face."""
import hashlib
import logging
import threading
from datetime import timedelta

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.time import utcnow
from app.data.catalog_seed import SEED
from app.database.models import CatalogEntry, Model
from app.schemas.models import HF_REPO
from app.services.catalog_datasheet import build_datasheet, make_slug  # noqa: F401

logger = logging.getLogger(__name__)
STATUS_FR = {"registered": "Enregistré", "verifying": "Vérification", "downloading": "Téléchargement en cours",
             "installed": "Installé", "deploying": "Déploiement en cours", "available": "Déployé et disponible",
             "stopped": "Arrêté", "failed": "Échec"}


class CatalogError(AppError):
    status_code = 404
    code = "catalog_error"


def ensure_seeded(db: Session) -> int:
    known = {r for (r,) in db.execute(select(CatalogEntry.repo))}
    added = 0
    for category, family, repos in SEED:
        for repo in repos:
            if repo not in known and HF_REPO.match(repo):
                db.add(CatalogEntry(slug=make_slug(repo), repo=repo, category=category, family=family))
                known.add(repo)
                added += 1
    db.commit()
    return added


def add_entry(db: Session, repo: str, category: str, family: str) -> CatalogEntry:
    if not HF_REPO.match(repo):
        raise CatalogError("Identifiant de dépôt Hugging Face invalide (attendu : organisation/nom).", status_code=422)
    if db.scalar(select(CatalogEntry).where(CatalogEntry.repo == repo)):
        raise CatalogError("Ce dépôt est déjà dans le catalogue.", status_code=409)
    slug = make_slug(repo)
    if db.scalar(select(CatalogEntry).where(CatalogEntry.slug == slug)):
        slug = f"{slug[:70]}-{hashlib.sha256(repo.encode()).hexdigest()[:6]}"
    entry = CatalogEntry(slug=slug, repo=repo, category=category, family=family[:64])
    db.add(entry)
    db.commit()
    return entry


def _fetch(client: httpx.Client, repo: str) -> tuple[str, dict | None, str | None]:
    """→ (état, API, README). Un 401/403/404 sur l'API signifie : dépôt introuvable ou inaccessible."""
    response = client.get(f"/api/models/{repo}", params={"blobs": "true"})
    if response.status_code in (401, 403, 404):
        return "not_found", None, None
    response.raise_for_status()
    readme = None
    try:
        r = client.get(f"/{repo}/raw/main/README.md")
        if r.status_code == 200:
            readme = r.text
    except httpx.HTTPError:
        pass  # la fiche reste valable sans extrait de model card
    return "synced", response.json(), readme


def sync_entry(db: Session, entry: CatalogEntry, client: httpx.Client) -> str:
    try:
        state, api, readme = _fetch(client, entry.repo)
    except (httpx.HTTPError, ValueError) as exc:
        entry.sync_status, entry.sync_error = "error", f"{type(exc).__name__}"
        db.commit()
        return "error"
    if state == "not_found":
        entry.sync_status, entry.sync_error = "not_found", "Dépôt introuvable ou inaccessible sur Hugging Face."
    else:
        entry.datasheet = build_datasheet(api, readme)
        entry.sync_status, entry.sync_error, entry.synced_at = "synced", None, utcnow()
    db.commit()
    return entry.sync_status


_progress = {"running": False, "done": 0, "total": 0}
_lock = threading.Lock()


def progress() -> dict:
    return dict(_progress)


def sync_all(session_factory, base_url: str, token: str | None = None, only_stale_days: int | None = None,
             transport: httpx.BaseTransport | None = None) -> None:
    """Synchronise toutes les fiches (séquentiel, poli envers Hugging Face). Sans effet si déjà en cours."""
    if not _lock.acquire(blocking=False):
        return
    try:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        with session_factory() as db, httpx.Client(base_url=base_url, headers=headers, timeout=20.0, transport=transport,
                                                    follow_redirects=True) as client:
            ensure_seeded(db)
            entries = db.scalars(select(CatalogEntry).order_by(CatalogEntry.category, CatalogEntry.family, CatalogEntry.repo)).all()
            if only_stale_days is not None:
                limit = utcnow() - timedelta(days=only_stale_days)
                entries = [e for e in entries if e.synced_at is None or e.synced_at < limit]
            _progress.update(running=True, done=0, total=len(entries))
            for entry in entries:
                sync_entry(db, entry, client)
                _progress["done"] += 1
    except Exception:  # noqa: BLE001
        logger.warning("Synchronisation du catalogue interrompue.")
    finally:
        _progress["running"] = False
        _lock.release()


# ---- Présentation -----------------------------------------------------------------------------------------------

def registry_model(db: Session, repo: str) -> Model | None:
    return db.scalar(select(Model).where(Model.source_provider == "huggingface", Model.source_repo == repo))


def to_out(db: Session, entry: CatalogEntry, *, admin: bool = False, pricing: dict | None = None) -> dict:
    model = registry_model(db, entry.repo)
    d = entry.datasheet or {}
    out = {
        "id": entry.slug, "slug": entry.slug, "category": entry.category, "family": entry.family,
        "name": d.get("officialName") or entry.repo.split("/", 1)[1], "repo": entry.repo,
        "datasheet": d,
        "installationStatus": STATUS_FR.get(model.status, model.status) if model else "Non installé",
        "deploymentStatus": "Déployé et disponible" if model and model.status == "available" else "Non déployé",
        "registryModelId": model.slug if model else None,
        "pricing": pricing,  # None = « Tarif non configuré »
    }
    if admin:
        out.update(syncStatus=entry.sync_status, syncError=entry.sync_error,
                   syncedAt=entry.synced_at.isoformat() if entry.synced_at else None)
    return out
