"""Liste blanche des moteurs d'inférence. Seuls ces moteurs peuvent être associés à un modèle.
Les adaptateurs eux-mêmes sont ajoutés phase par phase ; leur présence ici ne signifie pas
que le moteur est installé ou opérationnel."""
from dataclasses import dataclass


@dataclass(frozen=True)
class EngineSpec:
    key: str
    name: str
    categories: tuple[str, ...]
    description: str


ENGINE_SPECS: dict[str, EngineSpec] = {
    "ollama": EngineSpec("ollama", "Ollama", ("code", "text"), "Moteur local CPU/GPU (GGUF)."),
    "vllm": EngineSpec("vllm", "vLLM", ("text", "code"), "Serveur GPU haute performance (futur déploiement)."),
    "comfyui": EngineSpec("comfyui", "ComfyUI", ("image", "video"), "Graphes de génération image/vidéo (futur)."),
    "diffusers": EngineSpec("diffusers", "Diffusers", ("image", "video"), "Pipelines Hugging Face Diffusers (futur)."),
}


def is_known_engine(key: str) -> bool:
    return key in ENGINE_SPECS


def engine_supports(key: str, category: str) -> bool:
    spec = ENGINE_SPECS.get(key)
    return bool(spec and category in spec.categories)
