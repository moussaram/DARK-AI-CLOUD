"""Vérifie l'environnement : python scripts/check_env.py (depuis backend/)."""
import importlib
import shutil
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
ok = True


def report(label: str, good: bool, detail: str = "") -> None:
    global ok
    ok = ok and good
    print(f"[{'OK' if good else 'KO'}] {label}{(' — ' + detail) if detail else ''}")


report("Python >= 3.11", sys.version_info >= (3, 11), sys.version.split()[0])
for mod in ["fastapi", "sqlalchemy", "alembic", "psycopg", "redis", "httpx", "pydantic_settings"]:
    try:
        importlib.import_module(mod)
        report(f"paquet {mod}", True)
    except ImportError:
        report(f"paquet {mod}", False, "pip install -r requirements.txt")

try:
    from app.api.routes.health import check_database, check_redis
    from app.core.config import get_settings

    s = get_settings()
    report("configuration", True, f"APP_ENV={s.app_env}")
    report("PostgreSQL", check_database())
    report("Redis", check_redis())
    try:
        urllib.request.urlopen(s.ollama_base_url + "/api/tags", timeout=3)
        report("Ollama", True, s.ollama_base_url)
    except Exception:  # noqa: BLE001
        print(f"[--] Ollama injoignable ({s.ollama_base_url}) : requis seulement pour Code AI")
    free = shutil.disk_usage(s.storage_dir if s.storage_dir.exists() else ".").free / 1e9
    report("espace disque libre", free > 5, f"{free:.1f} Go (les modèles en demandent beaucoup)")
except Exception as exc:  # noqa: BLE001
    report("configuration", False, str(exc))

sys.exit(0 if ok else 1)
