import sqlite3

from .errors import BusinessError, NotFoundError


class MasterService:
    def __init__(self, master_repo):
        self.master_repo = master_repo

    def save_master(self, table, values, record_id=None):
        if table == "items":
            return self._save_item(values, record_id)
        if table == "partners":
            return self._save_partner(values, record_id)
        if table == "warehouses":
            return self._save_warehouse(values, record_id)
        raise BusinessError(f"Tabel master '{table}' tidak dikenal.")

    def _save_item(self, values, record_id):
        code = (values.get("code") or "").strip()
        name = (values.get("name") or "").strip()
        if not code or not name:
            raise BusinessError("Kode dan nama item wajib diisi.")
        try:
            values["last_purchase"] = float(values.get("last_purchase", 0) or 0)
            values["sales_price"] = float(values.get("sales_price", 0) or 0)
        except (TypeError, ValueError):
            raise BusinessError("Harga harus berupa angka.")
        with self.master_repo.conn_manager.connect() as conn:
            return self.master_repo.save_item(conn, values, record_id)

    def _save_partner(self, values, record_id):
        code = (values.get("code") or "").strip()
        name = (values.get("name") or "").strip()
        if not code or not name:
            raise BusinessError("Kode dan nama partner wajib diisi.")
        try:
            values["credit_limit"] = float(values.get("credit_limit", 0) or 0)
            values["credit_term"] = int(values.get("credit_term", 0) or 0)
        except (TypeError, ValueError):
            raise BusinessError("Credit limit / term tidak valid.")
        with self.master_repo.conn_manager.connect() as conn:
            return self.master_repo.save_partner(conn, values, record_id)

    def _save_warehouse(self, values, record_id):
        code = (values.get("code") or "").strip()
        name = (values.get("name") or "").strip()
        if not code or not name:
            raise BusinessError("Kode dan nama gudang wajib diisi.")
        with self.master_repo.conn_manager.connect() as conn:
            return self.master_repo.save_warehouse(conn, values, record_id)

    def list_master(self, table, kind=""):
        with self.master_repo.conn_manager.connect() as conn:
            if table == "items":
                return self.master_repo.list_items(conn)
            if table == "partners":
                return self.master_repo.list_partners(conn, kind)
            if table == "warehouses":
                return self.master_repo.list_warehouses(conn)
        return []

    def save_account(self, code, name, acc_type):
        if not code or not name:
            raise BusinessError("Kode dan nama akun wajib diisi.")
        with self.master_repo.conn_manager.connect() as conn:
            self.master_repo.upsert_account(conn, code, name, acc_type)

    def get_account_balances(self):
        with self.master_repo.conn_manager.connect() as conn:
            return self.master_repo.get_account_balances(conn)

    def save_bom(self, output_item_code, components):
        output_item_code = (output_item_code or "").strip()
        if not output_item_code:
            raise BusinessError("Item hasil wajib diisi.")
        if not components:
            raise BusinessError("BOM harus memiliki minimal satu komponen.")
        with self.master_repo.conn_manager.connect() as conn:
            if not self.master_repo.get_item(conn, output_item_code):
                raise NotFoundError(
                    f"Item hasil {output_item_code} tidak ditemukan."
                )
            seen = set()
            for comp in components:
                code = (comp.get("item_code") or "").strip()
                if not code:
                    raise BusinessError("Kode komponen wajib diisi.")
                if code == output_item_code:
                    raise BusinessError(
                        f"Item {code} tidak boleh menjadi komponen BOM "
                        "dirinya sendiri."
                    )
                if code in seen:
                    raise BusinessError(f"Komponen {code} duplikat.")
                seen.add(code)
                try:
                    qty = float(comp.get("quantity", 0))
                except (TypeError, ValueError):
                    raise BusinessError("Kuantitas komponen tidak valid.")
                if qty <= 0:
                    raise BusinessError("Kuantitas komponen harus > 0.")
                if not self.master_repo.get_item(conn, code):
                    raise NotFoundError(f"Komponen {code} tidak ditemukan.")

            bom_id = self.master_repo.get_bom_id(conn, output_item_code)
            if bom_id:
                self.master_repo.delete_bom_components(conn, bom_id)
            else:
                bom_id = self.master_repo.insert_bom(conn, output_item_code)
            for comp in components:
                self.master_repo.insert_bom_component(
                    conn, bom_id, comp["item_code"].strip(),
                    float(comp["quantity"]), comp.get("uom", "PCS") or "PCS",
                )

    def list_boms(self):
        with self.master_repo.conn_manager.connect() as conn:
            return self.master_repo.list_boms(conn)

    def get_bom(self, output_item_code):
        with self.master_repo.conn_manager.connect() as conn:
            return self.master_repo.get_bom_components(conn, output_item_code)