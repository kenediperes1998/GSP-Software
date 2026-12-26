import datetime
import math
import sqlite3

from .calculations import (
    calculate_document_totals,
    calculate_line_discount,
    calculate_line_gross,
)
from .errors import BusinessError, NotFoundError
from .numbering_service import (
    DuplicateNumberError,
    canonical_key,
    is_unique_violation,
)

STOCK_AFFECTING = {
    "Goods Received Note", "Direct Purchase", "Purchase Return",
    "Delivery Order", "Direct Sales", "Sales Return",
    "Production / Work Order",
}
OUTBOUND_DOCS = {"Delivery Order", "Direct Sales", "Purchase Return"}
AR_INCREASING_DOCS = {"Sales Invoice", "Direct Sales"}
AR_DECREASING_DOCS = {"Sales Return"}

SOURCE_MAP = {
    "Goods Received Note": "Purchase Order",
    "Delivery Order": "Sales Order",
    "Purchase Invoice": "Goods Received Note",
    "Sales Invoice": "Delivery Order",
    "Purchase Return": "Purchase Invoice",
    "Sales Return": "Sales Invoice",
}
# Derived (values are unique) — one source of truth, no drift.
DOWNSTREAM_MAP = {v: k for k, v in SOURCE_MAP.items()}

RESERVING_STATUSES = ("draft", "posted")
_QTY_EPS = 1e-4
_MAX_NUMBER_ATTEMPTS = 5


