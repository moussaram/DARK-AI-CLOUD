from app.schemas.common import CamelModel


class GpuOut(CamelModel):
    name: str
    vram_total_gb: float
    vram_free_gb: float


class HardwareOut(CamelModel):
    ram_total_gb: float | None
    ram_available_gb: float | None
    cpu_cores: int | None
    gpus: list[GpuOut]
    declared: bool  # True : ressources déclarées par configuration (moteur sur une autre machine)
    disk_total_gb: float
    disk_free_gb: float
    notes: list[str]


class FitOut(CamelModel):
    verdict: str  # ok | tight | too_heavy
    mode: str | None  # gpu | cpu
    reasons: list[str]
    suggestions: list[str]
    ram_needed_gb: float | None


class RecommendationOut(CamelModel):
    slug: str
    name: str
    category: str
    engine: str
    source_repo: str
    disk_gb: float
    license: str
    commercial_use: str
    note: str
    recommended: bool
    fit: FitOut


class RecommendationsOut(CamelModel):
    hardware: HardwareOut
    options: list[RecommendationOut]
    message: str
    license_notice: str


class StorageModelOut(CamelModel):
    slug: str
    status: str | None  # None : dossier orphelin (aucun modèle enregistré)
    size_gb: float
    removable_hint: str


class StorageReportOut(CamelModel):
    disk_total_gb: float
    disk_free_gb: float
    models_gb: float
    media_gb: float
    temp_files: int
    temp_gb: float
    expired_media_jobs: int
    models: list[StorageModelOut]


class CleanupIn(CamelModel):
    remove_orphans: bool = False


class CleanupOut(CamelModel):
    freed_gb: float
    temp_files_removed: int
    media_jobs_purged: int
    orphans_removed: int
