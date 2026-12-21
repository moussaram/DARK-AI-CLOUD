"""Informations matérielles de la machine qui exécute le backend (peut différer de celle du moteur d'IA)."""
import os
import shutil
from pathlib import Path


def total_ram_gb() -> float | None:
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1e9
    except (ValueError, OSError, AttributeError):
        return None


def free_disk_gb(path: Path) -> float:
    probe = path
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    return shutil.disk_usage(probe).free / 1e9


def has_nvidia_gpu() -> bool:
    return shutil.which("nvidia-smi") is not None
