from __future__ import annotations

import os
import sys as _sys
from pathlib import Path

from platform_paths import default_sqlite_path

APPEARANCE_MODE = "Light"
COLOR_THEME = "blue"

APP_TITLE = "PT. Global Sejahtera Polymer System"
APP_GEOMETRY = "1250x800"
APP_MIN_WIDTH = 1000
APP_MIN_HEIGHT = 600
APP_VERSION = "2026.12"
STATUS_INFO = f"2026 Build {APP_VERSION} | Develop By Kenedi Peres | Server IP SERVER"

LANGUAGE = "Indonesia"

SIDEBAR_BG = "#1e293b"
SIDEBAR_LOGO_COLOR = "#38bdf8"
SIDEBAR_MENU_TEXT = "#cbd5e1"
SIDEBAR_MENU_HOVER = "#334155"
SIDEBAR_SUBMENU_TEXT = "#94a3b8"
SIDEBAR_SUBMENU_HOVER = "#0f172a"
SIDEBAR_ACTIVE_BG = "#334155"
SIDEBAR_ACTIVE_TEXT = "#38bdf8"

MAIN_BG      = ("#f8fafc", "#0f172a")
CARD_BG      = ("#ffffff", "#1e293b")
CARD_BORDER  = ("#e2e8f0", "#334155")
TEXT_PRIMARY = ("#1e293b", "#f1f5f9")
TEXT_MUTED   = ("#64748b", "#94a3b8")
ACCENT       = ("#2563eb", "#38bdf8")
SUCCESS      = ("#059669", "#34d399")
DANGER       = ("#dc2626", "#f87171")

TOPNAV_BG = CARD_BG
TOPNAV_HEIGHT = 52

STATUS_BG = "#e2e8f0"
STATUS_TEXT = "#475569"
STATUS_CLOCK_TEXT = "#1e293b"

FORM_BG = "#f8fafc"
FORM_TOOLBAR_BG = "#ffffff"
FORM_TOOLBAR_BORDER = "#e2e8f0"
FORM_LABEL_COLOR = "#475569"
FORM_READONLY_BG = ("#f1f5f9", "#334155")
FORM_REQUIRED_LABELS = {
    "Date", "Partner", "Customer", "Supplier", "Warehouse",
}

SUPPORTED_BACKENDS = ("sqlite", "sqlserver", "mysql", "postgres")
DB_BACKEND = os.environ.get("DB_BACKEND", "sqlite")
DB_SERVER_HOST = os.environ.get("DB_HOST", "")

SQLITE_CONFIG = {
    "timeout": int(os.environ.get("SQLITE_TIMEOUT", "30")),
}

SQL_SERVER_DRIVER_OPTIONS = (
    "ODBC Driver 10 for SQL Server",
    "ODBC Driver 11 for SQL Server",
    "ODBC Driver 13 for SQL Server",
    "ODBC Driver 17 for SQL Server",
    "ODBC Driver 18 for SQL Server",
)

SQL_SERVER = {
    "driver": os.environ.get("SQL_DRIVER", SQL_SERVER_DRIVER_OPTIONS[-1]),
    "server": os.environ.get("SQL_SERVER", "SQLCONNECT"),
    "database": os.environ.get("SQL_DATABASE", ""),
    "username": os.environ.get("SQL_USERNAME", ""),
    "password": os.environ.get("SQL_PASSWORD", ""),
    "authentication": os.environ.get("SQL_AUTH", "windows"),
    "trusted_connection": os.environ.get("SQL_TRUSTED", "1").lower() in ("1", "true", "yes"),
    "remember_password": os.environ.get("SQL_REMEMBER", "0").lower() in ("1", "true", "yes"),
    "encrypt": os.environ.get("SQL_ENCRYPT", "yes"),
    "trust_server_certificate": os.environ.get("SQL_TRUST_CERT", "no"),
    "host_name_in_certificate": os.environ.get("SQL_HOSTNAME_CERT", ""),
    "additional_parameters": os.environ.get("SQL_ADDITIONAL", ""),
    "timeout": int(os.environ.get("SQL_TIMEOUT", "30")),
}

MYSQL_CONFIG = {
    "host": os.environ.get("MYSQL_HOST", "localhost"),
    "port": int(os.environ.get("MYSQL_PORT", "3306")),
    "username": os.environ.get("MYSQL_USERNAME", "root"),
    "password": os.environ.get("MYSQL_PASSWORD", ""),
    "database": os.environ.get("MYSQL_DATABASE", "gsp_erp"),
    "charset": "utf8mb4",
    "timeout": int(os.environ.get("MYSQL_TIMEOUT", "30")),
}
POSTGRES_CONFIG = {
    "host": os.environ.get("PG_HOST", "localhost"),
    "port": int(os.environ.get("PG_PORT", "5432")),
    "username": os.environ.get("PG_USERNAME", "postgres"),
    "password": os.environ.get("PG_PASSWORD", ""),
    "database": os.environ.get("PG_DATABASE", "gsp_erp"),
    "timeout": int(os.environ.get("PG_TIMEOUT", "30")),
}

