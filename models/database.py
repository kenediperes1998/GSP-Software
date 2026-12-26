"""Lapisan akses data GSP ERP — façade multi-backend.
[AUDIT-FIX 2026-12-14 v2]
[AUDIT-FIX 2026-12-19] Tambah DatabaseFactory (saran 1.7) untuk
thread-safe instantiation di base_form.py post/report.
"""
from __future__ import annotations
import datetime
import hashlib
import sqlite3
from decimal import Decimal
from config import SQLITE_PATH, get_backend_config
from models.backend_factory import get_backend

DatabaseError = sqlite3.Error
IntegrityError = sqlite3.IntegrityError

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    username        TEXT UNIQUE NOT NULL,
    password_hash   TEXT NOT NULL,
    full_name       TEXT,
    display_name    TEXT,
    email           TEXT,
    department      TEXT,
    phone           TEXT,
    role            TEXT NOT NULL DEFAULT 'Admin',
    active          INTEGER NOT NULL DEFAULT 1,
    created_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS accounts (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    account_code    TEXT UNIQUE NOT NULL,
    account_name    TEXT NOT NULL,
    account_type    TEXT NOT NULL,
    active          INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS taxes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    code            TEXT UNIQUE NOT NULL,
    name            TEXT NOT NULL,
    rate            REAL NOT NULL DEFAULT 0,
    account_gl      TEXT NOT NULL,
    active          INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS warehouses (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    warehouse_code  TEXT UNIQUE NOT NULL,
    warehouse_name  TEXT NOT NULL,
    location        TEXT,
    active          INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    item_code       TEXT UNIQUE NOT NULL,
    item_name       TEXT NOT NULL,
    alias           TEXT,
    item_group      TEXT,
    brand           TEXT,
    default_warehouse TEXT,
    uom             TEXT DEFAULT 'PCS',
    last_purchase   REAL DEFAULT 0,
    sales_price     REAL DEFAULT 0,
    cost_method     TEXT DEFAULT 'average',
    non_stock       INTEGER NOT NULL DEFAULT 0,
    assembly        INTEGER NOT NULL DEFAULT 0,
    active          INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS partners (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    partner_type    TEXT NOT NULL,
    partner_code    TEXT NOT NULL,
    partner_name    TEXT NOT NULL,
    contact         TEXT,
    email           TEXT,
    phone           TEXT,
    tax_number      TEXT,
    credit_limit    REAL DEFAULT 0,
    credit_term     INTEGER DEFAULT 0,
    address         TEXT,
    active          INTEGER NOT NULL DEFAULT 1,
    UNIQUE(partner_type, partner_code)
);
CREATE TABLE IF NOT EXISTS documents (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    document_number TEXT NOT NULL,
    document_type   TEXT NOT NULL,
    document_date   TEXT NOT NULL,
    partner_code    TEXT,
    warehouse_code  TEXT,
    reference_number TEXT,
    due_date        TEXT,
    status          TEXT NOT NULL DEFAULT 'draft',
    subtotal        REAL DEFAULT 0,
    discount        REAL DEFAULT 0,
    tax             REAL DEFAULT 0,
    tax_code        TEXT,
    net_total       REAL DEFAULT 0,
    created_by      TEXT,
    created_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    posted_at       TEXT,
    UNIQUE(document_type, document_number)
);
CREATE TABLE IF NOT EXISTS document_lines (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id     INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    item_code       TEXT NOT NULL,
    item_name       TEXT,
    quantity        REAL NOT NULL DEFAULT 0,
    uom             TEXT,
    unit_price      REAL NOT NULL DEFAULT 0,
    discount        REAL DEFAULT 0,
    discount_percent REAL DEFAULT 0,
    tax             REAL DEFAULT 0,
    line_total      REAL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS stock_movements (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    item_code       TEXT NOT NULL,
    item_name       TEXT,
    warehouse_code  TEXT NOT NULL,
    movement_date   TEXT NOT NULL,
    source_document TEXT,
    source_type     TEXT,
    quantity_in     REAL DEFAULT 0,
    quantity_out    REAL DEFAULT 0,
    unit_cost       REAL DEFAULT 0,
    description     TEXT
);
CREATE TABLE IF NOT EXISTS journal_entries (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_number    TEXT,
    entry_date      TEXT NOT NULL,
    description     TEXT,
    source_document TEXT,
    source_type     TEXT,
    created_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS journal_lines (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_id        INTEGER NOT NULL REFERENCES journal_entries(id) ON DELETE CASCADE,
    account_code    TEXT NOT NULL,
    partner_code    TEXT,
    debit           REAL DEFAULT 0,
    credit          REAL DEFAULT 0,
    description     TEXT
);
CREATE TABLE IF NOT EXISTS payments (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    payment_number  TEXT NOT NULL,
    payment_type    TEXT NOT NULL,
    payment_date    TEXT NOT NULL,
    partner_code    TEXT,
    invoice_number  TEXT,
    cash_account    TEXT,
    offset_account  TEXT,
    amount          REAL NOT NULL DEFAULT 0,
    description     TEXT,
    created_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(payment_type, payment_number)
);
CREATE TABLE IF NOT EXISTS item_boms (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    output_item_code TEXT NOT NULL,
    component_item_code TEXT NOT NULL,
    quantity        REAL NOT NULL,
    uom             TEXT,
    active          INTEGER NOT NULL DEFAULT 1,
    UNIQUE(output_item_code, component_item_code)
);
CREATE TABLE IF NOT EXISTS audit_logs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    username        TEXT,
    action          TEXT NOT NULL,
    entity          TEXT,
    entity_id       TEXT,
    detail          TEXT,
    created_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS sequences (
    name            TEXT PRIMARY KEY,
    prefix          TEXT,
    current_value   INTEGER NOT NULL DEFAULT 0,
    reset_year      INTEGER,
    reset_month     INTEGER
);
CREATE INDEX IF NOT EXISTS idx_documents_type_date
ON documents(document_type, document_date);
CREATE INDEX IF NOT EXISTS idx_document_lines_doc
ON document_lines(document_id);
CREATE INDEX IF NOT EXISTS idx_stock_movements_item
ON stock_movements(item_code, warehouse_code);
CREATE INDEX IF NOT EXISTS idx_journal_lines_entry
ON journal_lines(entry_id);
CREATE INDEX IF NOT EXISTS idx_journal_lines_account
ON journal_lines(account_code);
"""

DEFAULT_ACCOUNTS = [
    ("1000", "Cash", "Asset"),
    ("1100", "Accounts Receivable", "Asset"),
    ("1200", "Inventory", "Asset"),
    ("1250", "Work in Process", "Asset"),
    ("1300", "PPN Masukan", "Asset"),
    ("2000", "Accounts Payable", "Liability"),
    ("2100", "GRNI", "Liability"),
    ("2200", "PPN Keluaran", "Liability"),
    ("4000", "Sales Revenue", "Revenue"),
    ("5000", "Cost of Goods Sold", "Expense"),
]

DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "admin123"
DEFAULT_ADMIN_FULLNAME = "Administrator"
DEFAULT_ADMIN_ROLE = "Admin"


# ============================================================================
# Utilities
# ============================================================================
def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def _hash_password_modern(password: str) -> str:
    try:
        from security.password import hash_password as _sp_hash
        return _sp_hash(password)
    except ImportError:
        return _hash_password(password)


def _parse_date(value) -> str:
    if not value:
        return datetime.date.today().isoformat()
    text = str(value).strip()
    for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError(f"Format tanggal tidak dikenali: {value}")


def _dec(value) -> Decimal:
    if value in (None, ""):
        return Decimal("0")
    return Decimal(str(value))


# ============================================================================
# [BARU saran 1.7] DatabaseFactory — thread-safe, multi-backend
# ============================================================================
class DatabaseFactory:
    """Factory untuk membuat instance Database di thread baru.
    Setiap pemanggilan membaca konfigurasi segar dari settings/config.py
    sehingga password tidak di-cache di objek global.
    Saran 1.7: "Buat factory: DatabaseFactory.from_settings(settings)
    yang mengembalikan instance Database dengan konfigurasi lengkap."
    """

    @staticmethod
    def from_settings(settings: dict | None = None) -> "Database":
        """Bangun Database dari settings (dict dari settings.json) + config.py.
        Dipakai thread post/report di base_form.py.
        """
        from config import DB_BACKEND, get_backend_config
        backend = DB_BACKEND
        if settings and isinstance(settings, dict):
            backend = settings.get("db_backend", backend) or backend
        if backend not in ("sqlite", "sqlserver", "mysql", "postgres"):
            backend = "sqlite"
        config = get_backend_config(backend, settings)
        return Database(backend=backend, config=config)

    @staticmethod
    def from_path(path: str, timeout: int = 30) -> "Database":
        """Backward-compat: SQLite via path (untuk caller lama)."""
        return Database(
            backend="sqlite",
            config={"path": path, "timeout": int(timeout)},
        )


# ============================================================================
# Database façade
# ============================================================================
class Database:
    _DOC_PREFIX = {
        "Purchase Order": "PO",
        "Goods Received Note": "GRN",
        "Purchase Invoice": "PI",
        "Direct Purchase": "DP",
        "Purchase Return": "PR",
        "Purchase Payment": "PP",
        "Pre-SO Header": "PSO",
        "Pre-SO Detail": "PSOD",
        "Sales Order": "SO",
        "Delivery Order": "DO",
        "Sales Invoice": "SI",
        "Direct Sales": "DS",
        "Sales Return": "SR",
        "Sales Receipt": "RCV",
        "Production / Work Order": "WO",
        "Work Order with Sales": "WOS",
        "Cash & Bank Payment": "CBP",
        "Cash & Bank Deposit": "CBD",
    }
    _SOURCE_MAP = {
        "Goods Received Note": "Purchase Order",
        "Purchase Invoice": "Goods Received Note",
        "Purchase Return": "Purchase Invoice",
        "Delivery Order": "Sales Order",
        "Sales Invoice": "Delivery Order",
        "Sales Return": "Sales Invoice",
    }
    _MASTER_TABLES = {"items", "partners", "warehouses"}

    _MIGRATION_COLUMNS = {
        "users": {
            "full_name": "TEXT", "display_name": "TEXT", "email": "TEXT",
            "department": "TEXT", "phone": "TEXT", "pin_hash": "TEXT",
            "role": "TEXT NOT NULL DEFAULT 'Admin'",
            "active": "INTEGER NOT NULL DEFAULT 1", "created_at": "TEXT",
        },
        "accounts": {"active": "INTEGER NOT NULL DEFAULT 1"},
        "warehouses": {
            "location": "TEXT", "active": "INTEGER NOT NULL DEFAULT 1",
        },
        "items": {
            "alias": "TEXT", "item_group": "TEXT", "brand": "TEXT",
            "default_warehouse": "TEXT", "uom": "TEXT DEFAULT 'PCS'",
            "last_purchase": "REAL DEFAULT 0", "sales_price": "REAL DEFAULT 0",
            "cost_method": "TEXT DEFAULT 'average'",
            "non_stock": "INTEGER NOT NULL DEFAULT 0",
            "assembly": "INTEGER NOT NULL DEFAULT 0",
            "active": "INTEGER NOT NULL DEFAULT 1",
        },
        "partners": {
            "contact": "TEXT", "email": "TEXT", "phone": "TEXT",
            "tax_number": "TEXT", "credit_limit": "REAL DEFAULT 0",
            "credit_term": "INTEGER DEFAULT 0", "address": "TEXT",
            "active": "INTEGER NOT NULL DEFAULT 1",
        },
        "documents": {
            "partner_code": "TEXT", "warehouse_code": "TEXT",
            "reference_number": "TEXT", "due_date": "TEXT",
            "status": "TEXT NOT NULL DEFAULT 'draft'",
            "subtotal": "REAL DEFAULT 0", "discount": "REAL DEFAULT 0",
            "tax": "REAL DEFAULT 0", "tax_code": "TEXT",
            "net_total": "REAL DEFAULT 0", "created_by": "TEXT",
            "created_at": "TEXT", "posted_at": "TEXT",
        },
        "document_lines": {
            "item_name": "TEXT", "discount": "REAL DEFAULT 0",
            "discount_percent": "REAL DEFAULT 0", "tax": "REAL DEFAULT 0",
            "line_total": "REAL DEFAULT 0",
        },
        "stock_movements": {
            "item_name": "TEXT", "source_type": "TEXT", "description": "TEXT",
        },
    }

    def __init__(
        self,
        path: str | None = None,
        backend: str | None = None,
        config: dict | None = None,
    ):
        self.backend_name = backend or "sqlite"
        self.backend = get_backend(self.backend_name)
        if config is None:
            if self.backend_name == "sqlite":
                config = {"path": path or SQLITE_PATH, "timeout": 30}
            else:
                config = get_backend_config(self.backend_name)
        self.config = config
        self.path = config.get("path", path or SQLITE_PATH)
        self.connection = None

    def _conn(self):
        if self.connection is None or self.connection.is_closed:
            self.connection = self.backend.connect(self.config)
        return self.connection

    def close(self):
        if self.connection is not None:
            try:
                self.connection.close()
            except Exception:
                pass
        self.connection = None

    def connect(self):
        return self._conn()

    def _existing_columns(self, conn, table: str) -> set:
        # [AUDIT-FIX 2026-12-24] Sebelumnya: @staticmethod yang menjalankan
        # "PRAGMA table_info(table)" langsung -- SQLite-only, bikin
        # initialize() gagal di SQL Server (PRAGMA tidak dikenal T-SQL).
        # Sekarang didelegasikan ke backend.existing_columns() yang
        # masing-masing backend implementasikan dengan query introspeksi
        # skemanya sendiri (lihat models/backends/base.py & sqlserver_backend.py).
        return self.backend.existing_columns(conn, table)

    def _ensure_schema_columns(self, conn) -> list:
        added = []
        for table, columns in self._MIGRATION_COLUMNS.items():
            existing = self._existing_columns(conn, table)
            if not existing:
                continue
            for column, ddl in columns.items():
                if column in existing:
                    continue
                try:
                    # [AUDIT-FIX 2026-12-24] Sebelumnya literal
                    # f"ALTER TABLE {table} ADD COLUMN {column} {ddl}" --
                    # kata kunci "COLUMN" tidak valid di T-SQL (SQL Server).
                    # Sekarang sintaksnya ditentukan per backend.
                    conn.execute(self.backend.add_column_sql(table, column, ddl))
                    added.append(f"{table}.{column}")
                except Exception as exc:
                    # [AUDIT-FIX 2026-12-24] Sebelumnya hanya menangkap
                    # sqlite3.OperationalError -- error dari pyodbc/pymysql/
                    # psycopg2 BUKAN subclass itu, jadi tidak tertangkap dan
                    # akan membatalkan seluruh initialize(). Diperluas ke
                    # Exception generik; perilaku tetap sama (skip & log).
                    print(f"[WARN] gagal menambah kolom {table}.{column}: {exc}")
        return added

    def initialize(self):
        conn = self._conn()
        try:
            # [AUDIT-FIX 2026-12-24] ROOT CAUSE koneksi SQL Server gagal:
            # SCHEMA ditulis murni dialek SQLite (AUTOINCREMENT,
            # "CREATE INDEX IF NOT EXISTS" -- keduanya invalid di T-SQL).
            # conn.executescript() sebelumnya menjalankan SCHEMA tanpa
            # penyesuaian apa pun, jadi gagal persis di langkah pertama
            # initialize() -- yaitu saat tombol "Connect" diklik di
            # Pengaturan. adapt_schema_sql() menerjemahkan teks DDL ini
            # ke dialek backend aktif sebelum dieksekusi (no-op untuk
            # SQLite, lihat base.py).
            conn.executescript(self.backend.adapt_schema_sql(SCHEMA))
            migrated = self._ensure_schema_columns(conn)
            if migrated:
                print(f"[OK] Migrasi {len(migrated)} kolom: {migrated}")
            for code, name, typ in DEFAULT_ACCOUNTS:
                conn.execute(
                    "INSERT INTO accounts "
                    "(account_code, account_name, account_type, active) "
                    "SELECT ?, ?, ?, 1 WHERE NOT EXISTS "
                    "(SELECT 1 FROM accounts WHERE account_code = ?)",
                    (code, name, typ, code),
                )
            for code, name, rate, account_gl in (
                ("PPN_OUT", "PPN Keluaran", 11.0, "2200"),
                ("PPN_IN", "PPN Masukan", 11.0, "1300"),
            ):
                conn.execute(
                    "INSERT INTO taxes (code, name, rate, account_gl, active) "
                    "SELECT ?, ?, ?, ?, 1 WHERE NOT EXISTS "
                    "(SELECT 1 FROM taxes WHERE code=?)",
                    (code, name, rate, account_gl, code),
                )
            exists = conn.execute(
                "SELECT id FROM users WHERE username = ?",
                (DEFAULT_ADMIN_USERNAME,),
            ).fetchone()
            if exists is None:
                conn.execute(
                    "INSERT INTO users "
                    "(username, password_hash, full_name, role, active) "
                    "VALUES (?, ?, ?, ?, 1)",
                    (
                        DEFAULT_ADMIN_USERNAME,
                        _hash_password_modern(DEFAULT_ADMIN_PASSWORD),
                        DEFAULT_ADMIN_FULLNAME,
                        DEFAULT_ADMIN_ROLE,
                    ),
                )
            conn.commit()
        except Exception:  # [AUDIT-FIX 2026-12-24] sebelumnya sqlite3.Error; diperluas agar pyodbc/pymysql/psycopg2 Error juga memicu rollback
            conn.rollback()
            raise

    @staticmethod
    def _check_password(password: str, stored: str) -> bool:
        if not stored:
            return False
        try:
            from security.password import verify_password as _sp_verify
            if _sp_verify(password, stored):
                return True
        except Exception:
            pass
        encoded = password.encode("utf-8")
        candidates = {
            64: hashlib.sha256(encoded).hexdigest(),
            40: hashlib.sha1(encoded).hexdigest(),
            32: hashlib.md5(encoded).hexdigest(),
        }
        return stored == candidates.get(len(stored), "")

    def authenticate_user(self, username: str, password: str):
        return self.authenticate(username, password)

    def authenticate(self, username: str, password: str):
        row = self.fetchone(
            "SELECT id, username, role, display_name, full_name, "
            "email, department, phone, password_hash "
            "FROM users WHERE username = ? AND active = 1",
            ((username or "").strip(),),
        )
        if row is None:
            return None
        if not self._check_password(password, row["password_hash"]):
            return None
        self._maybe_rehash_password(
            row["username"], password, row["password_hash"]
        )
        return {
            "id": row["id"], "username": row["username"], "role": row["role"],
            "display_name": row["display_name"], "full_name": row["full_name"],
            "email": row["email"], "department": row["department"],
            "phone": row["phone"],
        }

    def _maybe_rehash_password(
        self, username: str, plain_password: str, current_hash: str,
    ) -> None:
        if not current_hash:
            return
        try:
            from security.password import hash_password as _sp_hash
            from security.password import needs_rehash
        except ImportError:
            return
        if not needs_rehash(current_hash):
            return
        new_hash = _sp_hash(plain_password)
        if new_hash == current_hash:
            return
        try:
            conn = self._conn()
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE username = ?",
                (new_hash, username),
            )
            conn.commit()
        except Exception as exc:  # [AUDIT-FIX 2026-12-24] sebelumnya sqlite3.Error; diperluas agar error pyodbc/pymysql/psycopg2 juga tertangani (hanya log, tidak kritikal)
            print(f"[WARN] rehash gagal untuk '{username}': {exc}")

    def verify_password(self, username: str, password: str) -> bool:
        row = self.fetchone(
            "SELECT password_hash FROM users WHERE username = ? AND active = 1",
            ((username or "").strip(),),
        )
        if row is None:
            return False
        return self._check_password(password, row["password_hash"])

    def create_user(self, username, password, full_name="", role="Admin"):
        username = (username or "").strip()
        if not username or not password:
            raise ValueError("Username dan password wajib diisi")
        conn = self._conn()
        try:
            existing = conn.execute(
                "SELECT id FROM users WHERE username = ?", (username,),
            ).fetchone()
            if existing:
                raise ValueError(f"Username '{username}' sudah dipakai")
            conn.execute(
                "INSERT INTO users "
                "(username, password_hash, full_name, role, active) "
                "VALUES (?, ?, ?, ?, 1)",
                (username, _hash_password_modern(password), full_name or None, role or "Admin"),
            )
            conn.commit()
        except Exception:  # [AUDIT-FIX 2026-12-24] sebelumnya sqlite3.Error; diperluas agar pyodbc/pymysql/psycopg2 Error juga memicu rollback
            conn.rollback()
            raise

    def fetchone(self, sql: str, params=()):
        sql = self.backend.normalize_sql(sql)
        return self._conn().execute(sql, params).fetchone()

    def fetchall(self, sql: str, params=()):
        sql = self.backend.normalize_sql(sql)
        return self._conn().execute(sql, params).fetchall()

    def execute(self, sql: str, params=()):
        sql = self.backend.normalize_sql(sql)
        conn = self._conn()
        cursor = conn.execute(sql, params)
        conn.commit()
        return cursor

    def save_master(self, table: str, values: dict, record_id=None):
        if table not in self._MASTER_TABLES:
            raise ValueError(f"Tabel master tidak dikenali: {table}")
        if table == "items":
            payload = {
                "item_code": (values.get("code") or "").strip(),
                "item_name": (values.get("name") or "").strip(),
                "alias": values.get("alias") or None,
                "item_group": values.get("group") or None,
                "brand": values.get("brand") or None,
                "last_purchase": float(values.get("last_purchase") or 0),
                "sales_price": float(values.get("sales_price") or 0),
                "active": 1 if values.get("active", True) else 0,
            }
            if not payload["item_code"] or not payload["item_name"]:
                raise ValueError("Item ID dan Item Name wajib diisi")
        elif table == "partners":
            payload = {
                "partner_type": values.get("type", ""),
                "partner_code": (values.get("code") or "").strip(),
                "partner_name": (values.get("name") or "").strip(),
                "contact": values.get("contact") or None,
                "email": values.get("email") or None,
                "phone": values.get("phone") or None,
                "tax_number": values.get("tax_number") or None,
                "credit_limit": float(values.get("credit_limit") or 0),
                "credit_term": int(values.get("credit_term") or 0),
                "address": values.get("address") or None,
                "active": 1 if values.get("active", True) else 0,
            }
            if not payload["partner_type"]:
                raise ValueError("Tipe partner tidak boleh kosong")
            if not payload["partner_code"] or not payload["partner_name"]:
                raise ValueError("Kode dan Nama partner wajib diisi")
        else:
            payload = {
                "warehouse_code": (values.get("code") or "").strip(),
                "warehouse_name": (values.get("name") or "").strip(),
                "active": 1 if values.get("active", True) else 0,
            }
            if not payload["warehouse_code"] or not payload["warehouse_name"]:
                raise ValueError("Kode dan Nama warehouse wajib diisi")
        conn = self._conn()
        try:
            if record_id is None:
                columns = ", ".join(payload.keys())
                placeholders = ", ".join(["?"] * len(payload))
                cursor = conn.execute(
                    f"INSERT INTO {table} ({columns}) VALUES ({placeholders})",
                    tuple(payload.values()),
                )
                conn.commit()
                return cursor.lastrowid
            assignments = ", ".join(f"{col} = ?" for col in payload)
            conn.execute(
                f"UPDATE {table} SET {assignments} WHERE id = ?",
                (*payload.values(), record_id),
            )
            conn.commit()
            return record_id
        except Exception:  # [AUDIT-FIX 2026-12-24] sebelumnya sqlite3.Error; diperluas agar pyodbc/pymysql/psycopg2 Error juga memicu rollback
            conn.rollback()
            raise

    def list_master(self, table: str, kind: str = ""):
        if table == "partners" and kind:
            return self.fetchall(
                "SELECT * FROM partners WHERE partner_type = ? ORDER BY partner_code",
                (kind,),
            )
        if table == "items":
            return self.fetchall("SELECT * FROM items ORDER BY item_code")
        if table == "warehouses":
            return self.fetchall("SELECT * FROM warehouses ORDER BY warehouse_code")
        if table not in self._MASTER_TABLES:
            raise ValueError(f"Tabel master tidak dikenali: {table}")
        return self.fetchall(f"SELECT * FROM {table} ORDER BY id")

    def list_taxes(self, active_only=False):
        condition = " WHERE active=1" if active_only else ""
        return self.fetchall("SELECT * FROM taxes" + condition + " ORDER BY code")

    def save_tax(self, code, name, rate, account_gl, active=True, tax_id=None):
        code = (code or "").strip().upper()
        name = (name or "").strip()
        account_gl = (account_gl or "").strip()
        try:
            rate = float(rate)
        except (TypeError, ValueError):
            raise ValueError("Tarif pajak harus berupa angka.")
        if not code or not name or not account_gl:
            raise ValueError("Kode, nama, dan akun GL wajib diisi.")
        if not 0 <= rate <= 100:
            raise ValueError("Tarif pajak harus berada di antara 0 dan 100.")
        if not self.fetchone(
            "SELECT 1 FROM accounts WHERE account_code=? AND active=1",
            (account_gl,),
        ):
            raise ValueError(f"Akun GL aktif tidak ditemukan: {account_gl}")
        conn = self._conn()
        try:
            if tax_id is None:
                cursor = conn.execute(
                    "INSERT INTO taxes (code, name, rate, account_gl, active) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (code, name, rate, account_gl, int(bool(active))),
                )
                conn.commit()
                return cursor.lastrowid
            conn.execute(
                "UPDATE taxes SET code=?, name=?, rate=?, account_gl=?, active=? WHERE id=?",
                (code, name, rate, account_gl, int(bool(active)), tax_id),
            )
            conn.commit()
            return tax_id
        except Exception:  # [AUDIT-FIX 2026-12-24] sebelumnya sqlite3.Error; diperluas agar pyodbc/pymysql/psycopg2 Error juga memicu rollback
            conn.rollback()
            raise

    def next_document_number(self, document_type: str) -> str:
        prefix = self._DOC_PREFIX.get(document_type, "DOC")
        today = datetime.date.today()
        key = f"{document_type}:{today.year}{today.month:02d}"
        conn = self._conn()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT current_value FROM sequences WHERE name = ?", (key,),
            ).fetchone()
            current = (row["current_value"] if row else 0) + 1
            if row is None:
                conn.execute(
                    "INSERT INTO sequences "
                    "(name, prefix, current_value, reset_year, reset_month) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (key, prefix, current, today.year, today.month),
                )
            else:
                conn.execute(
                    "UPDATE sequences SET current_value = ? WHERE name = ?",
                    (current, key),
                )
            conn.commit()
        except Exception:  # [AUDIT-FIX 2026-12-24] sebelumnya sqlite3.Error; diperluas agar pyodbc/pymysql/psycopg2 Error juga memicu rollback
            conn.rollback()
            raise
        return f"{prefix}-{today:%Y%m}-{current:04d}"

    @staticmethod
    def _calculate_totals(lines, tax_rate) -> dict:
        subtotal = Decimal("0")
        discount = Decimal("0")
        for line in lines:
            qty = _dec(line.get("quantity"))
            price = _dec(line.get("unit_price"))
            pct = _dec(line.get("discount_percent"))
            gross = qty * price
            subtotal += gross
            discount += gross * pct / Decimal("100")
        tax_rate_dec = _dec(tax_rate) if tax_rate not in (None, "") else Decimal("0")
        net_before_tax = subtotal - discount
        tax_amount = net_before_tax * tax_rate_dec / Decimal("100")
        return {
            "subtotal": float(subtotal), "discount": float(discount),
            "tax": float(tax_amount),
            "net_total": float(net_before_tax + tax_amount),
        }

    def save_document(
        self, document_type: str, document_number: str, document_date: str,
        lines, partner_code: str = "", warehouse_code: str = "",
        reference_number: str = "", due_date: str = "", tax_rate=0,
        tax_code: str = "", created_by: str = "", document_id=None,
    ):
        if not lines:
            raise ValueError("Dokumen harus memiliki minimal satu baris")
        totals = self._calculate_totals(lines, tax_rate)
        payload = {
            "document_number": document_number.strip(),
            "document_type": document_type,
            "document_date": _parse_date(document_date),
            "partner_code": partner_code or None,
            "warehouse_code": warehouse_code or None,
            "reference_number": reference_number or None,
            "due_date": _parse_date(due_date) if due_date else None,
            "subtotal": totals["subtotal"], "discount": totals["discount"],
            "tax": totals["tax"], "tax_code": tax_code or None,
            "net_total": totals["net_total"], "created_by": created_by or None,
        }
        conn = self._conn()
        try:
            if document_id is None:
                columns = ", ".join(payload.keys())
                placeholders = ", ".join(["?"] * len(payload))
                cursor = conn.execute(
                    f"INSERT INTO documents ({columns}) VALUES ({placeholders})",
                    tuple(payload.values()),
                )
                document_id = cursor.lastrowid
            else:
                current = conn.execute(
                    "SELECT status FROM documents WHERE id = ?", (document_id,),
                ).fetchone()
                if current is None:
                    raise ValueError("Dokumen tidak ditemukan")
                if current["status"] != "draft":
                    raise ValueError("Hanya dokumen draft yang bisa diubah")
                assignments = ", ".join(f"{col} = ?" for col in payload)
                conn.execute(
                    f"UPDATE documents SET {assignments} WHERE id = ?",
                    (*payload.values(), document_id),
                )
                conn.execute(
                    "DELETE FROM document_lines WHERE document_id = ?",
                    (document_id,),
                )
            for line in lines:
                qty = float(line.get("quantity") or 0)
                price = float(line.get("unit_price") or 0)
                pct = float(line.get("discount_percent") or 0)
                gross = qty * price
                discount_value = gross * pct / 100.0
                conn.execute(
                    "INSERT INTO document_lines "
                    "(document_id, item_code, item_name, quantity, uom, "
                    " unit_price, discount, discount_percent, tax, line_total) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?)",
                    (
                        document_id, line.get("item_code"),
                        line.get("item_name") or None, qty,
                        line.get("uom") or None, price,
                        discount_value, pct, gross - discount_value,
                    ),
                )
            conn.commit()
            return document_id
        except Exception:  # [AUDIT-FIX 2026-12-24] sebelumnya sqlite3.Error; diperluas agar pyodbc/pymysql/psycopg2 Error juga memicu rollback
            conn.rollback()
            raise

    def post_document(self, document_id: int):
        try:
            from services.posting import validate_against_source
            validate_against_source(self, document_id)
        except ImportError:
            pass
        conn = self._conn()
        try:
            row = conn.execute(
                "SELECT status, document_number FROM documents WHERE id = ?",
                (document_id,),
            ).fetchone()
            if row is None:
                raise ValueError("Dokumen tidak ditemukan")
            if row["status"] != "draft":
                raise ValueError("Dokumen sudah diposting")
            conn.execute(
                "UPDATE documents SET status = 'posted', "
                "posted_at = CURRENT_TIMESTAMP WHERE id = ?",
                (document_id,),
            )
            conn.commit()
            return row["document_number"]
        except Exception:  # [AUDIT-FIX 2026-12-24] sebelumnya sqlite3.Error; diperluas agar pyodbc/pymysql/psycopg2 Error juga memicu rollback
            conn.rollback()
            raise

    def cancel_document(self, document_id: int):
        conn = self._conn()
        try:
            row = conn.execute(
                "SELECT status FROM documents WHERE id = ?", (document_id,),
            ).fetchone()
            if row is None:
                raise ValueError("Dokumen tidak ditemukan")
            if row["status"] != "draft":
                raise ValueError("Hanya dokumen draft yang bisa dihapus")
            conn.execute(
                "DELETE FROM document_lines WHERE document_id = ?",
                (document_id,),
            )
            conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
            conn.commit()
        except Exception:  # [AUDIT-FIX 2026-12-24] sebelumnya sqlite3.Error; diperluas agar pyodbc/pymysql/psycopg2 Error juga memicu rollback
            conn.rollback()
            raise

    def get_document(self, document_type: str, document_number: str):
        return self.fetchone(
            "SELECT * FROM documents WHERE document_type = ? AND document_number = ?",
            (document_type, document_number.strip()),
        )

    def get_document_lines(self, document_id: int):
        return self.fetchall(
            "SELECT * FROM document_lines WHERE document_id = ? ORDER BY id",
            (document_id,),
        )

    def get_source_remaining(self, source_type: str, number: str):
        source_row = self.fetchone(
            "SELECT * FROM documents WHERE document_type = ? AND document_number = ?",
            (source_type, number.strip()),
        )
        if source_row is None:
            raise ValueError(f"Dokumen {source_type} '{number}' tidak ditemukan")
        if source_row["status"] != "posted":
            raise ValueError(f"Dokumen {source_type} '{number}' belum diposting")
        source_lines = self.get_document_lines(source_row["id"])
        consumed_rows = self.fetchall(
            "SELECT dl.item_code, SUM(dl.quantity) AS qty "
            "FROM documents d JOIN document_lines dl ON dl.document_id = d.id "
            "WHERE d.reference_number = ? AND d.status IN ('draft','posted') "
            "GROUP BY dl.item_code",
            (number.strip(),),
        )
        consumed = {r["item_code"]: float(r["qty"] or 0) for r in consumed_rows}
        remaining = []
        for line in source_lines:
            used = consumed.get(line["item_code"], 0.0)
            left = float(line["quantity"] or 0) - used
            if left <= 0:
                continue
            remaining.append({
                "item_code": line["item_code"],
                "item_name": line["item_name"] or "",
                "quantity": left, "uom": line["uom"] or "",
                "unit_price": float(line["unit_price"] or 0),
            })
        return dict(source_row), remaining

    def record_payment(
        self, payment_type: str, payment_number: str, payment_date: str,
        partner_code: str, amount, invoice_number: str, cash_account: str,
    ):
        if not partner_code:
            raise ValueError("Partner wajib diisi")
        amount_val = float(amount)
        if amount_val <= 0:
            raise ValueError("Amount harus lebih besar dari nol")
        conn = self._conn()
        try:
            conn.execute(
                "INSERT INTO payments "
                "(payment_number, payment_type, payment_date, partner_code, "
                " invoice_number, cash_account, amount) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (payment_number, payment_type, _parse_date(payment_date),
                 partner_code, invoice_number or None, cash_account, amount_val),
            )
            conn.commit()
        except Exception:  # [AUDIT-FIX 2026-12-24] sebelumnya sqlite3.Error; diperluas agar pyodbc/pymysql/psycopg2 Error juga memicu rollback
            conn.rollback()
            raise

    def record_cash_entry(
        self, payment_type: str, payment_number: str, payment_date: str,
        amount, cash_account: str, offset_account: str,
        partner_code: str, description: str,
    ):
        amount_val = float(amount)
        if amount_val <= 0:
            raise ValueError("Amount harus lebih besar dari nol")
        if not offset_account:
            raise ValueError("Offset account wajib diisi")
        conn = self._conn()
        try:
            columns = self._existing_columns(conn, "payments")
            payload = {
                "payment_number": payment_number, "payment_type": payment_type,
                "payment_date": _parse_date(payment_date),
                "partner_code": partner_code or None, "cash_account": cash_account,
                "amount": amount_val, "description": description or None,
            }
            if "offset_account" in columns:
                payload["offset_account"] = offset_account
            else:
                merged = f"[offset={offset_account}] {description or ''}".strip()
                payload["description"] = merged
            names = ", ".join(payload.keys())
            marks = ", ".join(["?"] * len(payload))
            conn.execute(
                f"INSERT INTO payments ({names}) VALUES ({marks})",
                tuple(payload.values()),
            )
            conn.commit()
        except Exception:  # [AUDIT-FIX 2026-12-24] sebelumnya sqlite3.Error; diperluas agar pyodbc/pymysql/psycopg2 Error juga memicu rollback
            conn.rollback()
            raise

    def get_subsidiary_ledger(
        self, date_from: str, date_to: str, partner_code: str = "",
        warehouse_code: str = "", document_number: str = "",
    ):
        sql = (
            "SELECT COALESCE(je.source_document, je.entry_number) AS document_number, "
            "je.entry_date AS document_date, jl.account_code, "
            "d.partner_code AS partner_code, jl.debit, jl.credit, "
            "(COALESCE(jl.debit,0) - COALESCE(jl.credit,0)) AS balance, "
            "je.description "
            "FROM journal_lines jl "
            "JOIN journal_entries je ON je.id = jl.entry_id "
            "LEFT JOIN documents d "
            "  ON d.document_number = je.source_document "
            " AND d.document_type  = je.source_type "
            "WHERE je.entry_date BETWEEN ? AND ?"
        )
        params = [_parse_date(date_from), _parse_date(date_to)]
        if partner_code:
            sql += " AND d.partner_code = ?"
            params.append(partner_code)
        if warehouse_code:
            sql += " AND d.warehouse_code = ?"
            params.append(warehouse_code)
        if document_number:
            sql += " AND je.source_document LIKE ?"
            params.append(f"%{document_number}%")
        sql += " ORDER BY je.entry_date, je.id, jl.id"
        return self.fetchall(sql, params)

    def get_report_rows(
        self, report_type: str, date_from: str, date_to: str,
        partner_code: str = "", status: str = "All",
        item_filter: str = "", warehouse_code: str = "",
        document_number: str = "",
    ):
        doc_types = {
            "purchase": ("Purchase Order", "Goods Received Note", "Purchase Invoice",
                         "Direct Purchase", "Purchase Return"),
            "sales": ("Sales Order", "Delivery Order", "Sales Invoice",
                      "Direct Sales", "Sales Return"),
            "production": ("Production / Work Order", "Work Order with Sales"),
            "invoice": ("Purchase Invoice", "Sales Invoice"),
        }.get(report_type)
        if not doc_types:
            return []
        placeholders = ",".join("?" * len(doc_types))
        where = [
            f"d.document_type IN ({placeholders})",
            "d.document_date BETWEEN ? AND ?",
        ]
        params = list(doc_types) + [_parse_date(date_from), _parse_date(date_to)]
        if partner_code:
            where.append("(d.partner_code = ? OR p.partner_name LIKE ?)")
            params.extend([partner_code, f"%{partner_code}%"])
        if status and status != "All":
            where.append("d.status = ?")
            params.append(status)
        if item_filter:
            where.append("(dl.item_code LIKE ? OR dl.item_name LIKE ?)")
            params.extend([f"%{item_filter}%", f"%{item_filter}%"])
        if warehouse_code:
            where.append("d.warehouse_code = ?")
            params.append(warehouse_code)
        if document_number:
            where.append("d.document_number LIKE ?")
            params.append(f"%{document_number}%")
        partner_type = "supplier" if report_type == "purchase" else "customer"
        params = [partner_type] + params
        sql = (
            "SELECT d.document_number, d.document_type, d.document_date, "
            "d.partner_code, "
            "COALESCE(p.partner_name, d.partner_code, '') AS partner_name, "
            "d.status, d.net_total, d.due_date, d.reference_number, "
            "dl.item_code, dl.item_name, dl.quantity, dl.uom, "
            "dl.unit_price, dl.line_total "
            "FROM documents d "
            "LEFT JOIN partners p ON p.partner_code = d.partner_code "
            "  AND p.partner_type = ? "
            "LEFT JOIN document_lines dl ON dl.document_id = d.id "
            f"WHERE {' AND '.join(where)} "
            "ORDER BY d.document_date DESC, d.document_number, dl.id"
        )
        return self.fetchall(sql, params)

    def get_operational_report_rows(
        self, report_type: str, mode: str, date_from: str, date_to: str,
        partner_code: str = "", item_filter: str = "",
        warehouse_code: str = "", document_number: str = "",
    ):
        if mode == "Mutation":
            where = ["movement_date BETWEEN ? AND ?"]
            params = [_parse_date(date_from), _parse_date(date_to)]
            if item_filter:
                where.append("(item_code LIKE ? OR item_name LIKE ?)")
                params.extend([f"%{item_filter}%", f"%{item_filter}%"])
            if partner_code:
                where.append("(warehouse_code = ? OR document_number LIKE ?)")
                params.extend([partner_code, f"%{partner_code}%"])
            if warehouse_code:
                where.append("warehouse_code = ?")
                params.append(warehouse_code)
            if document_number:
                where.append("document_number LIKE ?")
                params.append(f"%{document_number}%")
            sql = (
                "SELECT movement_date AS document_date, "
                "document_number AS document_number, "
                "item_code, item_name, warehouse_code, "
                "quantity_in, quantity_out, unit_cost, "
                "(COALESCE(quantity_in,0) - COALESCE(quantity_out,0)) AS quantity "
                "FROM stock_movements "
                f"WHERE {' AND '.join(where)} "
                "ORDER BY movement_date, id"
            )
            return self.fetchall(sql, params)
        if mode == "Outstanding":
            return self.get_report_rows(
                report_type, date_from, date_to,
                partner_code=partner_code, status="posted",
                item_filter=item_filter, warehouse_code=warehouse_code,
                document_number=document_number,
            )
        if mode == "Aging":
            doc_types = {
                "purchase": ("Purchase Order", "Goods Received Note",
                             "Purchase Invoice", "Direct Purchase", "Purchase Return"),
                "sales": ("Sales Order", "Delivery Order", "Sales Invoice",
                          "Direct Sales", "Sales Return"),
            }.get(report_type, ())
            if not doc_types:
                return []
            placeholders = ",".join("?" * len(doc_types))
            where = [
                f"d.document_type IN ({placeholders})",
                "d.document_date BETWEEN ? AND ?",
                "d.status='posted'", "d.due_date IS NOT NULL",
            ]
            params = list(doc_types) + [_parse_date(date_from), _parse_date(date_to)]
            if partner_code:
                where.append("d.partner_code = ?")
                params.append(partner_code)
            if warehouse_code:
                where.append("d.warehouse_code = ?")
                params.append(warehouse_code)
            if document_number:
                where.append("d.document_number LIKE ?")
                params.append(f"%{document_number}%")
            if item_filter:
                where.append(
                    "EXISTS (SELECT 1 FROM document_lines dl "
                    "WHERE dl.document_id=d.id AND "
                    "(dl.item_code LIKE ? OR dl.item_name LIKE ?))"
                )
                params.extend([f"%{item_filter}%", f"%{item_filter}%"])
            sql = (
                "SELECT d.document_number, d.document_type, d.document_date, "
                "d.due_date, d.warehouse_code, d.partner_code, "
                "COALESCE(p.partner_name, d.partner_code, '') AS partner_name, "
                "d.status, d.net_total, "
                "CAST(julianday('now') - julianday(d.due_date) AS INTEGER) AS days_overdue "
                "FROM documents d "
                "LEFT JOIN partners p ON p.partner_code = d.partner_code "
                f"WHERE {' AND '.join(where)} "
                "ORDER BY days_overdue DESC"
            )
            return self.fetchall(sql, params)
        if mode == "Payment":
            if report_type == "purchase":
                payment_type = "Purchase Payment"
                invoice_types = ("Purchase Invoice", "Direct Purchase")
            elif report_type == "sales":
                payment_type = "Sales Receipt"
                invoice_types = ("Sales Invoice", "Direct Sales")
            else:
                return []
            invoice_placeholders = ",".join("?" * len(invoice_types))
            where = ["p.payment_type=?", "p.payment_date BETWEEN ? AND ?"]
            params = [*invoice_types, payment_type,
                      _parse_date(date_from), _parse_date(date_to)]
            if partner_code:
                where.append("p.partner_code = ?")
                params.append(partner_code)
            if document_number:
                where.append(
                    "(p.payment_number LIKE ? OR p.invoice_number LIKE ?)"
                )
                params.extend([f"%{document_number}%", f"%{document_number}%"])
            if warehouse_code:
                where.append(
                    "EXISTS (SELECT 1 FROM documents d "
                    "WHERE d.document_number=p.invoice_number "
                    f"AND d.document_type IN ({invoice_placeholders}) "
                    "AND d.warehouse_code=?)"
                )
                params.extend([*invoice_types, warehouse_code])
            sql = (
                "SELECT p.payment_number AS document_number, "
                "payment_date AS document_date, partner_code, "
                "partner_code AS partner_name, "
                "invoice_number AS reference_number, "
                "amount AS net_total, 'posted' AS status, "
                "(SELECT d.warehouse_code FROM documents d "
                "WHERE d.document_number=p.invoice_number "
                f"AND d.document_type IN ({invoice_placeholders}) LIMIT 1) "
                "AS warehouse_code "
                "FROM payments p "
                f"WHERE {' AND '.join(where)} "
                "ORDER BY payment_date DESC"
            )
            return self.fetchall(sql, params)
        return []

    def save_bom(self, output_item_code: str, components):
        output = (output_item_code or "").strip()
        if not output:
            raise ValueError("Kode item hasil wajib diisi")
        item = self.fetchone(
            "SELECT item_code, active FROM items WHERE item_code = ?", (output,),
        )
        if item is None or not item["active"]:
            raise ValueError("Item hasil tidak ditemukan atau tidak aktif")
        if not components:
            raise ValueError("BOM harus memiliki minimal satu komponen")
        conn = self._conn()
        try:
            conn.execute(
                "DELETE FROM item_boms WHERE output_item_code = ?", (output,),
            )
            for comp in components:
                code = (comp.get("item_code") or "").strip()
                qty = float(comp.get("quantity") or 0)
                if not code or qty <= 0:
                    raise ValueError("Komponen dan kuantitas BOM harus valid")
                conn.execute(
                    "INSERT INTO item_boms "
                    "(output_item_code, component_item_code, quantity, uom, active) "
                    "VALUES (?, ?, ?, ?, 1)",
                    (output, code, qty, comp.get("uom") or "PCS"),
                )
            conn.commit()
        except Exception:  # [AUDIT-FIX 2026-12-24] sebelumnya sqlite3.Error; diperluas agar pyodbc/pymysql/psycopg2 Error juga memicu rollback
            conn.rollback()
            raise

    def list_boms(self):
        return self.fetchall(
            "SELECT b.output_item_code, i.item_name, "
            "COUNT(*) AS component_count, 1 AS active "
            "FROM item_boms b "
            "LEFT JOIN items i ON i.item_code = b.output_item_code "
            "GROUP BY b.output_item_code "
            "ORDER BY b.output_item_code"
        )

    def get_bom(self, output_item_code: str):
        return self.fetchall(
            "SELECT b.component_item_code, i.item_name, b.quantity, b.uom "
            "FROM item_boms b "
            "LEFT JOIN items i ON i.item_code = b.component_item_code "
            "WHERE b.output_item_code = ? ORDER BY b.id",
            (output_item_code,),
        )

    def save_account(self, account_code: str, account_name: str, account_type: str):
        code = (account_code or "").strip()
        name = (account_name or "").strip()
        typ = (account_type or "").strip()
        if not code or not name or not typ:
            raise ValueError("Kode, nama, dan tipe akun wajib diisi")
        conn = self._conn()
        try:
            existing = conn.execute(
                "SELECT id FROM accounts WHERE account_code = ?", (code,),
            ).fetchone()
            if existing:
                conn.execute(
                    "UPDATE accounts SET account_name = ?, account_type = ?, active = 1 "
                    "WHERE account_code = ?", (name, typ, code),
                )
            else:
                conn.execute(
                    "INSERT INTO accounts (account_code, account_name, account_type, active) "
                    "VALUES (?, ?, ?, 1)", (code, name, typ),
                )
            conn.commit()
        except Exception:  # [AUDIT-FIX 2026-12-24] sebelumnya sqlite3.Error; diperluas agar pyodbc/pymysql/psycopg2 Error juga memicu rollback
            conn.rollback()
            raise

    def get_account_balances(self):
        return self.fetchall(
            "SELECT a.account_code, a.account_name, a.account_type, "
            "COALESCE(SUM(jl.debit), 0) AS debit, "
            "COALESCE(SUM(jl.credit), 0) AS credit, "
            "COALESCE(SUM(jl.debit), 0) - COALESCE(SUM(jl.credit), 0) AS balance "
            "FROM accounts a "
            "LEFT JOIN journal_lines jl ON jl.account_code = a.account_code "
            "GROUP BY a.account_code ORDER BY a.account_code"
        )

    def get_outstanding_summary(self):
        ar = self.fetchone(
            "SELECT COALESCE(SUM(net_total - COALESCE(paid_amount,0)), 0) AS total "
            "FROM documents WHERE document_type IN ('Sales Invoice','Direct Sales') "
            "AND status='posted'",
        )
        ap = self.fetchone(
            "SELECT COALESCE(SUM(net_total - COALESCE(paid_amount,0)), 0) AS total "
            "FROM documents WHERE document_type IN ('Purchase Invoice','Direct Purchase') "
            "AND status='posted'",
        )
        return float((ar or {}).get("total", 0) or 0), float((ap or {}).get("total", 0) or 0)

    def get_outstanding_documents(self, limit=20):
        return self.fetchall(
            "SELECT d.document_number, d.document_type, d.document_date, "
            "d.due_date, d.net_total, COALESCE(d.paid_amount, 0) AS paid_amount, "
            "(d.net_total - COALESCE(d.paid_amount, 0)) AS outstanding, "
            "COALESCE(p.partner_name, d.partner_code, '') AS partner_name "
            "FROM documents d "
            "LEFT JOIN partners p ON p.partner_code = d.partner_code "
            "WHERE d.status='posted' "
            "AND d.document_type IN ('Sales Invoice','Direct Sales',"
            "'Purchase Invoice','Direct Purchase') "
            "AND (d.net_total - COALESCE(d.paid_amount, 0)) > 0.005 "
            "ORDER BY COALESCE(d.due_date, d.document_date) ASC, d.id ASC LIMIT ?",
            (limit,),
        )