"""Ressources matérielles de la machine qui exécute le moteur d'IA.

Par défaut : la machine du backend. Si le moteur est ailleurs, déclarer ENGINE_HOST_RAM_GB / ENGINE_HOST_VRAM_GB /
ENGINE_HOST_CPU_CORES : ces valeurs priment sur la détection (jamais devinées à distance)."""
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from app.core.config import get_settings


@dataclass(frozen=True)
class Gpu:
    name: str
    vram_total_gb: float
    vram_free_gb: float


@dataclass(frozen=True)
class Profile:
    ram_total_gb: float | None
    ram_available_gb: float | None
    cpu_cores: int | None
    gpus: tuple[Gpu, ...]
    declared: bool  # True : valeurs déclarées par configuration (moteur sur une autre machine)


def total_ram_gb() -> float | None:
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1e9
    except (ValueError, OSError, AttributeError):
        return None


def available_ram_gb() -> float | None:
    """RAM réellement disponible (MemAvailable, Linux) : celle qu'un modèle peut utiliser maintenant."""
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) * 1024 / 1e9
    except (OSError, ValueError, IndexError):
        pass
    return None


def free_disk_gb(path: Path) -> float:
    probe = path
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    return shutil.disk_usage(probe).free / 1e9


def total_disk_gb(path: Path) -> float:
    probe = path
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    return shutil.disk_usage(probe).total / 1e9


def has_nvidia_gpu() -> bool:
    return shutil.which("nvidia-smi") is not None


def nvidia_gpus() -> tuple[Gpu, ...]:
    """Interroge nvidia-smi avec une commande FIXE (aucune donnée externe dans les arguments)."""
    exe = shutil.which("nvidia-smi")
    if exe is None:
        return ()
    try:
        out = subprocess.run([exe, "--query-gpu=name,memory.total,memory.free", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5, check=False).stdout
        gpus = []
        for line in out.strip().splitlines():
            name, total, free = (part.strip() for part in line.rsplit(",", 2))
            gpus.append(Gpu(name, int(total) / 1024, int(free) / 1024))
        return tuple(gpus)
    except (OSError, ValueError, subprocess.SubprocessError):
        return ()


def profile() -> Profile:
    s = get_settings()
    declared = any(v is not None for v in (s.engine_host_ram_gb, s.engine_host_vram_gb, s.engine_host_cpu_cores))
    ram = s.engine_host_ram_gb if s.engine_host_ram_gb is not None else total_ram_gb()
    avail = ram if s.engine_host_ram_gb is not None else available_ram_gb()
    cores = s.engine_host_cpu_cores if s.engine_host_cpu_cores is not None else os.cpu_count()
    if s.engine_host_vram_gb is not None:
        gpus = (Gpu("GPU déclaré", s.engine_host_vram_gb, s.engine_host_vram_gb),) if s.engine_host_vram_gb > 0 else ()
    else:
        gpus = nvidia_gpus() if has_nvidia_gpu() else ()
    return Profile(ram, avail, cores, gpus, declared)
