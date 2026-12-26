import datetime
import math
import sqlite3
from decimal import Decimal, InvalidOperation

from .errors import BusinessError, NotFoundError
from .numbering_service import (
    DuplicateNumberError,
    canonical_key,
    is_unique_violation,
)

ACC_CASH = "1000"
ACC_AR = "1100"
ACC_AP = "2000"

_MAX_NUMBER_ATTEMPTS = 5
# F13: tolerance covers float representation noise only, NOT half a cent.
_AMOUNT_EPS = Decimal("0.0000001")


def _dec(value, label: str) -> Decimal:
    try:
        dec = Decimal(str(value if value is not None else 0))
    except (InvalidOperation, ValueError, TypeError):
        raise BusinessError(f"Nilai {label} tidak valid.")
    if not dec.is_finite():
        raise BusinessError(f"Nilai {label} tidak valid.")
    return dec


class PaymentService:
    def __init__(self, conn_manager, document_repo, journal_repo,
                 numbering_service):
        self.conn_manager = conn_manager
        self.document_repo = document_repo
        self.journal_repo = journal_repo
        self.numbering = numbering_service

    def record_payment(self, payment_type, number, date_str, partner_code,
                       amount_str, invoice_number, cash_account):
        try:
            amount = float(amount_str)
        except (TypeError, ValueError):
            raise BusinessError("Jumlah pembayaran tidak valid.")
        if not math.isfinite(amount):                       # F08
            raise BusinessError("Jumlah pembayaran tidak valid.")
        if amount <= 0:
            raise BusinessError("Jumlah harus lebih besar dari nol.")
        try:
            date_iso = datetime.datetime.strptime(
                date_str, "%d-%m-%Y"
            ).date().isoformat()
        except (TypeError, ValueError):
            raise BusinessError("Format tanggal harus DD-MM-YYYY.")
        if not partner_code:
            raise BusinessError("Kode partner wajib diisi.")
        if not invoice_number:
            raise BusinessError("Nomor invoice wajib diisi.")
        cash_account = cash_account or ACC_CASH
        payment_type = canonical_key(payment_type)          # F04 alignment
        if payment_type == "Sales Receipt":
            invoice_doc_type, partner_type = "Sales Invoice", "customer"
            dr_account, cr_account = cash_account, ACC_AR
        elif payment_type == "Purchase Payment":
            invoice_doc_type, partner_type = "Purchase Invoice", "supplier"
            dr_account, cr_account = ACC_AP, cash_account
        else:
            raise BusinessError(
                f"Tipe pembayaran '{payment_type}' tidak dikenal."
            )
        if dr_account == cr_account:                        # F19
            raise BusinessError(
                "Akun kas tidak boleh sama dengan akun lawan "
                f"({dr_account})."
            )
        current_number = number
        for _ in range(_MAX_NUMBER_ATTEMPTS):               # F09
            try:
                return self._record_payment_once(
                    payment_type, current_number, date_iso, partner_code,
                    amount, invoice_number, invoice_doc_type, partner_type,
                    dr_account, cr_account, cash_account,
                )
            except DuplicateNumberError:
                current_number = self.numbering.next_number(payment_type)
        raise BusinessError(
            "Gagal memperoleh nomor pembayaran unik setelah "
            f"{_MAX_NUMBER_ATTEMPTS} percobaan. Coba lagi."
        )

    def _record_payment_once(self, payment_type, number, date_iso,
                             partner_code, amount, invoice_number,
                             invoice_doc_type, partner_type,
                             dr_account, cr_account, cash_account):
        with self.conn_manager.connect() as conn:
            partner = conn.execute(
                "SELECT partner_code FROM partners "
                "WHERE partner_code=? AND partner_type=?",
                (partner_code, partner_type),
            ).fetchone()
            if not partner:
                raise NotFoundError(
                    f"Partner {partner_code} ({partner_type}) tidak ditemukan."
                )
            invoice = conn.execute(
                "SELECT * FROM documents WHERE document_type=? AND "
                "document_number=? AND status='posted'",
                (invoice_doc_type, invoice_number),
            ).fetchone()
            if not invoice:
                raise NotFoundError(
                    f"{invoice_doc_type} {invoice_number} tidak ditemukan "
                    "atau belum diposting."
                )
            if invoice["partner_code"] and invoice["partner_code"] != partner_code:
                raise BusinessError(
                    f"Invoice {invoice_number} milik partner "
                    f"{invoice['partner_code']}, bukan {partner_code}."
                )
            outstanding = (
                _dec(invoice["net_total"], "net total invoice")
                - _dec(invoice["paid_amount"], "paid amount invoice")
            )
            if _dec(amount, "jumlah pembayaran") > outstanding + _AMOUNT_EPS:
                raise BusinessError(
                    f"Jumlah melebihi outstanding "
                    f"({amount:,.2f} > {outstanding:,.2f})."
                )
            # Ensure the journal accounts really exist.
            for code in (dr_account, cr_account):
                if not conn.execute(
                    "SELECT account_code FROM accounts WHERE account_code=?",
                    (code,),
                ).fetchone():
                    raise NotFoundError(f"Akun {code} tidak ditemukan.")
            try:
                payment_id = self.journal_repo.insert_payment(
                    conn, payment_type, number, date_iso,
                    partner_code, invoice_number, amount, cash_account,
                )
            except sqlite3.IntegrityError as exc:           # F09
                if is_unique_violation(exc):
                    raise DuplicateNumberError(str(exc)) from exc
                raise
            self.journal_repo.insert_allocation(
                conn, payment_id, invoice["id"], amount,
            )
            self.document_repo.increase_paid(conn, invoice["id"], amount)
            entry_id = self.journal_repo.insert_entry(
                conn, date_iso, payment_type, number,
                f"{payment_type} {number} (invoice {invoice_number})",
            )
            self.journal_repo.insert_line(
                conn, entry_id, dr_account, amount, 0,
            )
            self.journal_repo.insert_line(
                conn, entry_id, cr_account, 0, amount,
            )
            return number

    def record_cash_entry(self, payment_type, number, date_str, amount_str,
                          cash_account, offset_account, partner_code,
                          description):
        try:
            amount = float(amount_str)
        except (TypeError, ValueError):
            raise BusinessError("Jumlah tidak valid.")
        if not math.isfinite(amount):                       # F08
            raise BusinessError("Jumlah tidak valid.")
        if amount <= 0:
            raise BusinessError("Jumlah harus lebih besar dari nol.")
        try:
            date_iso = datetime.datetime.strptime(
                date_str, "%d-%m-%Y"
            ).date().isoformat()
        except (TypeError, ValueError):
            raise BusinessError("Format tanggal harus DD-MM-YYYY.")
        cash_account = cash_account or ACC_CASH
        if not offset_account:
            raise BusinessError("Kode akun lawan wajib diisi.")
        if cash_account == offset_account:                  # F19
            raise BusinessError("Akun kas dan akun lawan tidak boleh sama.")
        payment_type = canonical_key(payment_type)          # F04 alignment
        if payment_type == "Cash & Bank Payment":
            dr_account, cr_account = offset_account, cash_account
        elif payment_type == "Cash & Bank Deposit":
            dr_account, cr_account = cash_account, offset_account
        else:
            raise BusinessError(
                f"Tipe transaksi '{payment_type}' tidak dikenal."
            )
        current_number = number
        for _ in range(_MAX_NUMBER_ATTEMPTS):               # F09
            try:
                return self._record_cash_once(
                    payment_type, current_number, date_iso, amount,
                    cash_account, partner_code, description,
                    dr_account, cr_account,
                )
            except DuplicateNumberError:
                current_number = self.numbering.next_number(payment_type)
        raise BusinessError(
            "Gagal memperoleh nomor transaksi unik setelah "
            f"{_MAX_NUMBER_ATTEMPTS} percobaan. Coba lagi."
        )

    def _record_cash_once(self, payment_type, number, date_iso, amount,
                          cash_account, partner_code, description,
                          dr_account, cr_account):
        with self.conn_manager.connect() as conn:
            for code in (cash_account, dr_account, cr_account):
                if not conn.execute(
                    "SELECT account_code FROM accounts WHERE account_code=?",
                    (code,),
                ).fetchone():
                    raise NotFoundError(f"Akun {code} tidak ditemukan.")
            if partner_code:                                # F19
                if not conn.execute(
                    "SELECT partner_code FROM partners WHERE partner_code=?",
                    (partner_code,),
                ).fetchone():
                    raise NotFoundError(
                        f"Partner {partner_code} tidak ditemukan."
                    )
            try:
                self.journal_repo.insert_payment(
                    conn, payment_type, number, date_iso, partner_code, None,
                    amount, cash_account, description,
                )
            except sqlite3.IntegrityError as exc:           # F09
                if is_unique_violation(exc):
                    raise DuplicateNumberError(str(exc)) from exc
                raise
            entry_id = self.journal_repo.insert_entry(
                conn, date_iso, payment_type, number,
                description or f"{payment_type} {number}",
            )
            self.journal_repo.insert_line(conn, entry_id, dr_account, amount, 0)
            self.journal_repo.insert_line(conn, entry_id, cr_account, 0, amount)
            return number