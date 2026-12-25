"""Interface commune des moteurs d'inférence : les routes FastAPI ne connaissent que ceci,
jamais Ollama ou vLLM directement."""
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field


class EngineError(Exception):
    """Erreur du moteur d'inférence (message sûr à renvoyer au client, sans détail interne)."""

    code = "engine_error"
    status_code = 502


class EngineUnavailableError(EngineError):
    code = "engine_unavailable"
    status_code = 503


class EngineModelNotFoundError(EngineError):
    code = "engine_model_not_found"
    status_code = 503


class ProviderQuotaExceededError(EngineUnavailableError):
    """Le quota gratuit du fournisseur est épuisé : on suspend ses appels au lieu de les répéter."""

    code = "provider_quota_exhausted"


class EngineNotIntegratedError(EngineError):
    code = "engine_not_integrated"
    status_code = 501


@dataclass(frozen=True)
class ChatMessage:
    role: str
    content: str


@dataclass(frozen=True)
class GenerationParams:
    temperature: float = 0.7
    top_p: float | None = None
    max_tokens: int | None = None
    stop: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Usage:
    """Tokens consommés tels que rapportés par le moteur ; None si le moteur ne les fournit pas."""

    prompt_tokens: int | None = None
    completion_tokens: int | None = None

    @property
    def known(self) -> bool:
        return self.prompt_tokens is not None and self.completion_tokens is not None


@dataclass(frozen=True)
class GenerationResult:
    content: str
    finish_reason: str  # "stop" | "length"
    usage: Usage


@dataclass(frozen=True)
class StreamChunk:
    delta: str = ""
    finish_reason: str | None = None
    usage: Usage | None = None  # renseigné sur le dernier chunk


@dataclass(frozen=True)
class InstalledModel:
    name: str
    size_bytes: int | None = None


class InferenceEngine(ABC):
    key: str

    @abstractmethod
    async def is_available(self) -> bool: ...

    @abstractmethod
    async def list_models(self) -> list[InstalledModel]: ...

    @abstractmethod
    async def chat(self, model: str, messages: list[ChatMessage], params: GenerationParams) -> GenerationResult: ...

    @abstractmethod
    def chat_stream(self, model: str, messages: list[ChatMessage], params: GenerationParams) -> AsyncIterator[StreamChunk]: ...

    @abstractmethod
    async def complete(self, model: str, prompt: str, params: GenerationParams) -> GenerationResult: ...

    @abstractmethod
    def complete_stream(self, model: str, prompt: str, params: GenerationParams) -> AsyncIterator[StreamChunk]: ...


@dataclass(frozen=True)
class PullProgress:
    status: str
    completed: int = 0
    total: int | None = None


class ManagedEngine(ABC):
    """Capacités de gestion (installation/déchargement/suppression) d'un moteur qui sait gérer ses propres modèles."""

    @abstractmethod
    def pull(self, model: str) -> AsyncIterator[PullProgress]: ...

    @abstractmethod
    async def unload(self, model: str) -> None: ...

    @abstractmethod
    async def delete(self, model: str) -> None: ...


@dataclass(frozen=True)
class MediaParams:
    """Paramètres d'une génération image/vidéo (validés par les routes avant d'arriver ici)."""

    prompt: str
    count: int = 1  # images demandées
    size: str | None = None  # « 1024x1024 »
    duration_seconds: int | None = None
    resolution: str | None = None


@dataclass(frozen=True)
class MediaState:
    """État renvoyé par un moteur : queued | running | completed | failed."""

    state: str
    progress: int = 0
    error: str | None = None
    files: tuple[tuple[str, bytes], ...] = ()  # (extension, contenu) : uniquement si completed


class MediaEngine(ABC):
    """Moteur de génération longue (image/vidéo). Le travail est soumis puis interrogé : jamais bloquant.

    Aucune implémentation n'est livrée tant qu'un vrai moteur (ComfyUI, Diffusers…) n'est pas intégré."""

    key: str

    @abstractmethod
    async def submit(self, model: str, params: MediaParams) -> str: ...

    @abstractmethod
    async def poll(self, engine_job_id: str) -> MediaState: ...

    @abstractmethod
    async def cancel(self, engine_job_id: str) -> None: ...
