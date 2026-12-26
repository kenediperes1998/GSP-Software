"""SQLite backend implementation.
Backend default untuk GSP-ERP. Tidak perlu dependency tambahan.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from .base import ConnectionWrapper, DatabaseBackend


class SQLiteBackend(DatabaseBackend):
    """SQLite backend - default untuk GSP-ERP."""
    name = "sqlite"

    def connect(self, config: dict) -> ConnectionWrapper:
        """Buat koneksi SQLite."""
        path = config.get("path")
        if not path:
            raise ValueError("SQLite path wajib diisi")

        Path(path).parent.mkdir(parents=True, exist_ok=True)
        timeout = int(config.get("timeout", 30))
        conn = sqlite3.connect(path, timeout=timeout)
        conn.row_factory = sqlite3.Row

        try:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("PRAGMA busy_timeout = 30000")
        except sqlite3.Error as exc:
            print(f"[WARN] SQLite PRAGMA gagal: {exc}")

        return ConnectionWrapper(conn, row_factory=self._sqlite_row_factory)

    def test_connection(self, config: dict) -> tuple[bool, str]:
        """Test koneksi SQLite."""
        try:
            conn = self.connect(config)
            conn.execute("SELECT 1").fetchone()
            conn.close()
            return True, f"Koneksi SQLite berhasil: {config.get('path')}"
        except Exception as exc:
            return False, f"{type(exc).__name__}: {exc}"

    @staticmethod
    def _sqlite_row_factory(row, description) -> dict:
        """Row factory untuk SQLite — return dict.
        Signature diselaraskan dengan CursorWrapper._row_factory:
        dipanggil sebagai _row_factory(row, description).
        """
        if description is None:
            return {"value": row[0]} if row else {}
        columns = [desc[0] for desc in description]
        return dict(zip(columns, row))

    def placeholder(self) -> str:
        return "?"

    def supports_pragma(self) -> bool:
        return True

    def supports_autoincrement(self) -> bool:
        return True