class DocumentService:
    def __init__(self, conn_manager, document_repo, numbering_service,
                 inventory_service, accounting_service):
        self.conn_manager = conn_manager
        self.document_repo = document_repo
        self.numbering = numbering_service
        self.inventory = inventory_service
        self.accounting = accounting_service

    @staticmethod
    def _normalize_date(value):
        if value is None or value == "":
            return ""
        text = str(value).strip()
        for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y"):
            try:
                return datetime.datetime.strptime(text, fmt).date().isoformat()
            except ValueError:
                continue
        raise BusinessError(f"Format tanggal tidak dikenal: {value}")

    @staticmethod
    def _parse_tax_rate(tax_rate):
        try:
            value = float(tax_rate or 0)
        except (TypeError, ValueError):
            raise BusinessError("Tax rate tidak valid (0–100).")
        if not math.isfinite(value) or not 0 <= value <= 100:   # F08
            raise BusinessError("Tax rate tidak valid (0–100).")
        return value

    def save_document(self, document_type, number, date_str, lines,
                      partner_code="", warehouse_code="", reference_number="",
                      due_date="", tax_rate="0", created_by="",
                      document_id=None):
        current_number = number
        # F09: retry only on a scoped number clash, and bounded.
        for _ in range(_MAX_NUMBER_ATTEMPTS):
            try:
                return self._save_once(
                    document_type, current_number, date_str, lines,
                    partner_code=partner_code, warehouse_code=warehouse_code,
                    reference_number=reference_number, due_date=due_date,
                    tax_rate=tax_rate, created_by=created_by,
                    document_id=document_id,
                )
            except DuplicateNumberError:
                current_number = self.numbering.next_number(document_type)
        raise BusinessError(
            "Gagal memperoleh nomor dokumen unik setelah "
            f"{_MAX_NUMBER_ATTEMPTS} percobaan. Coba lagi."
        )

    def _save_once(self, document_type, number, date_str, lines,
                   partner_code, warehouse_code, reference_number, due_date,
                   tax_rate, created_by, document_id):
        date_iso = self._normalize_date(date_str)
        if not date_iso:
            raise BusinessError("Tanggal dokumen wajib diisi.")
        due_iso = self._normalize_date(due_date) if due_date else None
        tax_rate_val = self._parse_tax_rate(tax_rate)
        if not lines:
            raise BusinessError("Dokumen harus memiliki minimal satu baris item.")

        prepared = []
        for line in lines:
            try:
                item_code = line["item_code"]
                qty = float(line["quantity"])
                price = float(line["unit_price"])
                disc_pct = float(line.get("discount_percent", 0) or 0)
            except (KeyError, TypeError, ValueError):
                raise BusinessError("Detail item tidak valid.")
            if not str(item_code or "").strip():
                raise BusinessError("Kode item wajib diisi.")
            item_code = str(item_code).strip()
            if not (math.isfinite(qty) and math.isfinite(price)
                    and math.isfinite(disc_pct)):                 # F08
                raise BusinessError(
                    "Detail item tidak valid (nilai numerik harus berhingga)."
                )
            if qty <= 0 or price < 0 or not 0 <= disc_pct <= 100:
                raise BusinessError(
                    "Detail item tidak valid (qty>0, harga>=0, diskon 0–100)."
                )
            gross_dec = calculate_line_gross(qty, price)
            disc_dec = calculate_line_discount(qty, price, disc_pct)
            prepared.append({
                "item_code": item_code,
                "quantity": qty,
                "uom": line.get("uom", "PCS") or "PCS",
                "unit_price": price,
                "discount": float(disc_dec),
                "discount_percent": disc_pct,
                "tax": 0.0,
                "line_total": float(gross_dec - disc_dec),
            })

        # F20: single implementation of the totals formula.
        totals = calculate_document_totals(prepared, tax_rate_val)
        subtotal = float(totals.subtotal)
        discount_total = float(totals.discount)
        tax_total = float(totals.tax)
        net_total = float(totals.net_total)

        with self.conn_manager.connect() as conn:
            if document_id:
                existing = self.document_repo.get_status(conn, document_id)
                if existing is None:
                    raise NotFoundError("Dokumen tidak ditemukan.")
                if existing != "draft":
                    raise BusinessError(
                        f"Dokumen berstatus {existing} dan tidak dapat diubah."
                    )
                self.document_repo.update_header(
                    conn, document_id,
                    number=number, date_iso=date_iso,
                    partner_code=partner_code,
                    warehouse_code=warehouse_code,
                    reference_number=reference_number, due_iso=due_iso,
                    subtotal=subtotal, discount=discount_total,
                    tax=tax_total, net_total=net_total,
                )
                self.document_repo.delete_lines(conn, document_id)
                doc_id = document_id
            else:
                try:
                    doc_id = self.document_repo.insert_header(
                        conn,
                        document_type=document_type, number=number,
                        date_iso=date_iso, partner_code=partner_code,
                        warehouse_code=warehouse_code,
                        reference_number=reference_number, due_iso=due_iso,
                        subtotal=subtotal, discount=discount_total,
                        tax=tax_total, net_total=net_total,
                        created_by=created_by,
                    )
                except sqlite3.IntegrityError as exc:
                    # F09: only the number clash is retryable; FK/NOT NULL must surface.
                    if is_unique_violation(exc):
                        raise DuplicateNumberError(str(exc)) from exc
                    raise
            self.document_repo.insert_lines(conn, doc_id, prepared)
        return doc_id

    def cancel_document(self, document_id):
        with self.conn_manager.connect() as conn:
            status = self.document_repo.get_status(conn, document_id)
            if status is None:
                raise NotFoundError("Dokumen tidak ditemukan.")
            if status != "draft":
                raise BusinessError("Hanya draft yang dapat dihapus.")
            self.document_repo.delete_document(conn, document_id)

    def post_document(self, document_id):
        with self.conn_manager.connect() as conn:
            doc = self.document_repo.get_by_id(conn, document_id)
            if not doc:
                raise NotFoundError("Dokumen tidak ditemukan.")
            if doc["status"] != "draft":
                raise BusinessError("Hanya draft yang dapat diposting.")
            doc_type = canonical_key(doc["document_type"])   # F05
            lines = self.document_repo.get_lines(conn, document_id)
            if not lines:
                raise BusinessError("Dokumen tidak memiliki baris item.")
            if doc_type in STOCK_AFFECTING and not doc["warehouse_code"]:
                raise BusinessError(
                    "Gudang wajib diisi untuk transaksi yang mempengaruhi stok."
                )
            if doc_type in OUTBOUND_DOCS:
                self.inventory.validate_outbound_stock(conn, doc, lines)
            source_type = SOURCE_MAP.get(doc_type)           # F05
            if source_type and doc["reference_number"]:
                self._validate_source_remaining(
                    conn, doc_type, source_type,
                    doc["reference_number"], document_id, lines,
                )
            if doc_type in AR_INCREASING_DOCS and doc["partner_code"]:
                self._validate_credit_limit(conn, doc)
            # Movement & journal first; 'posted' last so a mid-way failure
            # does not leave a fake posted status.
            self.inventory.apply_movements(conn, doc, lines)
            self.accounting.post_journal(conn, doc, lines)
            self.document_repo.set_status(conn, document_id, "posted")

    def _validate_source_remaining(self, conn, doc_type, source_type,
                                   source_number, document_id, lines):
        source, remaining = self._compute_remaining(
            conn, source_type, source_number, exclude_document_id=document_id,
        )
        if not source:
            raise NotFoundError(
                f"{source_type} {source_number} tidak ditemukan."
            )
        # F07/F06: aggregate both sides per item_code.
        remaining_by_item: dict[str, float] = {}
        for r in remaining:
            code = r["item_code"]
            remaining_by_item[code] = (
                remaining_by_item.get(code, 0.0) + float(r["quantity"] or 0)
            )
        needed_by_item: dict[str, float] = {}
        for line in lines:
            code = line["item_code"]
            needed_by_item[code] = (
                needed_by_item.get(code, 0.0) + float(line["quantity"] or 0)
            )
        for code, needed in needed_by_item.items():
            if code not in remaining_by_item:
                raise BusinessError(
                    f"Item {code} tidak ada pada sisa {source_type} "
                    f"{source_number}."
                )
            available = remaining_by_item[code]
            if needed > available + _QTY_EPS:
                raise BusinessError(
                    f"Kuantitas {code} melebihi sisa sumber "
                    f"({needed:g} > {available:g})."
                )

    def _validate_credit_limit(self, conn, doc):
        partner = conn.execute(
            "SELECT credit_limit FROM partners "
            "WHERE partner_code=? AND partner_type='customer'",
            (doc["partner_code"],),
        ).fetchone()
        if not partner or float(partner["credit_limit"] or 0) <= 0:
            return
        increasing_ph = ",".join("?" * len(AR_INCREASING_DOCS))
        decreasing_ph = ",".join("?" * len(AR_DECREASING_DOCS))
        row = conn.execute(
            "SELECT "
            "  COALESCE((SELECT SUM(net_total - paid_amount) FROM documents "
            f"             WHERE document_type IN ({increasing_ph}) "
            "             AND partner_code=? AND status='posted' AND id != ?), 0) "
            "  - "
            "  COALESCE((SELECT SUM(net_total) FROM documents "
            f"             WHERE document_type IN ({decreasing_ph}) "
            "             AND partner_code=? AND status='posted' AND id != ?), 0) "
            "AS outstanding",
            (*AR_INCREASING_DOCS, doc["partner_code"], doc["id"],
             *AR_DECREASING_DOCS, doc["partner_code"], doc["id"]),
        ).fetchone()
        outstanding = float(row["outstanding"] or 0)
        current = float(doc["net_total"] or 0)
        if outstanding + current > float(partner["credit_limit"]) + 1e-6:
            raise BusinessError(
                f"Melebihi credit limit customer "
                f"({outstanding + current:,.2f} > "
                f"{float(partner['credit_limit']):,.2f})."
            )

    def get_source_remaining(self, source_type, source_number,
                             exclude_document_id=None):
        """Public API — opens a new connection and delegates to the helper."""
        source_type = canonical_key(source_type)             # F05
        if source_type not in DOWNSTREAM_MAP:
            raise BusinessError(
                f"Tipe sumber '{source_type}' tidak didukung."
            )
        with self.conn_manager.connect() as conn:
            source, remaining = self._compute_remaining(
                conn, source_type, source_number,
                exclude_document_id=exclude_document_id,
            )
        if not source:
            raise NotFoundError(
                f"{source_type} {source_number} tidak ditemukan atau "
                "belum diposting."
            )
        return source, remaining

    def _compute_remaining(self, conn, source_type, source_number,
                           exclude_document_id=None):
        source_type = canonical_key(source_type)
        downstream_type = DOWNSTREAM_MAP[source_type]
        source = conn.execute(
            "SELECT * FROM documents WHERE document_type=? AND "
            "document_number=? AND status='posted'",
            (source_type, source_number),
        ).fetchone()
        if not source:
            return None, []
        source_lines = conn.execute(
            "SELECT dl.item_code, i.item_name, dl.quantity, dl.uom, "
            "dl.unit_price FROM document_lines dl "
            "LEFT JOIN items i ON dl.item_code = i.item_code "
            "WHERE dl.document_id=? ORDER BY dl.id",
            (source["id"],),
        ).fetchall()

        # F21: one aggregated query instead of N+1.
        placeholders = ",".join("?" * len(RESERVING_STATUSES))
        sql = (
            "SELECT dl.item_code AS item_code, SUM(dl.quantity) AS qty "
            "FROM documents d "
            "JOIN document_lines dl ON dl.document_id = d.id "
            "WHERE d.document_type=? AND d.reference_number=? "
            f"  AND d.status IN ({placeholders})"
        )
        params = [downstream_type, source_number, *RESERVING_STATUSES]
        if exclude_document_id:
            sql += " AND d.id != ?"
            params.append(exclude_document_id)
        sql += " GROUP BY dl.item_code"
        consumed = {
            r["item_code"]: float(r["qty"] or 0)
            for r in conn.execute(sql, params).fetchall()
        }

        # F07: allocate consumption FIFO across source lines (dl.id order) so an
        # item appearing on several lines is neither double-counted nor dropped.
        remaining = []
        for line in source_lines:
            code = line["item_code"]
            qty = float(line["quantity"] or 0)
            pending = consumed.get(code, 0.0)
            taken = min(qty, pending) if pending > 0 else 0.0
            if taken:
                consumed[code] = pending - taken
            left = qty - taken
            if left > _QTY_EPS:
                remaining.append({
                    "item_code": code,
                    "item_name": line["item_name"] or "",
                    "quantity": left,
                    "uom": line["uom"] or "",
                    "unit_price": float(line["unit_price"] or 0),
                })
        return dict(source), remaining