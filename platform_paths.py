"""platform_paths.py - util direktori data lintas OS (saran_pengembangan.txt 1.1).
Dipakai config.py untuk default SQLITE_PATH. Prioritas ENV & settings tetap
ditangani config.py / main.py. Menggunakan `platformdirs` bila terinstall
(pip install platformdirs); tanpa dependency, fallback stdlib per-OS.
"""
from __future__ import annotations
import os
import sys
from pathlib import Path

APP_DIR_NAME = "GSP"

def _fallback_data_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / APP_DIR_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_DIR_NAME
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / APP_DIR_NAME

def app_data_dir(app: str = APP_DIR_NAME) -> Path:
    try:
        from platformdirs import user_data_dir
        path = Path(user_data_dir(app, appauthor=False, roaming=True))
    except ImportError:
        path = _fallback_data_dir()
    path.mkdir(parents=True, exist_ok=True)
    return path

def default_sqlite_path() -> str:
    return str(app_data_dir() / "gsp_erp.db")