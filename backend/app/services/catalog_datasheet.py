"""Construction d'une fiche à partir de l'API Hugging Face (fonctions pures, sans dépendance).
Chaque champ absent de la source vaut None : l'interface affiche « Information non documentée »."""
import re

from app.services.catalog_extract import extract_card, extract_license

SCHEMA_VERSION = 2  # incrémenté quand la fiche gagne des champs : les anciennes fiches sont relues
GB = 1_000_000_000
WEIGHT_SUFFIXES = (".safetensors", ".gguf", ".onnx")
# Licences dont l'usage commercial est établi par leur identifiant SPDX ; toute autre : « unknown » (texte à lire).
PERMISSIVE = {"apache-2.0", "mit", "bsd-2-clause", "bsd-3-clause"}
NON_COMMERCIAL_PREFIX = ("cc-by-nc",)
TASK_TAGS = {"text-generation", "text-to-image", "image-to-image", "inpainting", "text-to-video", "image-to-video",
             "video-to-video", "image-text-to-text", "text2text-generation", "conversational"}


def _first_str(value) -> str | None:
    if isinstance(value, list):
        value = value[0] if value else None
    return value if isinstance(value, str) else None


def make_slug(repo: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", repo.split("/", 1)[1].lower()).strip("-")
    return slug[:79]


def _clean_readme(text: str, limit: int = 1800) -> str | None:
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)  # front matter YAML
    lines = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith(("<", "![", "[![", "|", "```", "#")) or re.match(r"^[-*]\s*\[", s):
            if lines and not s:
                lines.append("")
            continue
        lines.append(s)
    out = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return (out[:limit].rsplit(" ", 1)[0] + "…") if len(out) > limit else (out or None)


def build_datasheet(api: dict, readme: str | None, license_text: str | None = None,
                    quantized: list[str] | None = None) -> dict:
    """Transforme la réponse de l'API HF en fiche. Chaque champ absent de la source vaut None."""
    repo = api["id"]
    siblings = api.get("siblings") or []
    weights = [s for s in siblings if str(s.get("rfilename", "")).lower().endswith(WEIGHT_SUFFIXES)]
    sized = [s for s in weights if isinstance(s.get("size"), int)]
    weights_gb = round(sum(s["size"] for s in sized) / GB, 2) if sized and len(sized) == len(weights) else None
    all_sized = [s["size"] for s in siblings if isinstance(s.get("size"), int)]
    st = api.get("safetensors") or {}
    params_by_dtype = st.get("parameters") or {}
    total = st.get("total")
    cfg = api.get("config") or {}
    card = api.get("cardData") or {}
    tags = api.get("tags") or []
    spdx = card.get("license") or next((t.split(":", 1)[1] for t in tags if t.startswith("license:")), None)
    commercial = "unknown"
    if spdx in PERMISSIVE:
        commercial = "yes"
    elif spdx and spdx.startswith(NON_COMMERCIAL_PREFIX):
        commercial = "no"
    suffixes = sorted({"." + str(s["rfilename"]).rsplit(".", 1)[-1].lower() for s in weights})
    arch_detail = {k: cfg[k] for k in ("hidden_size", "num_hidden_layers", "num_attention_heads", "num_key_value_heads",
                                       "vocab_size", "num_local_experts", "num_experts", "n_routed_experts") if k in cfg}
    engines = []
    if api.get("library_name") == "transformers":
        engines.append("transformers")
    if api.get("library_name") == "diffusers" or "diffusers" in tags:
        engines.append("diffusers")
    if any(s.get("rfilename", "").lower().endswith(".gguf") for s in siblings) or "gguf" in tags:
        engines.append("llama.cpp (GGUF)")
    return {
        "schemaVersion": SCHEMA_VERSION,
        "officialName": repo.split("/", 1)[1],
        "organization": api.get("author") or repo.split("/", 1)[0],
        "repo": repo,
        "repoUrl": f"https://huggingface.co/{repo}",
        "releasedAt": (api.get("createdAt") or "")[:10] or None,
        "releasedNote": "Date de création du dépôt sur Hugging Face" if api.get("createdAt") else None,
        "lastModified": (api.get("lastModified") or "")[:10] or None,
        "gated": bool(api.get("gated")),
        "pipelineTag": api.get("pipeline_tag"),
        "libraryName": api.get("library_name"),
        "tags": [t for t in tags if ":" not in t][:30],
        # Tâches déclarées par Hugging Face (ex. text-to-image, inpainting, image-to-video) et classes de pipeline diffusers.
        "declaredTasks": sorted({t for t in [api.get("pipeline_tag"), *tags] if t in TASK_TAGS}) or None,
        "pipelineClasses": [t.split(":", 1)[1] for t in tags if t.startswith("diffusers:")] or None,
        "description": _clean_readme(readme) if readme else None,
        "descriptionNote": "Extrait de la model card officielle (langue d'origine)" if readme else None,
        "architecture": ", ".join(cfg.get("architectures") or []) or cfg.get("model_type"),
        "modelType": cfg.get("model_type"),
        "architectureDetails": arch_detail or None,
        "parametersBillion": round(total / 1e9, 2) if isinstance(total, int) else None,
        "precisions": sorted(params_by_dtype) or None,
        "contextLength": cfg.get("max_position_embeddings") or (cfg.get("text_config") or {}).get("max_position_embeddings"),
        "weightsSizeGb": weights_gb,
        "weightsFileCount": len(weights) or None,
        "weightsFormats": suffixes or None,
        "repoStorageGb": round(sum(all_sized) / GB, 2) if all_sized else None,
        "engines": engines or None,
        "enginesNote": "Déduit des métadonnées Hugging Face (library_name, fichiers) ; non exhaustif" if engines else None,
        "license": {
            "spdx": spdx,
            "name": card.get("license_name") or spdx,
            "url": card.get("license_link") if str(card.get("license_link", "")).startswith("http") else None,
            "commercialUse": commercial,
        },
        # Exigences matérielles : Hugging Face ne les publie pas ; seule une borne inférieure calculée est fournie.
        "requirements": {"ramMinGb": None, "ramRecommendedGb": None, "cpu": None, "gpu": None, "vramMinGb": None,
                         "vramRecommendedGb": None, "diskGb": weights_gb,
                         "lowerBoundMemoryGb": weights_gb},
        "sourceUrl": f"https://huggingface.co/api/models/{repo}",
        # Citations littérales de la model card et de la licence (voir catalog_extract) ; absentes = non documenté.
        "card": extract_card(readme),
        "licenseExcerpts": extract_license(license_text),
        "baseModel": _first_str(card.get("base_model")),
        "officialQuantizedRepos": sorted(quantized)[:40] if quantized else None,
    }




SUMMARY_DESCRIPTION_CHARS = 400


def summarize_datasheet(d: dict | None) -> dict:
    """Version allégée pour la LISTE du catalogue (la fiche complète n'est envoyée que par le détail).
    Elle ne contient que des champs déjà présents dans la fiche : rien n'est ajouté ni interprété."""
    d = d or {}
    text = d.get("description")
    if isinstance(text, str) and len(text) > SUMMARY_DESCRIPTION_CHARS:
        text = text[:SUMMARY_DESCRIPTION_CHARS].rstrip() + "…"
    return {"officialName": d.get("officialName"), "description": text, "summary": True}
