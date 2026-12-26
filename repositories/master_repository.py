"""SQL murni untuk items, partners, warehouses, accounts, BOMs.

[AUDIT-FIX §A.3] Validasi "kode/nama wajib" dipindah ke MasterService.
Repositori tidak melempar ValueError business — hanya sqlite3.*Error.
"""


class MasterRepository:
    def __init__(self, conn_manager):
        self.conn_manager = conn_manager

    # ---- items ----
    def save_item(self, conn, values, record_id=None):
        if record_id:
            conn.execute(
                "UPDATE items SET item_code=?, item_name=?, alias=?, "
                "item_group=?, brand=?, last_purchase=?, sales_price=?, active=? "
                "WHERE id=?",
                (
                    values["code"], values["name"], values.get("alias", ""),
                    values.get("group", ""), values.get("brand", ""),
                    values["last_purchase"], values["sales_price"],
                    1 if values.get("active") else 0, record_id,
                ),
            )
            return record_id
        cur = conn.execute(
            "INSERT INTO items (item_code, item_name, alias, item_group, brand, "
            "last_purchase, sales_price, active) VALUES (?,?,?,?,?,?,?,?)",
            (
                values["code"], values["name"], values.get("alias", ""),
                values.get("group", ""), values.get("brand", ""),
                values["last_purchase"], values["sales_price"],
                1 if values.get("active") else 0,
            ),
        )
        return cur.lastrowid

    def list_items(self, conn):
        return conn.execute("SELECT * FROM items ORDER BY item_code").fetchall()

    def get_item(self, conn, code):
        return conn.execute(
            "SELECT * FROM items WHERE item_code=?", (code,)
        ).fetchone()

    # ---- partners ----
    def save_partner(self, conn, values, record_id=None):
        if record_id:
            conn.execute(
                "UPDATE partners SET partner_code=?, partner_name=?, contact=?, "
                "email=?, phone=?, tax_number=?, credit_limit=?, credit_term=?, "
                "address=?, active=? WHERE id=?",
                (
                    values["code"], values["name"], values.get("contact", ""),
                    values.get("email", ""), values.get("phone", ""),
                    values.get("tax_number", ""), values["credit_limit"],
                    values["credit_term"], values.get("address", ""),
                    1 if values.get("active") else 0, record_id,
                ),
            )
            return record_id
        cur = conn.execute(
            "INSERT INTO partners (partner_code, partner_name, partner_type, "
            "contact, email, phone, tax_number, credit_limit, credit_term, "
            "address, active) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                values["code"], values["name"], values["type"],
                values.get("contact", ""), values.get("email", ""),
                values.get("phone", ""), values.get("tax_number", ""),
                values["credit_limit"], values["credit_term"],
                values.get("address", ""), 1 if values.get("active") else 0,
            ),
        )
        return cur.lastrowid

    def list_partners(self, conn, kind=""):
        if kind:
            return conn.execute(
                "SELECT * FROM partners WHERE partner_type=? ORDER BY partner_code",
                (kind,),
            ).fetchall()
        return conn.execute(
            "SELECT * FROM partners ORDER BY partner_code"
        ).fetchall()

    def get_partner(self, conn, code, partner_type):
        return conn.execute(
            "SELECT * FROM partners WHERE partner_code=? AND partner_type=?",
            (code, partner_type),
        ).fetchone()

    # ---- warehouses ----
    def save_warehouse(self, conn, values, record_id=None):
        if record_id:
            conn.execute(
                "UPDATE warehouses SET warehouse_code=?, warehouse_name=?, "
                "active=? WHERE id=?",
                (values["code"], values["name"],
                 1 if values.get("active") else 0, record_id),
            )
            return record_id
        cur = conn.execute(
            "INSERT INTO warehouses (warehouse_code, warehouse_name, active) "
            "VALUES (?,?,?)",
            (values["code"], values["name"],
             1 if values.get("active") else 0),
        )
        return cur.lastrowid

    def list_warehouses(self, conn):
        return conn.execute(
            "SELECT * FROM warehouses ORDER BY warehouse_code"
        ).fetchall()

    # ---- accounts ----
    def upsert_account(self, conn, code, name, acc_type):
        conn.execute(
            "INSERT INTO accounts (account_code, account_name, account_type) "
            "VALUES (?,?,?) ON CONFLICT(account_code) DO UPDATE SET "
            "account_name=excluded.account_name, "
            "account_type=excluded.account_type",
            (code, name, acc_type),
        )

    def get_account_balances(self, conn):
        return conn.execute(
            "SELECT a.account_code, a.account_name, a.account_type, "
            "COALESCE(SUM(jl.debit), 0) AS debit, "
            "COALESCE(SUM(jl.credit), 0) AS credit, "
            "COALESCE(SUM(jl.debit - jl.credit), 0) AS balance "
            "FROM accounts a "
            "LEFT JOIN journal_lines jl ON a.account_code = jl.account_code "
            "GROUP BY a.account_code, a.account_name, a.account_type "
            "ORDER BY a.account_code"
        ).fetchall()

    def get_account(self, conn, code):
        return conn.execute(
            "SELECT account_code FROM accounts WHERE account_code=?", (code,)
        ).fetchone()

    # ---- BOM ----
    def get_bom_id(self, conn, output_item_code):
        row = conn.execute(
            "SELECT id FROM boms WHERE output_item_code=?",
            (output_item_code,),
        ).fetchone()
        return row["id"] if row else None

    def insert_bom(self, conn, output_item_code):
        cur = conn.execute(
            "INSERT INTO boms (output_item_code, active) VALUES (?, 1)",
            (output_item_code,),
        )
        return cur.lastrowid

    def delete_bom_components(self, conn, bom_id):
        conn.execute("DELETE FROM bom_components WHERE bom_id=?", (bom_id,))

    def insert_bom_component(self, conn, bom_id, code, qty, uom):
        conn.execute(
            "INSERT INTO bom_components (bom_id, component_item_code, "
            "quantity, uom) VALUES (?,?,?,?)",
            (bom_id, code, qty, uom),
        )

    def list_boms(self, conn):
        return conn.execute(
            "SELECT b.id, b.output_item_code, i.item_name, b.active, "
            "(SELECT COUNT(*) FROM bom_components bc WHERE bc.bom_id = b.id) "
            "AS component_count "
            "FROM boms b "
            "LEFT JOIN items i ON b.output_item_code = i.item_code "
            "ORDER BY b.output_item_code"
        ).fetchall()

    def get_bom_components(self, conn, output_item_code):
        return conn.execute(
            "SELECT bc.component_item_code, i.item_name, bc.quantity, bc.uom "
            "FROM bom_components bc "
            "JOIN boms b ON bc.bom_id = b.id "
            "LEFT JOIN items i ON bc.component_item_code = i.item_code "
            "WHERE b.output_item_code=? ORDER BY bc.id",
            (output_item_code,),
        ).fetchall()

    def get_active_bom_id(self, conn, output_item_code):
        row = conn.execute(
            "SELECT id FROM boms WHERE output_item_code=? AND active=1",
            (output_item_code,),
        ).fetchone()
        return row["id"] if row else None