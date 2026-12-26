"""Microsoft SQL Server backend implementation.

Memerlukan: pip install pyodbc
Driver: ODBC Driver 18 for SQL Server (atau versi lain)
"""
from __future__ import annotations

import re

from .base import ConnectionWrapper, DatabaseBackend

# [AUDIT-FIX 2026-12-24] Pola DDL di models/database.py:SCHEMA yang tidak
# dikenal T-SQL dan HARUS disesuaikan sebelum dieksekusi ke SQL Server:
#   1) "INTEGER PRIMARY KEY AUTOINCREMENT" -> T-SQL pakai IDENTITY(1,1).
#   2) "CREATE INDEX IF NOT EXISTS <name>\nON <table>(<cols>);" -- T-SQL
#      tidak mendukung klausa IF NOT EXISTS pada CREATE INDEX sama
#      sekali; harus dibungkus guard manual via sys.indexes.
_SQLITE_AUTOINCREMENT = "INTEGER PRIMARY KEY AUTOINCREMENT"
_SQLSERVER_IDENTITY = "INT IDENTITY(1,1) PRIMARY KEY"

_CREATE_INDEX_IF_NOT_EXISTS_RE = re.compile(
    r"CREATE INDEX IF NOT EXISTS\s+(\w+)\s*\n\s*ON\s+(\w+)\(([^)]+)\)\s*;",
    re.IGNORECASE,
)


class SQLServerBackend(DatabaseBackend):
    """SQL Server backend via pyodbc."""
    name = "sqlserver"

    def connect(self, config: dict) -> ConnectionWrapper:
        """Buat koneksi SQL Server.

        Config:
            driver: ODBC driver name (default: ODBC Driver 18 for SQL Server)
            server: server name/IP (wajib)
            database: database name (wajib)
            username: username (opsional jika trusted_connection=True)
            password: password (opsional jika trusted_connection=True)
            trusted_connection: gunakan Windows auth (default: False)
            encrypt: encrypt connection (default: yes)
            trust_server_certificate: trust server cert (default: yes)
            timeout: timeout koneksi dalam detik (default: 30)
        """
        try:
            import pyodbc
        except ImportError:
            raise ImportError(
                "pyodbc belum terinstall. Jalankan: pip install pyodbc"
            )

        conn_str = self._build_connection_string(config)
        timeout = int(config.get("timeout", 30))
        conn = pyodbc.connect(conn_str, timeout=timeout)
        return ConnectionWrapper(conn, row_factory=self._pyodbc_row_factory)

    def test_connection(self, config: dict) -> tuple[bool, str]:
        """Test koneksi SQL Server."""
        try:
            conn = self.connect(config)
            conn.execute("SELECT 1").fetchone()
            conn.close()
            server = config.get("server", "")
            database = config.get("database", "")
            return True, f"Koneksi SQL Server berhasil: {server} / {database}"
        except Exception as exc:
            return False, f"{type(exc).__name__}: {exc}"

    def placeholder(self) -> str:
        """SQL Server (pyodbc) pakai '?' seperti SQLite."""
        return "?"

    # [AUDIT-FIX 2026-12-24] Lihat penjelasan regex/konstanta di atas.
    # Ini yang membuat initialize() (dipanggil tombol "Connect" di
    # Pengaturan) tidak lagi gagal karena sintaks DDL SQLite mentah.
    def adapt_schema_sql(self, schema_sql: str) -> str:
        schema_sql = schema_sql.replace(
            _SQLITE_AUTOINCREMENT, _SQLSERVER_IDENTITY
        )

        def _guard_index(match: "re.Match") -> str:
            name, table, cols = match.group(1), match.group(2), match.group(3)
            return (
                f"IF NOT EXISTS (SELECT 1 FROM sys.indexes "
                f"WHERE name = N'{name}')\n"
                f"CREATE INDEX {name} ON {table}({cols});"
            )

        return _CREATE_INDEX_IF_NOT_EXISTS_RE.sub(_guard_index, schema_sql)

    # [AUDIT-FIX 2026-12-24] Pengganti PRAGMA table_info (SQLite-only)
    # yang dipakai models/database.py untuk deteksi kolom lama saat
    # migrasi otomatis (_ensure_schema_columns).
    def existing_columns(self, conn, table: str) -> set:
        rows = conn.execute(
            "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
            "WHERE TABLE_NAME = ?",
            (table,),
        )
        return {row["COLUMN_NAME"] for row in rows}

    # [AUDIT-FIX 2026-12-24] T-SQL: "ALTER TABLE t ADD c TYPE" -- TANPA
    # kata kunci "COLUMN" (beda dengan SQLite/MySQL yang menerima kata
    # kunci "COLUMN" sebagai opsional).
    def add_column_sql(self, table: str, column: str, ddl: str) -> str:
        return f"ALTER TABLE {table} ADD {column} {ddl}"

    @staticmethod
    def _build_connection_string(config: dict) -> str:
        """Build ODBC connection string."""
        driver = config.get("driver", "ODBC Driver 18 for SQL Server")
        server = config.get("server", "")
        database = config.get("database", "")

        if not server or not database:
            raise ValueError("Server dan database SQL Server wajib diisi")

        parts = [
            f"DRIVER={{{driver}}}",
            f"SERVER={server}",
            f"DATABASE={database}",
        ]

        if config.get("trusted_connection"):
            parts.append("Trusted_Connection=yes")
        else:
            username = config.get("username", "")
            password = config.get("password", "")
            if username:
                parts.append(f"UID={username}")
            if password:
                parts.append(f"PWD={password}")

        parts.append(f"Encrypt={config.get('encrypt', 'yes')}")
        parts.append(
            f"TrustServerCertificate="
            f"{config.get('trust_server_certificate', 'yes')}"
        )
        parts.append(f"Connection Timeout={config.get('timeout', 30)}")

        return ";".join(parts)

    @staticmethod
    def _pyodbc_row_factory(row, description) -> dict:
        """Row factory untuk pyodbc — return dict.

        Signature diselaraskan dengan CursorWrapper._row_factory:
        dipanggil sebagai _row_factory(row, description).
        """
        if description is None:
            return {"value": row[0] if row else None}
        columns = [desc[0] for desc in description]
        return dict(zip(columns, row))