"""SQL murni untuk documents, document_lines, stock_movements."""


class DocumentRepository:
    def __init__(self, conn_manager):
        self.conn_manager = conn_manager

    # ---- header ----
    def get_by_type_and_number(self, conn, doc_type, number):
        return conn.execute(
            "SELECT * FROM documents WHERE document_type=? AND document_number=?",
            (doc_type, number),
        ).fetchone()

    def get_by_id(self, conn, doc_id):
        return conn.execute(
            "SELECT * FROM documents WHERE id=?", (doc_id,)
        ).fetchone()

    def get_status(self, conn, doc_id):
        row = conn.execute(
            "SELECT status FROM documents WHERE id=?", (doc_id,)
        ).fetchone()
        return row["status"] if row else None

    def get_lines(self, conn, doc_id):
        return conn.execute(
            "SELECT dl.*, i.item_name "
            "FROM document_lines dl "
            "LEFT JOIN items i ON dl.item_code = i.item_code "
            "WHERE dl.document_id=? ORDER BY dl.id",
            (doc_id,),
        ).fetchall()

    def insert_header(self, conn, **kw):
        cur = conn.execute(
            "INSERT INTO documents (document_type, document_number, "
            "document_date, partner_code, warehouse_code, reference_number, "
            "due_date, subtotal, discount, tax, net_total, created_by, status) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?, 'draft')",
            (
                kw["document_type"], kw["number"], kw["date_iso"],
                kw.get("partner_code") or None,
                kw.get("warehouse_code") or None,
                kw.get("reference_number") or None,
                kw.get("due_iso"),
                kw["subtotal"], kw["discount"], kw["tax"], kw["net_total"],
                kw.get("created_by", ""),
            ),
        )
        return cur.lastrowid

    def update_header(self, conn, doc_id, **kw):
        conn.execute(
            "UPDATE documents SET document_number=?, document_date=?, "
            "partner_code=?, warehouse_code=?, reference_number=?, due_date=?, "
            "subtotal=?, discount=?, tax=?, net_total=? WHERE id=?",
            (
                kw["number"], kw["date_iso"],
                kw.get("partner_code") or None,
                kw.get("warehouse_code") or None,
                kw.get("reference_number") or None,
                kw.get("due_iso"),
                kw["subtotal"], kw["discount"], kw["tax"], kw["net_total"],
                doc_id,
            ),
        )

    def set_status(self, conn, doc_id, status):
        if status == "posted":
            conn.execute(
                "UPDATE documents SET status=?, posted_at=CURRENT_TIMESTAMP "
                "WHERE id=?", (status, doc_id),
            )
        else:
            conn.execute(
                "UPDATE documents SET status=? WHERE id=?", (status, doc_id)
            )

    def delete_lines(self, conn, doc_id):
        conn.execute("DELETE FROM document_lines WHERE document_id=?", (doc_id,))

    def insert_lines(self, conn, doc_id, prepared_lines):
        for line in prepared_lines:
            conn.execute(
                "INSERT INTO document_lines (document_id, item_code, quantity, "
                "uom, unit_price, discount, discount_percent, tax, line_total) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    doc_id, line["item_code"], line["quantity"],
                    line.get("uom", "PCS"), line["unit_price"],
                    line["discount"], line["discount_percent"],
                    line["tax"], line["line_total"],
                ),
            )

    def delete_document(self, conn, doc_id):
        conn.execute("DELETE FROM document_lines WHERE document_id=?", (doc_id,))
        conn.execute("DELETE FROM documents WHERE id=?", (doc_id,))

    def increase_paid(self, conn, doc_id, amount):
        conn.execute(
            "UPDATE documents SET paid_amount = paid_amount + ? WHERE id=?",
            (amount, doc_id),
        )

    def list_document_numbers_like(self, conn, pattern):
        return conn.execute(
            "SELECT document_number FROM documents WHERE document_number LIKE ?",
            (pattern,),
        ).fetchall()

    def get_downstream_ids(self, conn, document_type, reference_number):
        return conn.execute(
            "SELECT id FROM documents "
            "WHERE document_type=? AND reference_number=? "
            "AND status IN ('draft','posted')",
            (document_type, reference_number),
        ).fetchall()

    def sum_lines_by_item(self, conn, doc_id):
        return conn.execute(
            "SELECT item_code, SUM(quantity) AS qty FROM document_lines "
            "WHERE document_id=? GROUP BY item_code",
            (doc_id,),
        ).fetchall()

    # ---- stock ----
    def get_stock(self, conn, item_code, warehouse_code):
        row = conn.execute(
            "SELECT COALESCE(SUM(quantity_in - quantity_out), 0) AS qty "
            "FROM stock_movements WHERE item_code=? AND warehouse_code=?",
            (item_code, warehouse_code),
        ).fetchone()
        return float(row["qty"] or 0) if row else 0.0

    def insert_movement(self, conn, item_code, warehouse, doc_type,
                        doc_number, date_iso, qty_in=0.0, qty_out=0.0,
                        unit_cost=0.0, total_cost=0.0):
        conn.execute(
            "INSERT INTO stock_movements (item_code, warehouse_code, "
            "document_type, document_number, movement_date, quantity_in, "
            "quantity_out, unit_cost, total_cost) VALUES (?,?,?,?,?,?,?,?,?)",
            (item_code, warehouse, doc_type, doc_number, date_iso,
             qty_in, qty_out, unit_cost, total_cost),
        )

    def get_avg_cost(self, conn, item_code):
        row = conn.execute(
            "SELECT average_cost FROM items WHERE item_code=?", (item_code,)
        ).fetchone()
        return float(row["average_cost"] or 0) if row else 0.0

    def set_avg_cost(self, conn, item_code, new_avg, last_purchase=None):
        if last_purchase is not None:
            conn.execute(
                "UPDATE items SET average_cost=?, last_purchase=? "
                "WHERE item_code=?", (new_avg, last_purchase, item_code),
            )
        else:
            conn.execute(
                "UPDATE items SET average_cost=? WHERE item_code=?",
                (new_avg, item_code),
            )