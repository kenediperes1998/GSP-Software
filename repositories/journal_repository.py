"""SQL murni untuk journal_entries, journal_lines, payments."""


class JournalRepository:
    def __init__(self, conn_manager):
        self.conn_manager = conn_manager

    def insert_entry(self, conn, entry_date, doc_type, doc_number, description):
        cur = conn.execute(
            "INSERT INTO journal_entries (entry_date, document_type, "
            "document_number, description) VALUES (?,?,?,?)",
            (entry_date, doc_type, doc_number, description),
        )
        return cur.lastrowid

    def insert_line(self, conn, entry_id, account_code, debit, credit):
        conn.execute(
            "INSERT INTO journal_lines (entry_id, account_code, debit, credit) "
            "VALUES (?,?,?,?)", (entry_id, account_code, debit, credit),
        )

    def insert_payment(self, conn, payment_type, number, date_iso,
                       partner_code, invoice_number, amount, cash_account,
                       description=None):
        cur = conn.execute(
            "INSERT INTO payments (payment_type, payment_number, payment_date, "
            "partner_code, invoice_number, amount, cash_account, description) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (payment_type, number, date_iso, partner_code or None,
             invoice_number or None, amount, cash_account, description),
        )
        return cur.lastrowid

    def insert_allocation(self, conn, payment_id, document_id, amount):
        conn.execute(
            "INSERT INTO payment_allocations (payment_id, document_id, amount) "
            "VALUES (?,?,?)", (payment_id, document_id, amount),
        )

    def get_payment_numbers_like(self, conn, pattern):
        return conn.execute(
            "SELECT payment_number FROM payments WHERE payment_number LIKE ?",
            (pattern,),
        ).fetchall()