from functools import lru_cache

from app.core.config import get_settings
from app.engines.base import EngineNotIntegratedError, InferenceEngine
from app.engines.code.ollama import OllamaEngine


@lru_cache
def _ollama() -> OllamaEngine:
    return OllamaEngine(get_settings().ollama_base_url)


def get_engine(key: str) -> InferenceEngine:
    """Seuls les moteurs réellement intégrés sont renvoyés ; les autres lèvent une erreur explicite."""
    if key == "ollama":
        return _ollama()
    raise EngineNotIntegratedError(f"Le moteur « {key} » n'est pas encore intégré.")
