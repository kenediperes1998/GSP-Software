"""Abstract base class untuk database backend.

Semua backend harus mengimplementasikan interface ini agar bisa dipakai
oleh `Database` class dan `ConnectionManager`.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class ConnectionWrapper:
    """Wrapper untuk connection object agar API-nya konsisten.

    Semua backend harus expose method yang sama:
    - execute(sql, params) -> cursor
    - fetchone() -> dict-like | None
    - fetchall() -> list[dict-like]
    - commit()
    - rollback()
    - close()
    - cursor() -> cursor
    - lastrowid -> int | None (untuk INSERT)
    - is_closed -> bool (status koneksi, dipakai façade untuk reconnect)
    """

    def __init__(self, conn: Any, row_factory=None):
        self._conn = conn
        self._row_factory = row_factory
        self._lastrowid = None
        self._closed = False

    def execute(self, sql: str, params: tuple = ()) -> "CursorWrapper":
        """Eksekusi SQL dengan parameter."""
        cursor = self._conn.cursor()
        try:
            cursor.execute(sql, params or ())
            # Simpan lastrowid untuk INSERT (SQLite & MySQL)
            if hasattr(cursor, "lastrowid"):
                self._lastrowid = cursor.lastrowid
            elif hasattr(self._conn, "lastrowid"):
                self._lastrowid = self._conn.lastrowid
            return CursorWrapper(cursor, self._row_factory)
        except Exception:
            cursor.close()
            raise

    def executemany(self, sql: str, params_list: list) -> None:
        """Eksekusi SQL dengan banyak parameter."""
        cursor = self._conn.cursor()
        try:
            cursor.executemany(sql, params_list)
        finally:
            cursor.close()

    def executescript(self, script: str) -> None:
        """Eksekusi multiple SQL statements (SQLite-specific, fallback untuk lainnya)."""
        # Default: split by ';' dan execute satu per satu
        # Backend bisa override jika perlu
        for stmt in script.split(";"):
            stmt = stmt.strip()
            if stmt:
                self.execute(stmt)

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        # try/finally: flag tetap benar walau driver melempar saat close,
        # supaya façade tidak menyimpan wrapper closed yang dianggap hidup.
        try:
            self._conn.close()
        finally:
            self._closed = True

    @property
    def is_closed(self) -> bool:
        """True bila koneksi sudah ditutup (mis. oleh __exit__)."""
        return self._closed

    def cursor(self) -> "CursorWrapper":
        return CursorWrapper(self._conn.cursor(), self._row_factory)

    @property
    def lastrowid(self) -> int | None:
        return self._lastrowid

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            self.rollback()
        else:
            self.commit()
        self.close()


class CursorWrapper:
    """Wrapper untuk cursor agar return dict-like rows.

    Mendukung protokol iterator Python (PEP 249 DB-API 2.0) sehingga
    kode existing seperti ``for row in cursor.execute(...)`` tetap bekerja.
    """

    def __init__(self, cursor: Any, row_factory=None):
        self._cursor = cursor
        self._row_factory = row_factory

    def execute(self, sql: str, params: tuple = ()) -> "CursorWrapper":
        self._cursor.execute(sql, params or ())
        return self

    def executemany(self, sql: str, params_list: list) -> None:
        self._cursor.executemany(sql, params_list)

    def fetchone(self) -> dict | None:
        row = self._cursor.fetchone()
        if row is None:
            return None
        if self._row_factory:
            return self._row_factory(row, self._cursor.description)
        return self._default_row_factory(row, self._cursor.description)

    def fetchall(self) -> list[dict]:
        rows = self._cursor.fetchall()
        if self._row_factory:
            return [self._row_factory(row, self._cursor.description) for row in rows]
        return [self._default_row_factory(row, self._cursor.description) for row in rows]

    def fetchmany(self, size: int = None) -> list[dict]:
        if size is None:
            rows = self._cursor.fetchmany()
        else:
            rows = self._cursor.fetchmany(size)
        if self._row_factory:
            return [self._row_factory(row, self._cursor.description) for row in rows]
        return [self._default_row_factory(row, self._cursor.description) for row in rows]

    @staticmethod
    def _default_row_factory(row: tuple, description: tuple) -> dict:
        """Convert (tuple, description) ke dict."""
        if description is None:
            return dict(row) if isinstance(row, dict) else {"value": row[0]}
        columns = [desc[0] for desc in description]
        return dict(zip(columns, row))

    @property
    def lastrowid(self) -> int | None:
        return getattr(self._cursor, "lastrowid", None)

    @property
    def rowcount(self) -> int:
        return getattr(self._cursor, "rowcount", -1)

    def close(self) -> None:
        self._cursor.close()

    # ============================================================
    # Iterator protocol (PEP 249) — agar ``for row in cursor:`` bekerja
    # ============================================================
    def __iter__(self):
        """Return self sebagai iterator."""
        return self

    def __next__(self):
        """Return baris berikutnya, atau raise StopIteration."""
        row = self.fetchone()
        if row is None:
            raise StopIteration
        return row


class DatabaseBackend(ABC):
    """Abstract base class untuk database backend.

    Setiap backend harus implementasikan:
    - name: nama backend (sqlite, sqlserver, mysql, postgres)
    - connect(config): buat connection
    - test_connection(config): test koneksi, return (success, message)
    - placeholder(): karakter placeholder untuk parameter (?, %s, dll)
    - normalize_sql(sql): konversi SQL dari SQLite ke backend-specific
    """

    name: str = ""

    @abstractmethod
    def connect(self, config: dict) -> ConnectionWrapper:
        """Buat connection ke database.

        Args:
            config: konfigurasi backend (path, host, port, username, password, dll)

        Returns:
            ConnectionWrapper yang siap dipakai
        """
        pass

    @abstractmethod
    def test_connection(self, config: dict) -> tuple[bool, str]:
        """Test koneksi ke database.

        Args:
            config: konfigurasi backend

        Returns:
            (success, message): tuple boolean dan pesan error/sukses
        """
        pass

    @abstractmethod
    def placeholder(self) -> str:
        """Karakter placeholder untuk parameter.

        Returns:
            '?' untuk SQLite/SQL Server, '%s' untuk MySQL/PostgreSQL
        """
        pass

    def normalize_sql(self, sql: str) -> str:
        """Konversi SQL dari SQLite ke backend-specific.

        Default: no-op (backend yang sama dengan SQLite).
        Backend lain bisa override untuk konversi placeholder, fungsi, dll.
        """
        return sql

    # [AUDIT-FIX 2026-12-24] Ditambahkan karena models/database.py.initialize()
    # sebelumnya menjalankan SCHEMA (DDL) SQLite mentah ke backend apa pun --
    # gagal di SQL Server (keyword AUTOINCREMENT & 'CREATE INDEX IF NOT
    # EXISTS' tidak dikenal T-SQL). Default no-op: SQLite tidak berubah.
    def adapt_schema_sql(self, schema_sql: str) -> str:
        """Sesuaikan teks DDL skema (CREATE TABLE/INDEX) ke dialek backend.

        Default: no-op (dialek sama dengan SQLite, yaitu SQLite sendiri).
        Backend lain WAJIB override jika sintaks SQLite di SCHEMA tidak
        kompatibel (lihat SQLServerBackend.adapt_schema_sql).
        """
        return schema_sql

    # [AUDIT-FIX 2026-12-24] Pengganti portable untuk
    # `PRAGMA table_info(table)` yang sebelumnya dipanggil langsung di
    # models/database.py._existing_columns -- PRAGMA adalah perintah
    # khusus SQLite, tidak dikenal SQL Server/MySQL/PostgreSQL.
    def existing_columns(self, conn, table: str) -> set:
        """Daftar nama kolom yang sudah ada di `table` (untuk migrasi).

        Default (SQLite): PRAGMA table_info. Backend lain WAJIB override
        dengan query introspeksi skema masing-masing (mis. SQL Server
        pakai INFORMATION_SCHEMA.COLUMNS).
        """
        return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}

    # [AUDIT-FIX 2026-12-24] Pengganti portable untuk literal
    # f"ALTER TABLE {table} ADD COLUMN {column} {ddl}" di
    # models/database.py._ensure_schema_columns -- kata kunci "COLUMN"
    # pada ALTER TABLE ADD tidak valid di T-SQL (SQL Server).
    def add_column_sql(self, table: str, column: str, ddl: str) -> str:
        """SQL untuk menambah satu kolom migrasi ke `table`.

        Default (SQLite): "ALTER TABLE t ADD COLUMN c ddl".
        """
        return f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"

    def supports_pragma(self) -> bool:
        """Apakah backend mendukung PRAGMA (SQLite-specific)?"""
        return False

    def supports_autoincrement(self) -> bool:
        """Apakah backend mendukung AUTOINCREMENT keyword?"""
        return False