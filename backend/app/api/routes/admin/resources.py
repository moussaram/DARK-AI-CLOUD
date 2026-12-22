from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import require_admin
from app.core.config import get_settings
from app.database.models import User
from app.database.session import get_db
from app.schemas.resources import (CleanupIn, CleanupOut, FitOut, HardwareOut, RecommendationOut, RecommendationsOut,
                                   StorageReportOut)
from app.services import hardware, model_manager as mgr, resource_planner as planner, storage_service

router = APIRouter(prefix="/api/v1/admin", tags=["admin : ressources"])


def _hardware_out() -> HardwareOut:
    prof, storage = hardware.profile(), get_settings().storage_dir
    notes = []
    if not prof.declared:
        notes.append("Ressources détectées sur la machine du BACKEND. Si le moteur d'IA tourne ailleurs, déclarez "
                     "ENGINE_HOST_RAM_GB / ENGINE_HOST_VRAM_GB / ENGINE_HOST_CPU_CORES.")
    if not prof.gpus:
        notes.append("Aucun GPU détecté : les modèles s'exécutent sur CPU quand la RAM le permet.")
    return HardwareOut(
        ram_total_gb=None if prof.ram_total_gb is None else round(prof.ram_total_gb, 1),
        ram_available_gb=None if prof.ram_available_gb is None else round(prof.ram_available_gb, 1),
        cpu_cores=prof.cpu_cores, gpus=[dict(name=g.name, vram_total_gb=round(g.vram_total_gb, 1),
                                             vram_free_gb=round(g.vram_free_gb, 1)) for g in prof.gpus],
        declared=prof.declared, disk_total_gb=round(hardware.total_disk_gb(storage), 1),
        disk_free_gb=round(hardware.free_disk_gb(storage), 1), notes=notes)


@router.get("/hardware", response_model=HardwareOut, response_model_by_alias=True)
def get_hardware(_: User = Depends(require_admin)):
    return _hardware_out()


@router.get("/model-recommendations", response_model=RecommendationsOut, response_model_by_alias=True)
def recommendations(_: User = Depends(require_admin)):
    """Modèles de code adaptés aux ressources. Rien n'est installé : c'est une aide à la décision."""
    prof = hardware.profile()
    target = get_settings().ollama_models_dir or mgr.models_root()
    options, best = planner.recommend(prof, hardware.free_disk_gb(target))
    out = [RecommendationOut(slug=e.slug, name=e.name, category=e.category, engine=e.engine, source_repo=e.source_repo,
                             disk_gb=e.disk_gb, license=e.license, commercial_use=e.commercial_use, note=e.note,
                             recommended=best is not None and e.slug == best.slug,
                             fit=FitOut(verdict=f.verdict, mode=f.mode, reasons=f.reasons, suggestions=f.suggestions,
                                        ram_needed_gb=f.ram_needed_gb)) for e, f in options]
    message = (f"Recommandé : {best.name} (le plus capable qui tient dans les ressources, usage commercial confirmé)."
               if best else "Aucun modèle du catalogue ne tient confortablement : " + " ".join(planner.SUGGEST_ALTERNATIVES))
    return RecommendationsOut(hardware=_hardware_out(), options=out, message=message,
                              license_notice="Licences issues du catalogue Ollama/Qwen : à re-vérifier à la source "
                                             "avant toute mise en production.")


@router.get("/storage", response_model=StorageReportOut, response_model_by_alias=True)
def storage_report(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    return storage_service.report(db)


@router.post("/storage/cleanup", response_model=CleanupOut, response_model_by_alias=True)
def storage_cleanup(body: CleanupIn | None = None, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Supprime les fichiers .part orphelins, les résultats médias expirés et (sur demande) les dossiers orphelins.
    Ne supprime jamais un modèle enregistré : utiliser l'action « delete » du Model Manager."""
    return storage_service.cleanup(db, admin, remove_orphans=bool(body and body.remove_orphans))
