"""Factory untuk membuat database backend berdasarkan konfigurasi.

Usage:
    from models.backend_factory import get_backend, list_backends

    backend = get_backend("sqlite")
    conn = backend.connect({"path": "gsp_erp.db"})

    backends = list_backends()  # ["sqlite", "sqlserver", "mysql", "postgres"]
"""
from __future__ import annotations

from .backends import (
    DatabaseBackend,
    MySQLBackend,
    PostgreSQLBackend,
    SQLiteBackend,
    SQLServerBackend,
)

_BACKENDS = {
    "sqlite": SQLiteBackend,
    "sqlserver": SQLServerBackend,
    "mysql": MySQLBackend,
    "postgres": PostgreSQLBackend,
}


def get_backend(name: str) -> DatabaseBackend:
    """Dapatkan instance backend berdasarkan nama.

    Args:
        name: nama backend (sqlite, sqlserver, mysql, postgres)

    Returns:
        Instance backend

    Raises:
        ValueError: jika nama backend tidak dikenal
    """
    name = (name or "").strip().lower()
    cls = _BACKENDS.get(name)
    if cls is None:
        available = ", ".join(sorted(_BACKENDS.keys()))
        raise ValueError(
            f"Backend database tidak dikenal: '{name}'. "
            f"Backend yang tersedia: {available}"
        )
    return cls()


def list_backends() -> list[str]:
    """Daftar nama backend yang didukung."""
    return sorted(_BACKENDS.keys())


def is_backend_available(name: str) -> tuple[bool, str]:
    """Cek apakah backend tersedia (dependency terinstall).

    Returns:
        (available, message): tuple boolean dan pesan
    """
    name = (name or "").strip().lower()
    if name == "sqlite":
        return True, "SQLite built-in"

    if name == "sqlserver":
        try:
            import pyodbc  # noqa: F401
            return True, "pyodbc terinstall"
        except ImportError:
            return False, "pyodbc belum terinstall (pip install pyodbc)"

    if name == "mysql":
        try:
            import pymysql  # noqa: F401
            return True, "pymysql terinstall"
        except ImportError:
            return False, "pymysql belum terinstall (pip install pymysql)"

    if name == "postgres":
        try:
            import psycopg2  # noqa: F401
            return True, "psycopg2 terinstall"
        except ImportError:
            return False, (
                "psycopg2 belum terinstall (pip install psycopg2-binary)"
            )

    return False, f"Backend tidak dikenal: {name}"