"""SQL murni untuk seluruh laporan (summary, detail, outstanding, aging,
payment, mutation, subsidiary ledger).

[AUDIT-FIX B3] SELECT di laporan purchase/sales kini menyertakan
``d.document_type`` supaya filter Document Type di features/report/*
berfungsi sesuai kontrak yang dijanjikan komentar modul.
"""


class ReportRepository:
    def __init__(self, conn_manager):
        self.conn_manager = conn_manager

    def get_document_rows(self, conn, doc_types, date_from_iso, date_to_iso,
                          partner_type, partner_code, status, item_filter):
        placeholders = ",".join("?" * len(doc_types))
        if partner_type:
            partner_join = (
                "LEFT JOIN partners p ON d.partner_code = p.partner_code "
                f"AND p.partner_type = '{partner_type}' "
            )
            partner_select = "COALESCE(p.partner_name, d.partner_code, '')"
        else:
            partner_join = ""
            partner_select = "COALESCE(d.partner_code, '')"

        sql = (
            "SELECT d.id, d.document_type, d.document_number, d.document_date, "
            "d.partner_code, d.status, d.net_total, d.subtotal, d.discount, "
            "d.tax, d.due_date, d.reference_number, d.warehouse_code, "
            f"{partner_select} AS partner_name, "
            "dl.item_code, i.item_name, dl.quantity, dl.unit_price, dl.line_total "
            "FROM documents d "
            "LEFT JOIN document_lines dl ON d.id = dl.document_id "
            f"{partner_join}"
            "LEFT JOIN items i ON dl.item_code = i.item_code "
            f"WHERE d.document_type IN ({placeholders}) "
            "AND d.document_date BETWEEN ? AND ? "
        )
        params = list(doc_types) + [date_from_iso, date_to_iso]
        if partner_code:
            sql += "AND d.partner_code = ? "
            params.append(partner_code)
        if status and status != "All":
            sql += "AND d.status = ? "
            params.append(status)
        if item_filter:
            sql += "AND (i.item_name LIKE ? OR dl.item_code LIKE ?) "
            params.extend([f"%{item_filter}%", f"%{item_filter}%"])
        sql += "ORDER BY d.document_date, d.document_number, dl.id"
        return conn.execute(sql, params).fetchall()

    def get_mutation_rows(self, conn, doc_types, date_from_iso, date_to_iso,
                          item_filter):
        sql = (
            "SELECT sm.movement_date AS document_date, sm.document_number, "
            "sm.item_code, i.item_name, sm.warehouse_code, "
            "sm.quantity_in, sm.quantity_out, sm.unit_cost, "
            "sm.total_cost AS net_total, "
            "COALESCE(sm.quantity_in - sm.quantity_out, 0) AS quantity "
            "FROM stock_movements sm "
            "LEFT JOIN items i ON sm.item_code = i.item_code "
            "WHERE sm.movement_date BETWEEN ? AND ? "
        )
        params = [date_from_iso, date_to_iso]
        if doc_types:
            placeholders = ",".join("?" * len(doc_types))
            sql += f"AND sm.document_type IN ({placeholders}) "
            params.extend(doc_types)
        if item_filter:
            sql += "AND (i.item_name LIKE ? OR sm.item_code LIKE ?) "
            params.extend([f"%{item_filter}%", f"%{item_filter}%"])
        sql += "ORDER BY sm.movement_date, sm.id"
        return conn.execute(sql, params).fetchall()

    def get_outstanding_rows(self, conn, doc_type, partner_type,
                             date_from_iso, date_to_iso,
                             partner_code, item_filter, order_by):
        sql = (
            "SELECT d.id, d.document_number, d.document_date, d.due_date, "
            "d.status, "
            "COALESCE(p.partner_name, d.partner_code, '') AS partner_name, "
            "dl.item_code, i.item_name, dl.quantity, "
            "(d.net_total - d.paid_amount) AS net_total, "
            "d.net_total AS document_total, d.paid_amount, "
            "CASE WHEN d.due_date IS NULL OR d.due_date = '' THEN NULL "
            "ELSE CAST(julianday('now') - julianday(d.due_date) AS INTEGER) END "
            "AS days_overdue "
            "FROM documents d "
            "LEFT JOIN partners p ON d.partner_code = p.partner_code "
            f"AND p.partner_type = '{partner_type}' "
            "LEFT JOIN document_lines dl ON d.id = dl.document_id "
            "LEFT JOIN items i ON dl.item_code = i.item_code "
            "WHERE d.document_type=? AND d.status='posted' "
            "AND (d.net_total - d.paid_amount) > 0.005 "
            "AND d.document_date BETWEEN ? AND ? "
        )
        params = [doc_type, date_from_iso, date_to_iso]
        if partner_code:
            sql += "AND d.partner_code = ? "
            params.append(partner_code)
        if item_filter:
            sql += "AND (i.item_name LIKE ? OR dl.item_code LIKE ?) "
            params.extend([f"%{item_filter}%", f"%{item_filter}%"])
        sql += order_by
        return conn.execute(sql, params).fetchall()

    def get_payment_rows(self, conn, payment_type, partner_type,
                         date_from_iso, date_to_iso, partner_code):
        sql = (
            "SELECT p.id, p.payment_number AS document_number, "
            "p.payment_date AS document_date, "
            "COALESCE(pt.partner_name, p.partner_code, '') AS partner_name, "
            "p.invoice_number AS reference_number, "
            "p.amount AS net_total, 'posted' AS status "
            "FROM payments p "
            "LEFT JOIN partners pt ON p.partner_code = pt.partner_code "
            f"AND pt.partner_type = '{partner_type}' "
            "WHERE p.payment_type=? AND p.payment_date BETWEEN ? AND ? "
        )
        params = [payment_type, date_from_iso, date_to_iso]
        if partner_code:
            sql += "AND p.partner_code = ? "
            params.append(partner_code)
        sql += "ORDER BY p.payment_date, p.id"
        return conn.execute(sql, params).fetchall()

    def get_ledger_rows(self, conn, date_from_iso, date_to_iso, partner_code):
        sql = (
            "SELECT je.entry_date AS document_date, "
            "je.document_number, jl.account_code, "
            "COALESCE(p.partner_name, d.partner_code, '') AS partner_name, "
            "jl.debit, jl.credit "
            "FROM journal_entries je "
            "JOIN journal_lines jl ON je.id = jl.entry_id "
            "LEFT JOIN documents d ON d.document_type = je.document_type "
            "AND d.document_number = je.document_number "
            "LEFT JOIN partners p ON p.partner_code = d.partner_code "
            "AND p.partner_type = CASE "
            "    WHEN je.document_type IN ("
            "        'Purchase Order','Goods Received Note','Purchase Invoice',"
            "        'Direct Purchase','Purchase Return') "
            "    THEN 'supplier' "
            "    WHEN je.document_type IN ("
            "        'Sales Order','Delivery Order','Sales Invoice',"
            "        'Direct Sales','Sales Return','Pre-SO Header') "
            "    THEN 'customer' "
            "    ELSE NULL END "
            "WHERE je.entry_date BETWEEN ? AND ? "
        )
        params = [date_from_iso, date_to_iso]
        if partner_code:
            sql += "AND (d.partner_code = ? OR p.partner_code = ?) "
            params.extend([partner_code, partner_code])
        sql += "ORDER BY je.entry_date, je.id, jl.id"
        return conn.execute(sql, params).fetchall()

    def get_ar_ap_summary(self, conn, doc_types):
        placeholders = ",".join("?" * len(doc_types))
        row = conn.execute(
            "SELECT COALESCE(SUM(CASE WHEN net_total - paid_amount > 0 "
            "THEN net_total - paid_amount ELSE 0 END), 0) AS total "
            f"FROM documents "
            f"WHERE document_type IN ({placeholders}) AND status='posted'",
            tuple(doc_types),
        ).fetchone()
        return float(row["total"] or 0)

    def get_outstanding_documents(self, conn, doc_types, limit):
        placeholders = ",".join("?" * len(doc_types))
        return conn.execute(
            "SELECT d.*, p.partner_name, "
            "(d.net_total - d.paid_amount) AS outstanding "
            "FROM documents d "
            "LEFT JOIN partners p ON d.partner_code = p.partner_code "
            "AND p.partner_type = CASE "
            "    WHEN d.document_type IN ('Sales Invoice','Direct Sales') "
            "         THEN 'customer' "
            "    WHEN d.document_type IN ('Purchase Invoice','Direct Purchase') "
            "         THEN 'supplier' END "
            "WHERE d.status='posted' "
            f"AND d.document_type IN ({placeholders}) "
            "AND (d.net_total - d.paid_amount) > 0.005 "
            "ORDER BY COALESCE(d.due_date, d.document_date) ASC, d.id ASC "
            "LIMIT ?",
            (*doc_types, limit),
        ).fetchall()