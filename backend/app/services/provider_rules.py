"""Règles pures (sans base de données ni HTTP) des fournisseurs d'inférence.

Tout ce qui est écrit ici vient de la documentation officielle consultée (voir docs/PROVIDERS.md).
Aucune donnée n'est inventée : un fournisseur qui ne communique pas une valeur reste « non documenté » (None)."""
import ipaddress
import json
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,38}[a-z0-9]$")
# Le jeton d'un fournisseur n'est JAMAIS stocké en base : on stocke le NOM d'une variable d'environnement Render.
# Préfixe obligatoire pour qu'un administrateur ne puisse pas viser DATABASE_URL & co.
SECRET_ENV_RE = re.compile(r"^PROVIDER_[A-Z0-9_]{2,48}$")
SPACE_HOST_RE = re.compile(r"^[a-z0-9][a-z0-9-]*\.hf\.space$")
LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1", "ollama"}


@dataclass(frozen=True)
class KindSpec:
    key: str
    name: str
    routable: bool  # peut recevoir des requêtes clients via la passerelle
    categories: tuple[str, ...]
    streaming: bool
    free_limits: str  # limites gratuites telles que documentées, avec la source
    notes: str


KINDS: dict[str, KindSpec] = {
    "ollama": KindSpec(
        "ollama", "Ollama (machine locale ou serveur distant)", True, ("code", "text"), True,
        "Aucune limite imposée par DARK AI CLOUD : dépend de la machine et de son matériel.",
        "Connecteur réel (santé, liste, génération, streaming). Doit être joignable par le backend en https "
        "(ex. proxy à jeton, voir docs/INFERENCE_SERVER.md). L'ordinateur n'est pas obligatoire pour le backend."),
    "zerogpu": KindSpec(
        "zerogpu", "Hugging Face ZeroGPU (Space Gradio)", True, ("code", "text"), False,
        "Quota GPU quotidien par compte (docs : huggingface.co/docs/hub/spaces-zerogpu) : 2 min non authentifié, "
        "3,5 min compte gratuit, 25 min PRO (valeurs de la documentation à la date de vérification, susceptibles de changer). "
        "Réinitialisation 24 h après la première utilisation GPU. Le solde restant n'est pas lisible par API.",
        "Un Space ZeroGPU est une application Gradio dont l'API est propre à chaque Space : l'administrateur décrit "
        "l'appel (api_name, entrées). Pas de streaming ni d'OpenAI-compatibilité garantis. Service expérimental : "
        "ne pas le présenter comme infrastructure permanente ; ne pas contourner les quotas ni multiplier les comptes."),
    "colab_manual": KindSpec(
        "colab_manual", "Google Colab gratuit (expérimentation manuelle)", False, (), False,
        "Non garanti : Google ne publie pas de limites fixes pour l'offre gratuite (GPU, durée, inactivité).",
        "NON CONNECTABLE à la passerelle : le FAQ Colab interdit sur les runtimes gratuits les offres de service web "
        "et la connexion à des proxys distants, et prévoit la coupure des sessions. Colab ne sert qu'à des essais "
        "interactifs, lancés à la main dans le notebook ; aucun client ne peut être servi par ce biais."),
}


def validate_slug(slug: str) -> str:
    if not SLUG_RE.match(slug):
        raise ValueError("Identifiant invalide : 3 à 40 caractères, minuscules, chiffres et tirets.")
    return slug


def validate_secret_env(name: str | None) -> str | None:
    if name in (None, ""):
        return None
    if not SECRET_ENV_RE.match(name):
        raise ValueError("Nom de variable invalide : il doit commencer par PROVIDER_ (ex. PROVIDER_HF_TOKEN). "
                         "Le jeton lui-même se définit dans les variables d'environnement Render, jamais ici.")
    return name


def _host_is_unsafe_ip(host: str) -> bool:
    try:
        ip = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return False
    if ip.is_loopback:
        return False
    return ip.is_private or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified


