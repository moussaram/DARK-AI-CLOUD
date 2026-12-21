import re
import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, Field, model_validator

from app.database.models.model_registry import CommercialUse, ModelCategory, SourceProvider
from app.engines.registry import engine_supports, is_known_engine
from app.schemas.common import CamelModel

SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}$")
VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
REVISION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
HF_REPO = re.compile(r"^[A-Za-z0-9][\w.-]{0,95}/[A-Za-z0-9][\w.-]{0,95}$")
OLLAMA_TAG = re.compile(r"^[a-z0-9][a-z0-9._-]*(/[a-z0-9._-]+)?(:[A-Za-z0-9._-]+)?$")
SAFE_PATH = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*(/[A-Za-z0-9][A-Za-z0-9._-]*)*$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
ALLOWED_FORMATS = {"safetensors", "gguf", "json", "txt", "model", "onnx"}
# Formats pouvant exécuter du code à leur chargement (pickle) : refusés.
FORBIDDEN_SUFFIXES = (".pkl", ".pickle", ".pt", ".pth", ".ckpt", ".bin")


def _slug(v: str) -> str:
    if not SLUG.match(v):
        raise ValueError("minuscules, chiffres et tirets uniquement (ex. dark-code-01)")
    return v


def _text_list(v: list[str]) -> list[str]:
    if len(v) > 20:
        raise ValueError("20 éléments maximum")
    cleaned = [" ".join(x.split()) for x in v]
    if any(not x or len(x) > 160 for x in cleaned):
        raise ValueError("éléments non vides de 160 caractères maximum")
    return cleaned


def _http_url(v: str | None) -> str | None:
    if v is None or v == "":
        return None
    if not re.match(r"^https?://[^\s]+$", v) or len(v) > 300:
        raise ValueError("URL http(s) invalide")
    return v


Slug = Annotated[str, AfterValidator(_slug)]
TextList = Annotated[list[str], AfterValidator(_text_list)]
Url = Annotated[str | None, AfterValidator(_http_url)]
ShortText = Annotated[str, Field(min_length=2, max_length=120)]


def validate_source(provider: str, repo: str | None) -> None:
    if provider == SourceProvider.LOCAL.value:
        if repo:
            raise ValueError("un modèle « local » n'a pas de dépôt source")
        return
    if not repo:
        raise ValueError("dépôt source obligatoire")
    pattern = HF_REPO if provider == SourceProvider.HUGGINGFACE.value else OLLAMA_TAG
    if not pattern.match(repo):
        raise ValueError("format de dépôt source invalide")


class VersionCreate(CamelModel):
    version: str
    revision: str | None = None
    quantization: str | None = Field(default=None, max_length=32)
    parameters_billion: float | None = Field(default=None, gt=0, le=2000)
    context_length: int | None = Field(default=None, gt=0, le=10_000_000)
    min_ram_gb: float | None = Field(default=None, ge=0, le=4096)
    min_vram_gb: float | None = Field(default=None, ge=0, le=4096)
    disk_size_gb: float | None = Field(default=None, ge=0, le=100_000)
    requires_gpu: bool = False

    @model_validator(mode="after")
    def _check(self):
        if not VERSION.match(self.version):
            raise ValueError("version invalide")
        if self.revision is not None and not REVISION.match(self.revision):
            raise ValueError("révision invalide")
        return self


class FileCreate(CamelModel):
    path: str = Field(max_length=300)
    size_bytes: int | None = Field(default=None, ge=0)
    sha256: str | None = None
    file_format: str | None = None

    @model_validator(mode="after")
    def _check(self):
        if not SAFE_PATH.match(self.path) or ".." in self.path:
            raise ValueError("chemin de fichier invalide (relatif, sans « .. »)")
        if self.path.lower().endswith(FORBIDDEN_SUFFIXES):
            raise ValueError("format pouvant exécuter du code (pickle) refusé : utilisez safetensors ou gguf")
        if self.sha256 is not None and not SHA256.match(self.sha256):
            raise ValueError("sha256 invalide (64 caractères hexadécimaux minuscules)")
        if self.file_format is not None and self.file_format not in ALLOWED_FORMATS:
            raise ValueError(f"format non autorisé : {sorted(ALLOWED_FORMATS)}")
        return self


class ModelCreate(CamelModel):
    slug: Slug
    name: ShortText
    description: str = Field(default="", max_length=2000)
    category: ModelCategory
    engine: str
    source_provider: SourceProvider
    source_repo: str | None = None
    license_name: str | None = Field(default=None, max_length=120)
    license_url: Url = None
    license_commercial_use: CommercialUse = CommercialUse.UNKNOWN
    provenance_notes: str = Field(default="", max_length=2000)
    capabilities: TextList = []
    features: TextList = []
    use_cases: TextList = []
    version: VersionCreate | None = None

    @model_validator(mode="after")
    def _check(self):
        if not is_known_engine(self.engine):
            raise ValueError("moteur inconnu (liste blanche)")
        if not engine_supports(self.engine, self.category.value):
            raise ValueError("ce moteur ne prend pas en charge cette catégorie")
        validate_source(self.source_provider.value, self.source_repo)
        return self


class ModelUpdate(CamelModel):
    name: ShortText | None = None
    description: str | None = Field(default=None, max_length=2000)
    source_repo: str | None = None
    license_name: str | None = Field(default=None, max_length=120)
    license_url: Url = None
    license_commercial_use: CommercialUse | None = None
    provenance_notes: str | None = Field(default=None, max_length=2000)
    capabilities: TextList | None = None
    features: TextList | None = None
    use_cases: TextList | None = None
    is_public: bool | None = None


class FileOut(CamelModel):
    id: uuid.UUID
    path: str
    size_bytes: int | None
    sha256: str | None
    file_format: str | None
    verified_at: datetime | None


class VersionOut(CamelModel):
    id: uuid.UUID
    version: str
    revision: str | None
    quantization: str | None
    parameters_billion: float | None
    context_length: int | None
    min_ram_gb: float | None
    min_vram_gb: float | None
    disk_size_gb: float | None
    requires_gpu: bool
    created_at: datetime
    files: list[FileOut]


class AdminModelOut(CamelModel):
    id: str  # identifiant technique (slug)
    name: str
    description: str
    category: str
    engine: str
    status: str
    is_public: bool
    source_provider: str
    source_repo: str | None
    license_name: str | None
    license_url: str | None
    license_commercial_use: str
    provenance_notes: str
    capabilities: list[str]
    features: list[str]
    use_cases: list[str]
    versions: list[VersionOut]
    created_at: datetime
    updated_at: datetime


class EngineOut(CamelModel):
    key: str
    name: str
    categories: list[str]
    description: str


class TechItem(CamelModel):
    label: str
    value: str


class PublicModelOut(CamelModel):
    """Format attendu par le frontend (type AIModel)."""

    id: str
    name: str
    category: str
    description: str
    capabilities: list[str]
    status: str  # available | not_connected | planned | maintenance
    features: list[str]
    use_cases: list[str]
    tech: list[TechItem]
    pricing: dict | None = None  # {unit, inputPer1kTokens, outputPer1kTokens, …} ou null : « Tarif non configuré »
