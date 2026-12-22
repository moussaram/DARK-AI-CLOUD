from functools import lru_cache

from app.core.config import get_settings
from app.engines.base import EngineNotIntegratedError, InferenceEngine, MediaEngine
from app.engines.code.ollama import OllamaEngine


@lru_cache
def _ollama() -> OllamaEngine:
    return OllamaEngine(get_settings().ollama_base_url)


def get_engine(key: str) -> InferenceEngine:
    """Seuls les moteurs réellement intégrés sont renvoyés ; les autres lèvent une erreur explicite."""
    if key == "ollama":
        return _ollama()
    raise EngineNotIntegratedError(f"Le moteur « {key} » n'est pas encore intégré.")


def get_media_engine(key: str) -> MediaEngine:
    """Aucun moteur image/vidéo n'est intégré : toujours une erreur explicite (jamais de résultat simulé)."""
    raise EngineNotIntegratedError(f"Le moteur « {key} » n'est pas encore intégré.")
