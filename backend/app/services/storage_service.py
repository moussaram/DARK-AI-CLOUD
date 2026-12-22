"""Suivi de l'espace disque et nettoyage : fichiers temporaires, résultats médias expirés, dossiers orphelins.
Actions prédéfinies : aucun chemin n'est fourni par le client, tout reste sous STORAGE_DIR."""
import shutil
import time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.time import utcnow
from app.database.models import MediaJob, Model, User
from app.schemas.resources import CleanupOut, StorageModelOut, StorageReportOut
from app.services import audit_service, hardware
from app.services import model_manager as mgr
from app.services.media_service import media_root

GB = 1e9
REMOVABLE = {"installed", "stopped", "failed", "registered"}


def dir_size(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file() and not f.is_symlink())


def _old_parts() -> list[Path]:
    root = mgr.models_root()
    if not root.exists():
        return []
    limit = time.time() - get_settings().temp_file_max_age_minutes * 60
    return [p for p in root.rglob("*.part") if p.is_file() and p.stat().st_mtime < limit]


def _active_slugs(db: Session) -> set[str]:
    return {m.slug for m in db.scalars(select(Model)) if mgr.active_job(db, m)}


def _removable_parts(db: Session) -> list[Path]:
    active = _active_slugs(db)
    root = mgr.models_root()
    return [p for p in _old_parts() if p.relative_to(root).parts[0] not in active]


def _expired_jobs(db: Session) -> list[MediaJob]:
    from datetime import timedelta

    limit = utcnow() - timedelta(days=get_settings().media_retention_days)
    return list(db.scalars(select(MediaJob).where(MediaJob.status.in_(("completed", "failed", "cancelled")),
                                                  MediaJob.finished_at < limit)))


def report(db: Session) -> StorageReportOut:
    root = mgr.models_root()
    storage = get_settings().storage_dir
    known = {m.slug: m for m in db.scalars(select(Model))}
    rows: list[StorageModelOut] = []
    if root.exists():
        for d in sorted(p for p in root.iterdir() if p.is_dir()):
            m = known.get(d.name)
            status = m.status if m else None
            hint = ("Orphelin : supprimable via le nettoyage." if m is None else
                    "Supprimable (action « delete »)." if status in REMOVABLE else "En service : arrêtez-le d'abord.")
            rows.append(StorageModelOut(slug=d.name, status=status, size_gb=round(dir_size(d) / GB, 3), removable_hint=hint))
    parts = _removable_parts(db)
    return StorageReportOut(
        disk_total_gb=round(hardware.total_disk_gb(storage), 1), disk_free_gb=round(hardware.free_disk_gb(storage), 1),
        models_gb=round(dir_size(root) / GB, 3), media_gb=round(dir_size(media_root()) / GB, 3),
        temp_files=len(parts), temp_gb=round(sum(p.stat().st_size for p in parts) / GB, 3),
        expired_media_jobs=len([j for j in _expired_jobs(db) if j.files]), models=rows)


def cleanup(db: Session, actor: User, *, remove_orphans: bool) -> CleanupOut:
    freed = 0
    parts = _removable_parts(db)
    for p in parts:
        freed += p.stat().st_size
        p.unlink(missing_ok=True)

    purged = 0
    for job in _expired_jobs(db):
        folder = media_root() / str(job.id)
        if job.files and folder.exists():
            freed += dir_size(folder)
            shutil.rmtree(folder, ignore_errors=True)
        if job.files:
            job.files = []
            purged += 1

    orphans = 0
    root = mgr.models_root()
    if remove_orphans and root.exists():
        known = {m.slug for m in db.scalars(select(Model))}
        for d in root.iterdir():
            if d.is_dir() and not d.is_symlink() and d.name not in known:
                freed += dir_size(d)
                shutil.rmtree(d, ignore_errors=True)
                orphans += 1
    audit_service.record(db, "storage.cleanup", actor_id=actor.id, details={
        "temp_files": len(parts), "media_jobs": purged, "orphans": orphans, "freed_bytes": freed})
    db.commit()
    return CleanupOut(freed_gb=round(freed / GB, 3), temp_files_removed=len(parts), media_jobs_purged=purged,
                      orphans_removed=orphans)
