"""Extraction « par citation » depuis la model card et le texte de licence officiels.

Principe : on ne ressort que des PHRASES TELLES QU'ÉCRITES par l'éditeur (ou des jetons littéralement présents dans le texte),
sans interprétation ni conversion. Aucune correspondance → liste vide/None → « Information non documentée »."""
import re

MAX_TEXT = 300_000
MAX_EXCERPT = 320

_MEM = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:GB|GiB|Go|TB)\b", re.I)
_HW_WORD = re.compile(r"\b(?:VRAM|GPU|RAM|memory|mémoire|H100|H200|A100|A800|L40S?|RTX\s?\d{4}|4090|3090|8\s?x\s?GPUs?|CPU)\b", re.I)
_RES = re.compile(r"\b\d{3,4}\s*[x×*]\s*\d{3,4}\b|\b(?:240|360|480|540|576|720|1080|1440|2160)\s?[pP]\b|\b[248]K\b")
_FPS = re.compile(r"\b\d{1,3}\s*(?:fps|FPS|frames per second|images par seconde)\b")
_FRAMES = re.compile(r"\b\d{1,4}\s*frames\b", re.I)
_SECS = re.compile(r"\b\d{1,3}(?:\.\d+)?[\s-]*(?:seconds?|secondes?)\b", re.I)
_MEDIA_WORD = re.compile(r"\b(?:resolutions?|résolutions?|fps|frames?|seconds?|duration|durée|videos?|vidéos?|images?)\b", re.I)
_USE = re.compile(r"\b(?:designed for|can be used for|use cases?|ideal for|suited for|suitable for|intended (?:for|use)|"
                  r"is capable of|are capable of|excels? at|used for|well-suited)\b", re.I)
_ENGINES = {"vllm": "vLLM", "sglang": "SGLang", "llama.cpp": "llama.cpp", "ollama": "Ollama", "comfyui": "ComfyUI",
            "diffusers": "Diffusers", "transformers": "Transformers", "tensorrt": "TensorRT", "mlx": "MLX",
            "lm studio": "LM Studio", "text-generation-inference": "TGI", "tgi": "TGI", "onnx": "ONNX",
            "xformers": "xformers", "deepspeed": "DeepSpeed", "ktransformers": "KTransformers"}
_QUANT = re.compile(r"\b(?:GGUF|AWQ|GPTQ|FP8|FP4|NVFP4|INT4|INT8|int4|int8|bnb[- ]?4bit|bitsandbytes|EXL2|Q[2-8]_K(?:_[MSL])?|"
                    r"Q[2-8]_[01])\b")
_LICENSE_KEYS = re.compile(r"\b(?:commercial|non-commercial|noncommercial|research (?:purposes|only|use)|monthly active users|"
                           r"annual revenue|revenue|exceed|territory|European Union|acceptable use|attribution|Built with|"
                           r"redistribut|derivative)\b", re.I)


def _strip_front_matter(text: str) -> str:
    return re.sub(r"\A---\n.*?\n---\n", "", text[:MAX_TEXT], flags=re.S)


def _plain(s: str) -> str:
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)               # images
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)            # liens
    s = re.sub(r"<[^>]+>", " ", s)                            # HTML
    s = re.sub(r"[*_`]{1,3}", "", s)
    return re.sub(r"\s+", " ", s).strip(" -•|#>")


def units(text: str) -> list[str]:
    """Phrases et lignes de tableau, nettoyées. Les blocs de code sont ignorés."""
    out: list[str] = []
    in_code = False
    header: list[str] | None = None
    lines = _strip_front_matter(text).splitlines()
    for i, raw in enumerate(lines):
        line = raw.strip()
        if line.startswith("```"):
            in_code = not in_code
            continue
        if in_code or not line:
            continue
        if re.match(r"^\|?[\s:|-]+\|?$", line):
            continue
        if line.startswith("|"):
            cells = [_plain(c) for c in line.strip("|").split("|")]
            nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
            if re.match(r"^\|?[\s:|-]+\|?$", nxt) and "-" in nxt:
                header = cells  # ligne d'en-tête : sert d'étiquette aux lignes suivantes
                continue
            if header and len(header) == len(cells):
                cell_text = " · ".join(f"{h}: {c}" if h else c for h, c in zip(header, cells) if c)
            else:
                cell_text = " · ".join(c for c in cells if c)
            if cell_text:
                out.append(cell_text)
            continue
        header = None
        for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9«\"(])", _plain(line)):
            if len(sentence) > 15:
                out.append(sentence)
    return out


def _cut(s: str) -> str:
    return s if len(s) <= MAX_EXCERPT else s[:MAX_EXCERPT].rsplit(" ", 1)[0] + "…"


def _pick(candidates: list[str], limit: int) -> list[str]:
    seen, picked = set(), []
    for c in candidates:
        key = c.lower()
        if key not in seen:
            seen.add(key)
            picked.append(_cut(c))
        if len(picked) == limit:
            break
    return picked


def extract_card(text: str | None) -> dict:
    """Mentions relevées dans la model card. Toutes les valeurs sont des citations ou des jetons littéralement présents."""
    empty = {"hardwareExcerpts": None, "useCaseExcerpts": None, "mediaExcerpts": None, "mentionedResolutions": None,
             "mentionedFps": None, "mentionedFrames": None, "mentionedDurations": None, "mentionedEngines": None,
             "mentionedQuantizations": None}
    if not text:
        return empty
    us = units(text)
    hardware = [u for u in us if _MEM.search(u) and _HW_WORD.search(u)]
    media = [u for u in us if (_RES.search(u) or _FPS.search(u) or _FRAMES.search(u)) and _MEDIA_WORD.search(u)]
    use = [u for u in us if _USE.search(u) and not u.startswith(("http", "pip ", "git "))]
    body = " ".join(us)
    low = body.lower()
    engines = sorted({label for key, label in _ENGINES.items() if re.search(rf"(?<![\w-]){re.escape(key)}(?![\w-])", low)})
    quant = sorted(set(_QUANT.findall(body)))

    def tokens(rx: re.Pattern, src: list[str]) -> list[str] | None:
        found = sorted({re.sub(r"\s+", " ", m.group(0)).strip() for u in src for m in rx.finditer(u)})
        return found[:12] or None

    return {
        "hardwareExcerpts": _pick(hardware, 6) or None,
        "useCaseExcerpts": _pick(use, 4) or None,
        "mediaExcerpts": _pick(media, 8) or None,
        "mentionedResolutions": tokens(_RES, media),
        "mentionedFps": tokens(_FPS, media),
        "mentionedFrames": tokens(_FRAMES, media),
        "mentionedDurations": tokens(_SECS, [u for u in media if re.search(r"duration|durée|seconds?|secondes?", u, re.I)]),
        "mentionedEngines": engines or None,
        "mentionedQuantizations": quant[:12] or None,
    }


def extract_license(text: str | None) -> list[str] | None:
    """Phrases du texte de licence relatives à l'usage commercial et aux restrictions, citées telles quelles."""
    if not text:
        return None
    hits = [u for u in units(text) if _LICENSE_KEYS.search(u)]
    return _pick(hits, 6) or None