SQL_DRIVER_INSTALL_HINT = {
    "win32": (
        "Pasang 'Microsoft ODBC Driver 17 for SQL Server' atau 'Microsoft "
        "ODBC Driver 18 for SQL Server' + VC++ Redistributable yang sesuai. "
        "CATATAN WIN7: dokumentasi resmi Microsoft saat ini hanya "
        "mencantumkan Windows Server 2016+ dan Windows 11 sebagai OS yang "
        "didukung driver 17/18 — uji koneksi di PC Windows 7 target "
        "sebelum deploy produksi, dan catat versi driver (mis. lewat "
        "msiexec /i msodbcsql.msi) yang terbukti berhasil."
    ),
    "darwin": "brew tap microsoft/mssql-release && brew install msodbcsql18 mssql-tools18 unixodbc",
    "linux": "Pasang msodbcsql18 + unixodbc-dev sesuai dokumentasi Microsoft untuk distro Anda.",
}

def driver_name(backend: str) -> str:
    return {
        "sqlite": "sqlite3 (stdlib)",
        "sqlserver": SQL_SERVER["driver"],
        "mysql": "pymysql",
        "postgres": "psycopg2",
    }.get(backend, "")

SQLITE_PATH = os.environ.get("SQLITE_PATH", default_sqlite_path())

def get_backend_config(backend: str, settings: dict | None = None) -> dict:
    settings = settings or {}
    if backend == "sqlite":
        cfg = dict(SQLITE_CONFIG)
        cfg["path"] = settings.get("db_sqlite_path") or SQLITE_PATH
        return cfg
    if backend == "sqlserver":
        cfg = dict(SQL_SERVER)
        override = settings.get("db_sql_server")
        if isinstance(override, dict):
            cfg.update(override)
        auth = str(cfg.get("authentication", "")).lower()
        if auth not in ("windows", "sql"):
            auth = "windows" if cfg.get("trusted_connection") else "sql"
        cfg["authentication"] = auth
        cfg["trusted_connection"] = (auth == "windows")
        host = settings.get("db_server_host") or DB_SERVER_HOST or ""
        if host and not (isinstance(override, dict) and override.get("server")):
            cfg["server"] = host
        return cfg
    if backend == "mysql":
        cfg = dict(MYSQL_CONFIG)
        override = settings.get("db_mysql")
        if isinstance(override, dict):
            cfg.update(override)
        host = settings.get("db_server_host") or DB_SERVER_HOST or ""
        if host and not (isinstance(override, dict) and override.get("host")):
            cfg["host"] = host
        return cfg
    if backend == "postgres":
        cfg = dict(POSTGRES_CONFIG)
        override = settings.get("db_postgres")
        if isinstance(override, dict):
            cfg.update(override)
        host = settings.get("db_server_host") or DB_SERVER_HOST or ""
        if host and not (isinstance(override, dict) and override.get("host")):
            cfg["host"] = host
        return cfg
    raise ValueError(f"Backend tidak dikenal: {backend}")

ICON_CANDIDATES_ICO = ("icon.ico", "app.ico", "gsp.ico", "logo.ico")
ICON_CANDIDATES_PNG = ("icon.png", "app.png", "gsp.png", "logo.png")

def _resolve_app_icon() -> str:
    base_dirs = []
    meipass = getattr(_sys, "_MEIPASS", None)
    if meipass:
        base_dirs.append(Path(meipass) / "assets")
    if getattr(_sys, "frozen", False):
        exe_dir = Path(_sys.executable).resolve().parent
        base_dirs += [exe_dir / "_internal" / "assets", exe_dir / "assets"]
    base_dirs.append(Path(__file__).resolve().parent / "assets")
    for name in ICON_CANDIDATES_ICO + ICON_CANDIDATES_PNG:
        for directory in base_dirs:
            path = directory / name
            if path.is_file():
                return str(path)
    return ""

APP_ICON_PATH = _resolve_app_icon()

FONT_SCALE_DEFAULT = 1.0
SHOW_POST_CONFIRM_DEFAULT = True
AGING_BUCKETS_DEFAULT = (30, 60, 90)
HIGH_CONTRAST_DEFAULT = False
AUTO_LOCK_MINUTES_DEFAULT = 0
PIN_ENABLED_DEFAULT = False
NOTIF_TOAST_DEFAULT = True
NOTIF_SOUND_DEFAULT = False
DEV_MODE_DEFAULT = False
FONT_FAMILY_CANDIDATES = ("Segoe UI", "Helvetica Neue", "DejaVu Sans")