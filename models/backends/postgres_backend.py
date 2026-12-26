"""PostgreSQL backend implementation.
Memerlukan: pip install psycopg2-binary
"""
from __future__ import annotations

from .base import ConnectionWrapper, DatabaseBackend


class PostgreSQLBackend(DatabaseBackend):
    """PostgreSQL backend via psycopg2."""
    name = "postgres"

    def connect(self, config: dict) -> ConnectionWrapper:
        """Buat koneksi PostgreSQL."""
        try:
            import psycopg2
        except ImportError:
            raise ImportError(
                "psycopg2 belum terinstall. "
                "Jalankan: pip install psycopg2-binary"
            )

        host = config.get("host", "")
        database = config.get("database", "")
        if not host or not database:
            raise ValueError("Host dan database PostgreSQL wajib diisi")

        conn = psycopg2.connect(
            host=host,
            port=int(config.get("port", 5432)),
            user=config.get("username", ""),
            password=config.get("password", ""),
            dbname=database,
            connect_timeout=int(config.get("timeout", 30)),
        )
        conn.autocommit = False
        return ConnectionWrapper(conn, row_factory=self._psycopg_row_factory)

    def test_connection(self, config: dict) -> tuple[bool, str]:
        """Test koneksi PostgreSQL."""
        try:
            conn = self.connect(config)
            cur = conn.cursor()
            cur.execute("SELECT 1")
            cur.fetchone()
            cur.close()
            conn.close()
            host = config.get("host", "")
            database = config.get("database", "")
            return True, f"Koneksi PostgreSQL berhasil: {host} / {database}"
        except Exception as exc:
            return False, f"{type(exc).__name__}: {exc}"

    def placeholder(self) -> str:
        """PostgreSQL pakai '%s' untuk parameter."""
        return "%s"

    def normalize_sql(self, sql: str) -> str:
        """Konversi placeholder dari '?' (SQLite) ke '%s' (PostgreSQL)."""
        return sql.replace("?", "%s")

    @staticmethod
    def _psycopg_row_factory(row, description) -> dict:
        """Row factory untuk psycopg2 - return dict.
        Signature diselaraskan dengan CursorWrapper._row_factory.
        """
        if description is None:
            return {"value": row[0] if row else None}
        columns = [desc[0] for desc in description]
        return dict(zip(columns, row))