"""Catalogue de fiches techniques : une fiche par version précise de modèle.

Toutes les valeurs techniques proviennent de l'API Hugging Face (métadonnées officielles du dépôt). Une valeur absente
reste `None` : l'interface affiche « Information non documentée ». Rien n'est estimé ni saisi à la main.
Le seul calcul est la somme des tailles de fichiers de poids listées par Hugging Face."""
import hashlib
import logging
import re
import threading
from datetime import timedelta

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.time import utcnow
from app.data.catalog_seed import SEED
from app.database.models import CatalogEntry, Model, PricingRule
from app.schemas.models import HF_REPO
from app.services import pricing_service
from app.services.catalog_datasheet import (PERMISSIVE, SCHEMA_VERSION, build_datasheet, make_slug,  # noqa: F401
                                             summarize_datasheet)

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


def _license_path(repo: str, link: str | None) -> list[str]:
    """Chemins (sur l'hôte Hugging Face configuré uniquement) où lire le texte de licence. Jamais d'hôte externe."""
    paths: list[str] = []
    if link and not link.startswith("http"):
        paths.append(f"/{repo}/raw/main/{link.lstrip('/')}")
    elif link:
        m = re.match(rf"^https://huggingface\.co(/{re.escape(repo)})/blob/(.+)$", link)
        if m:
            paths.append(f"{m.group(1)}/raw/{m.group(2)}")
    paths += [f"/{repo}/raw/main/{name}" for name in ("LICENSE", "LICENSE.md", "LICENSE.txt")]
    return list(dict.fromkeys(paths))


def _text(client: httpx.Client, path: str) -> str | None:
    try:
        r = client.get(path)
    except httpx.HTTPError:
        return None  # un extrait manquant n'invalide jamais la fiche
    return r.text[:300_000] if r.status_code == 200 else None


def _fetch(client: httpx.Client, repo: str):
    """→ (état, API, README, licence, dépôts quantifiés). 401/403/404 sur l'API : dépôt introuvable ou inaccessible."""
    response = client.get(f"/api/models/{repo}", params={"blobs": "true"})
    if response.status_code in (401, 403, 404):
        return f"not_found:{response.status_code}", None, None, None, None
    response.raise_for_status()
    api = response.json()
    readme = _text(client, f"/{repo}/raw/main/README.md")
    card = api.get("cardData") or {}
    spdx = card.get("license")
    license_text = None
    if spdx not in PERMISSIVE:  # le texte d'une licence Apache/MIT n'apporte rien ; les autres portent les conditions
        for path in _license_path(repo, card.get("license_link")):
            license_text = _text(client, path)
            if license_text:
                break
    quantized = None
    try:
        q = client.get("/api/models", params={"filter": f"base_model:quantized:{repo}", "author": repo.split("/", 1)[0],
                                              "limit": "50"})
        if q.status_code == 200 and isinstance(q.json(), list):
            quantized = [m["id"] for m in q.json() if isinstance(m, dict) and "id" in m] or None
    except (httpx.HTTPError, ValueError):
        pass
    return "synced", api, readme, license_text, quantized


def sync_entry(db: Session, entry: CatalogEntry, client: httpx.Client) -> str:
    try:
        state, api, readme, license_text, quantized = _fetch(client, entry.repo)
    except (httpx.HTTPError, ValueError) as exc:
        entry.sync_status, entry.sync_error = "error", f"{type(exc).__name__}"
        db.commit()
        return "error"
    if state.startswith("not_found"):
        code = state.split(":")[1]
        entry.sync_status = "not_found"
        entry.sync_error = ("Dépôt introuvable sur Hugging Face (404)." if code == "404" else
                            f"Accès refusé par Hugging Face (HTTP {code}) : dépôt privé, retiré ou soumis à acceptation. "
                            "Définissez HF_TOKEN (jeton lecture) pour y accéder.")
    else:
        entry.datasheet = build_datasheet(api, readme, license_text, quantized)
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
                entries = [e for e in entries if e.synced_at is None or e.synced_at < limit
                           or (e.datasheet or {}).get("schemaVersion") != SCHEMA_VERSION]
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


def render(db: Session, entries: list[CatalogEntry], *, admin: bool = False, summary: bool = False) -> list[dict]:
    """Présente des fiches avec 2 requêtes au total (registre + tarifs), quel que soit leur nombre."""
    repos = [e.repo for e in entries]
    models = {}
    rules = {}
    if repos:
        models = {m.source_repo: m for m in db.scalars(
            select(Model).where(Model.source_provider == "huggingface", Model.source_repo.in_(repos)))}
        if models:
            rules = {r.model_id: r for r in db.scalars(
                select(PricingRule).where(PricingRule.model_id.in_([m.id for m in models.values()])))}
    out = []
    for entry in entries:
        model = models.get(entry.repo)
        price = pricing_service.to_out(rules.get(model.id)) if model else None
        out.append(_one(entry, model, price.model_dump(by_alias=True, exclude_none=True) if price else None, admin, summary))
    return out


def _one(entry: CatalogEntry, model: Model | None, pricing: dict | None, admin: bool, summary: bool = False) -> dict:
    d = entry.datasheet or {}
    out = {
        "id": entry.slug, "slug": entry.slug, "category": entry.category, "family": entry.family,
        "name": d.get("officialName") or entry.repo.split("/", 1)[1], "repo": entry.repo,
        "datasheet": summarize_datasheet(d) if summary else d,
        "installationStatus": STATUS_FR.get(model.status, model.status) if model else "Non installé",
        "deploymentStatus": "Déployé et disponible" if model and model.status == "available" else "Non déployé",
        "registryModelId": model.slug if model else None,
        "pricing": pricing,  # None = « Tarif non configuré »
    }
    if admin:
        out.update(syncStatus=entry.sync_status, syncError=entry.sync_error,
                   syncedAt=entry.synced_at.isoformat() if entry.synced_at else None)
    return out
