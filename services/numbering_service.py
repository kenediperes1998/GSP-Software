import datetime
import sqlite3

# F04: keys/values normalized; "Cash  & Bank Payment " (double space) previously
# never matched PAYMENT_TYPES / payment_service, so prefix fell back to "DOC".
DOCUMENT_PREFIX = {
    "Purchase Order": "PO",
    "Goods Received Note": "GRN",
    "Purchase Invoice": "PI",
    "Direct Purchase": "DP",
    "Purchase Return": "PR",
    "Purchase Payment": "PP",
    "Sales Order": "SO",
    "Delivery Order": "DO",
    "Sales Invoice": "SI",
    "Direct Sales": "DS",
    "Sales Return": "SR",
    "Sales Receipt": "SRC",
    "Production / Work Order": "WO",
    "Pre-SO Header": "PSO",
    "Pre-SO Detail": "PSD",
    "Cash & Bank Payment": "CBP",
    "Cash & Bank Deposit": "CBD",
}

PAYMENT_TYPES = {
    "Sales Receipt", "Purchase Payment",
    "Cash & Bank Payment", "Cash & Bank Deposit",
}

# SQLite extended result codes (documented constants).
SQLITE_CONSTRAINT_UNIQUE = 2067
SQLITE_CONSTRAINT_PRIMARYKEY = 1555

_MAX_SEQ_DIGITS = 4


def canonical_key(value) -> str:
    """Trim + collapse internal whitespace, so lookups survive stray spaces."""
    return " ".join(str(value or "").split())


class DuplicateNumberError(Exception):
    """F09: internal signal — ONLY a UNIQUE/PK clash on the document/payment number."""


def is_unique_violation(exc: sqlite3.IntegrityError) -> bool:
    code = getattr(exc, "sqlite_errorcode", None)
    if code in (SQLITE_CONSTRAINT_UNIQUE, SQLITE_CONSTRAINT_PRIMARYKEY):
        return True
    return str(exc).lower().startswith("unique constraint failed")


_PREFIX_BY_KEY = {canonical_key(k): canonical_key(v) for k, v in DOCUMENT_PREFIX.items()}


class NumberingService:
    def __init__(self, conn_manager, document_repo, journal_repo):
        self.conn_manager = conn_manager
        self.document_repo = document_repo
        self.journal_repo = journal_repo

    def next_number(self, doc_type: str) -> str:
        key = canonical_key(doc_type)
        prefix = _PREFIX_BY_KEY.get(key, "DOC")
        is_payment = key in PAYMENT_TYPES
        today = datetime.date.today().strftime("%Y%m%d")
        pattern = f"{prefix}-{today}-%"
        column = "payment_number" if is_payment else "document_number"

        max_seq = 0
        with self.conn_manager.connect() as conn:
            if is_payment:
                rows = self.journal_repo.get_payment_numbers_like(conn, pattern)
            else:
                rows = self.document_repo.list_document_numbers_like(conn, pattern)
            for row in rows:
                raw = row[column]
                if raw is None:            # F22: None previously raised AttributeError
                    continue
                tail = str(raw).rsplit("-", 1)[-1].strip()
                if not tail.isdigit():
                    continue
                seq = int(tail)
                if seq > max_seq:
                    max_seq = seq
        return f"{prefix}-{today}-{max_seq + 1:0{_MAX_SEQ_DIGITS}d}"