def validate_base_url(kind: str, url: str | None) -> str | None:
    """Anti-SSRF et anti-fuite de jeton : https obligatoire hors boucle locale ; ZeroGPU limité à *.hf.space."""
    spec = KINDS.get(kind)
    if spec is None:
        raise ValueError("Type de fournisseur inconnu.")
    if kind == "colab_manual":
        if url:
            raise ValueError("Colab gratuit n'a pas d'adresse : il n'est pas connectable.")
        return None
    if not url:
        raise ValueError("Adresse du serveur obligatoire.")
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    if parts.scheme not in {"http", "https"} or not host or parts.username or parts.password:
        raise ValueError("Adresse invalide (http(s)://hôte, sans identifiants dans l'URL).")
    if kind == "zerogpu":
        if parts.scheme != "https" or not SPACE_HOST_RE.match(host):
            raise ValueError("Un Space ZeroGPU a une adresse de la forme https://<nom>.hf.space.")
    else:
        if _host_is_unsafe_ip(host):
            raise ValueError("Adresse réseau privée ou réservée refusée.")
        if parts.scheme == "http" and host not in LOOPBACK_HOSTS:
            raise ValueError("Un serveur distant doit utiliser https:// (le jeton ne doit pas circuler en clair).")
    return f"{parts.scheme}://{parts.netloc}".rstrip("/") + (parts.path.rstrip("/") if parts.path != "/" else "")


def validate_gradio_config(config: dict | None) -> dict:
    """Description de l'appel Gradio d'un Space (propre à chaque Space, fournie par l'administrateur)."""
    cfg = dict(config or {})
    api = str(cfg.get("api_name", "")).strip().lstrip("/")
    if not re.fullmatch(r"[A-Za-z0-9_\-]{1,64}", api):
        raise ValueError("config.api_name obligatoire (ex. « chat »), visible dans « Utiliser via l'API » du Space.")
    inputs = cfg.get("inputs")
    if not isinstance(inputs, list) or not inputs or len(inputs) > 16:
        raise ValueError("config.inputs : liste des paramètres de l'appel (ex. [\"{prompt}\", \"{max_tokens}\"]).")
    out = cfg.get("output_index", 0)
    if not isinstance(out, int) or isinstance(out, bool) or not 0 <= out < 16:
        raise ValueError("config.output_index invalide.")
    timeout = cfg.get("timeout_s", 120)
    if not isinstance(timeout, int) or isinstance(timeout, bool) or not 5 <= timeout <= 600:
        raise ValueError("config.timeout_s doit être entre 5 et 600.")
    cfg.update(api_name=api, inputs=inputs, output_index=out, timeout_s=timeout)
    return cfg


def render_inputs(template: list, values: dict) -> list:
    """Remplace {prompt}, {system}, {max_tokens}, {temperature}. Un élément exactement « {x} » garde le type de la valeur."""
    result: list = []
    for item in template:
        if isinstance(item, str):
            whole = re.fullmatch(r"\{(\w+)\}", item)
            if whole and whole.group(1) in values:
                result.append(values[whole.group(1)])
            else:
                result.append(re.sub(r"\{(\w+)\}", lambda m: str(values.get(m.group(1), m.group(0))), item))
        else:
            result.append(item)
    return result


def parse_sse(text: str) -> tuple[str | None, object]:
    """Dernier événement d'un flux SSE Gradio (`event: complete|error` + `data: <json>`)."""
    event: str | None = None
    data: object = None
    for block in text.replace("\r\n", "\n").split("\n\n"):
        name, payload = None, []
        for line in block.split("\n"):
            if line.startswith("event:"):
                name = line[6:].strip()
            elif line.startswith("data:"):
                payload.append(line[5:].lstrip())
        if name is None and not payload:
            continue
        raw = "\n".join(payload)
        try:
            parsed = json.loads(raw) if raw else None
        except json.JSONDecodeError:
            parsed = raw
        if name in {"complete", "error"}:
            event, data = name, parsed
    return event, data


QUOTA_MARKERS = ("exceeded your gpu quota", "quota exceeded", "gpu quota")


def is_quota_error(message: str) -> bool:
    low = message.lower()
    return any(m in low for m in QUOTA_MARKERS)


def hardware_view(declared: dict | None) -> dict:
    """Matériel tel que DÉCLARÉ par l'administrateur ; toute valeur absente reste None (non documentée)."""
    d = declared or {}
    keys = ("hardware_type", "gpu", "vram_gb", "ram_gb", "time_limit_s")
    return {k: d.get(k) for k in keys}
