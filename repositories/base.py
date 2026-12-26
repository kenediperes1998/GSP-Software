"""Koneksi database terpusat — multi-backend.
[AUDIT-FIX §A.3] Pemilik tunggal lifetime koneksi. Repositori dan service
menerima ``ConnectionManager`` via dependency injection; tidak ada satu pun
yang memanggil ``sqlite3.connect`` / ``pyodbc.connect`` sendiri.

Multi-backend support (FEAT-MULTI-DB):
- Backend dipilih berdasarkan parameter `backend` di constructor.
- Jika `backend` tidak diberikan, fallback ke "sqlite" dengan path lama.
- Semua backend expose API yang sama via `ConnectionWrapper`.
"""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

from config import SQLITE_PATH, get_backend_config
from models.backend_factory import get_backend


class ConnectionManager:
    """Manager koneksi database multi-backend.

    Usage:
        # SQLite (backward compatible)
        cm = ConnectionManager(path="gsp_erp.db")

        # Multi-backend (baru)
        cm = ConnectionManager(backend="mysql", config={"host": "localhost", ...})

        with cm.connect() as conn:
            conn.execute("SELECT 1")
    """

    def __init__(
        self,
        path: str | None = None,
        backend: str | None = None,
        config: dict | None = None,
    ):
        """Inisialisasi ConnectionManager.

        Args:
            path: path SQLite (backward compatible, hanya jika backend="sqlite")
            backend: nama backend (sqlite, sqlserver, mysql, postgres)
            config: konfigurasi backend (opsional, jika tidak diberikan akan
                    pakai default dari config.py)
        """
        self.backend_name = backend or "sqlite"
        self.backend = get_backend(self.backend_name)

        if config is None:
            # Resolve config dari config.py
            if self.backend_name == "sqlite":
                config = {"path": path or SQLITE_PATH, "timeout": 30}
            else:
                config = get_backend_config(self.backend_name)

        self.config = config
        self.database_path = Path(config.get("path", SQLITE_PATH))

    @contextmanager
    def connect(self):
        """Context manager untuk koneksi database.

        Yields:
            ConnectionWrapper yang expose API yang sama untuk semua backend
        """
        conn = self.backend.connect(self.config)
        try:
            yield conn
            conn.commit()
        except Exception:
            try:
                conn.rollback()
            except Exception:
                pass
            raise
        finally:
            try:
                conn.close()
            except Exception:
                pass