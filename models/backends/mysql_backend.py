"""MySQL / MariaDB backend implementation.
Memerlukan: pip install pymysql
"""
from __future__ import annotations

from .base import ConnectionWrapper, DatabaseBackend


class MySQLBackend(DatabaseBackend):
    """MySQL backend via pymysql."""
    name = "mysql"

    def connect(self, config: dict) -> ConnectionWrapper:
        """Buat koneksi MySQL."""
        try:
            import pymysql
            import pymysql.cursors
        except ImportError:
            raise ImportError(
                "pymysql belum terinstall. Jalankan: pip install pymysql"
            )

        host = config.get("host", "")
        database = config.get("database", "")
        if not host or not database:
            raise ValueError("Host dan database MySQL wajib diisi")

        conn = pymysql.connect(
            host=host,
            port=int(config.get("port", 3306)),
            user=config.get("username", ""),
            password=config.get("password", ""),
            database=database,
            charset=config.get("charset", "utf8mb4"),
            cursorclass=pymysql.cursors.DictCursor,
            connect_timeout=int(config.get("timeout", 30)),
            autocommit=False,
        )
        return ConnectionWrapper(conn, row_factory=self._mysql_row_factory)

    def test_connection(self, config: dict) -> tuple[bool, str]:
        """Test koneksi MySQL."""
        try:
            conn = self.connect(config)
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
            conn.close()
            host = config.get("host", "")
            database = config.get("database", "")
            return True, f"Koneksi MySQL berhasil: {host} / {database}"
        except Exception as exc:
            return False, f"{type(exc).__name__}: {exc}"

    def placeholder(self) -> str:
        """MySQL pakai '%s' untuk parameter."""
        return "%s"

    def normalize_sql(self, sql: str) -> str:
        """Konversi placeholder dari '?' (SQLite) ke '%s' (MySQL)."""
        return sql.replace("?", "%s")

    @staticmethod
    def _mysql_row_factory(row, description) -> dict:
        """Row factory untuk pymysql DictCursor - return dict.
        Karena pymysql.cursors.DictCursor sudah mengembalikan dict,
        kita kembalikan apa adanya jika row sudah bertipe dict.
        """
        if isinstance(row, dict):
            return row
        if description is None:
            return {"value": row[0]} if row else {}
        columns = [desc[0] for desc in description]
        return dict(zip(columns, row))