"""Compare les besoins d'un modèle aux ressources de la machine et choisit le mode d'exécution (GPU/CPU).

Principes : privilégier les modèles légers/quantifiés ; CPU si pas de GPU suffisant et que la RAM le permet ;
GPU seulement si la VRAM libre couvre le modèle ; ne jamais lancer ce qui saturerait RAM ou disque.
Les valeurs de RAM/VRAM sont des estimations (poids × facteur + marge), pas des garanties."""
from dataclasses import dataclass, field

from app.core.config import get_settings
from app.services.hardware import Profile

RAM_FACTOR, RAM_BASE_GB = 1.25, 1.0  # RAM ≈ taille des poids × 1,25 + 1 Go (contexte court)
VRAM_FACTOR = 1.2  # VRAM ≈ taille des poids × 1,2 (cache de contexte)
DISK_FACTOR = 1.1
WEAK_CPU_CORES = 4
SUGGEST_ALTERNATIVES = [
    "Choisir un modèle plus léger ou plus fortement quantifié (voir les recommandations).",
    "Exécuter le modèle à la demande sur une infrastructure GPU externe (non configurée : à brancher via un "
    "moteur distant).",
    "Reporter l'installation jusqu'à disposer de plus de ressources.",
]


@dataclass(frozen=True)
class Needs:
    disk_gb: float | None
    min_ram_gb: float | None
    requires_gpu: bool = False


@dataclass
class Fit:
    verdict: str  # ok | tight | too_heavy
    mode: str | None  # gpu | cpu | None
    reasons: list[str] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)
    ram_needed_gb: float | None = None


def ram_needed(needs: Needs) -> float | None:
    if needs.min_ram_gb:
        return needs.min_ram_gb
    return None if not needs.disk_gb else round(needs.disk_gb * RAM_FACTOR + RAM_BASE_GB, 1)


def assess(needs: Needs, prof: Profile, free_disk_gb: float | None = None) -> Fit:
    fit = Fit("ok", None, ram_needed_gb=ram_needed(needs))
    heavy, tight = [], []
    margin = get_settings().disk_margin_gb

    if needs.disk_gb and free_disk_gb is not None:
        need = needs.disk_gb * DISK_FACTOR + margin
        if free_disk_gb < need:
            heavy.append(f"Disque insuffisant : {free_disk_gb:.1f} Go libres, {need:.1f} Go nécessaires.")

    best = max(prof.gpus, key=lambda g: g.vram_free_gb, default=None)
    vram_need = needs.disk_gb * VRAM_FACTOR if needs.disk_gb else None
    gpu_ok = bool(best and vram_need is not None and best.vram_free_gb >= vram_need)

    if gpu_ok:
        fit.mode = "gpu"
        fit.reasons.append(f"GPU utilisable : {best.name}, {best.vram_free_gb:.1f} Go de VRAM libres.")
    else:
        if needs.requires_gpu:
            if best is None:
                heavy.append("Ce modèle exige un GPU et aucun n'est détecté sur la machine du moteur.")
            else:
                heavy.append(f"VRAM insuffisante : {best.vram_free_gb:.1f} Go libres, "
                             f"{(vram_need or 0):.1f} Go estimés nécessaires.")
        else:
            fit.mode = "cpu"
            if best is None:
                fit.reasons.append("Aucun GPU : exécution sur CPU.")
            else:
                fit.reasons.append(f"VRAM limitée ({best.vram_free_gb:.1f} Go libres) : exécution sur CPU.")
            if prof.cpu_cores is not None and prof.cpu_cores < WEAK_CPU_CORES and (needs.disk_gb or 0) > 4:
                tight.append(f"Processeur peu puissant ({prof.cpu_cores} cœurs) : génération très lente attendue.")

    need_ram = fit.ram_needed_gb
    if need_ram and fit.mode != "gpu":  # sur GPU, les poids sont en VRAM
        if prof.ram_total_gb is None:
            tight.append("RAM de la machine inconnue : non vérifiée.")
        elif prof.ram_total_gb < need_ram:
            heavy.append(f"RAM insuffisante : {prof.ram_total_gb:.1f} Go installés, {need_ram:.1f} Go requis.")
        elif prof.ram_available_gb is not None and prof.ram_available_gb < need_ram:
            tight.append(f"RAM disponible limitée : {prof.ram_available_gb:.1f} Go libres sur {need_ram:.1f} Go "
                         "requis (fermez d'autres applications ou choisissez un modèle plus léger).")
    elif not need_ram:
        tight.append("Exigence de RAM inconnue : non vérifiée.")

    if heavy:
        fit.verdict, fit.mode = "too_heavy", None
        fit.reasons += heavy
        fit.suggestions = list(SUGGEST_ALTERNATIVES)
    elif tight:
        fit.verdict = "tight"
        fit.reasons += tight
        fit.suggestions = SUGGEST_ALTERNATIVES[:1]
    return fit


# ---------- catalogue de modèles légers (tailles Ollama vérifiées ; licences à re-vérifier avant usage) ----------

@dataclass(frozen=True)
class CatalogEntry:
    slug: str
    name: str
    category: str
    engine: str
    source_repo: str  # tag Ollama
    disk_gb: float
    license: str
    commercial_use: str  # yes | no | unknown
    note: str = ""


CATALOG: tuple[CatalogEntry, ...] = (
    CatalogEntry("qwen2-5-coder-0-5b", "Qwen2.5-Coder 0.5B", "code", "ollama", "qwen2.5-coder:0.5b", 0.398, "Apache-2.0", "yes"),
    CatalogEntry("qwen2-5-coder-1-5b", "Qwen2.5-Coder 1.5B", "code", "ollama", "qwen2.5-coder:1.5b", 0.986, "Apache-2.0", "yes"),
    CatalogEntry("qwen2-5-coder-3b", "Qwen2.5-Coder 3B", "code", "ollama", "qwen2.5-coder:3b", 1.9, "Qwen Research", "no",
                 "Licence de recherche : usage commercial non autorisé."),
    CatalogEntry("qwen2-5-coder-7b", "Qwen2.5-Coder 7B", "code", "ollama", "qwen2.5-coder:7b", 4.7, "Apache-2.0", "yes"),
    CatalogEntry("qwen2-5-coder-14b", "Qwen2.5-Coder 14B", "code", "ollama", "qwen2.5-coder:14b", 9.0, "Apache-2.0", "yes"),
    CatalogEntry("qwen2-5-coder-32b", "Qwen2.5-Coder 32B", "code", "ollama", "qwen2.5-coder:32b", 20.0, "Apache-2.0", "yes"),
)


def recommend(prof: Profile, free_disk_gb: float | None, category: str = "code") -> tuple[list[tuple[CatalogEntry, Fit]], CatalogEntry | None]:
    options = [(e, assess(Needs(e.disk_gb, None), prof, free_disk_gb)) for e in CATALOG if e.category == category]
    usable = [(e, f) for e, f in options if f.verdict == "ok" and e.commercial_use == "yes"]
    best = max(usable, key=lambda ef: ef[0].disk_gb)[0] if usable else None
    return options, best
