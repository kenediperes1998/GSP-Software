OUTBOUND_DOCS = {"Delivery Order", "Direct Sales", "Purchase Return"}


class InventoryService:
    def __init__(self, document_repo):
        self.document_repo = document_repo

    def get_stock(self, conn, item_code, warehouse_code):
        return self.document_repo.get_stock(conn, item_code, warehouse_code)

    def validate_outbound_stock(self, conn, doc, lines):
        """[AUDIT-FIX B1] Validasi stok untuk dokumen keluar."""
        warehouse = doc["warehouse_code"]
        for line in lines:
            stock = self.document_repo.get_stock(
                conn, line["item_code"], warehouse
            )
            if stock + 1e-6 < float(line["quantity"]):
                raise ValueError(
                    f"Stok {line['item_code']} tidak cukup di gudang "
                    f"{warehouse} ({stock:g} < {float(line['quantity']):g})."
                )

    def apply_movements(self, conn, doc, lines):
        doc_type = doc["document_type"]
        doc_number = doc["document_number"]
        date_iso = doc["document_date"]
        warehouse = doc["warehouse_code"] or ""

        if doc_type in ("Goods Received Note", "Direct Purchase"):
            self._inbound(conn, doc_type, doc_number, date_iso, warehouse,
                          lines, update_cost=True)
        elif doc_type in ("Delivery Order", "Direct Sales"):
            self._outbound_avg(conn, doc_type, doc_number, date_iso,
                               warehouse, lines)
        elif doc_type == "Purchase Return":
            self._outbound_at_price(conn, doc_type, doc_number, date_iso,
                                    warehouse, lines)
        elif doc_type == "Sales Return":
            self._inbound(conn, doc_type, doc_number, date_iso, warehouse,
                          lines, update_cost=True, avg_cost=True)
        elif doc_type == "Production / Work Order":
            self._production(conn, doc_type, doc_number, date_iso,
                             warehouse, lines)

    def _inbound(self, conn, doc_type, doc_number, date_iso, warehouse,
                 lines, update_cost, avg_cost=False):
        for line in lines:
            item_code = line["item_code"]
            qty = float(line["quantity"])
            if avg_cost:
                unit_cost = self.document_repo.get_avg_cost(conn, item_code)
            else:
                unit_cost = float(line["unit_price"])
            total_cost = qty * unit_cost
            old_stock = self.document_repo.get_stock(conn, item_code, warehouse)
            self.document_repo.insert_movement(
                conn, item_code, warehouse, doc_type, doc_number, date_iso,
                qty_in=qty, unit_cost=unit_cost, total_cost=total_cost,
            )
            if update_cost:
                self._update_avg(conn, item_code, old_stock, qty, unit_cost)

    def _outbound_avg(self, conn, doc_type, doc_number, date_iso,
                      warehouse, lines):
        for line in lines:
            item_code = line["item_code"]
            qty = float(line["quantity"])
            avg_cost = self.document_repo.get_avg_cost(conn, item_code)
            self.document_repo.insert_movement(
                conn, item_code, warehouse, doc_type, doc_number, date_iso,
                qty_out=qty, unit_cost=avg_cost, total_cost=qty * avg_cost,
            )

    def _outbound_at_price(self, conn, doc_type, doc_number, date_iso,
                           warehouse, lines):
        for line in lines:
            item_code = line["item_code"]
            qty = float(line["quantity"])
            unit_cost = float(line["unit_price"])
            self.document_repo.insert_movement(
                conn, item_code, warehouse, doc_type, doc_number, date_iso,
                qty_out=qty, unit_cost=unit_cost, total_cost=qty * unit_cost,
            )

    def _update_avg(self, conn, item_code, old_stock, incoming_qty,
                    incoming_unit_cost):
        if incoming_qty <= 0:
            return
        old_avg = self.document_repo.get_avg_cost(conn, item_code)
        new_qty = old_stock + incoming_qty
        if new_qty <= 0:
            return
        new_avg = (old_stock * old_avg + incoming_qty * incoming_unit_cost) / new_qty
        self.document_repo.set_avg_cost(
            conn, item_code, new_avg, last_purchase=incoming_unit_cost
        )

    def _production(self, conn, doc_type, doc_number, date_iso, warehouse, lines):
        for line in lines:
            output_item = line["item_code"]
            output_qty = float(line["quantity"])
            bom_id = self.document_repo.get_avg_cost
            bom_id = None
            from sqlite3 import OperationalError
            bom_row = conn.execute(
                "SELECT id FROM boms WHERE output_item_code=? AND active=1",
                (output_item,),
            ).fetchone()
            total_cost = 0.0
            if bom_row:
                components = conn.execute(
                    "SELECT * FROM bom_components WHERE bom_id=?",
                    (bom_row["id"],),
                ).fetchall()
                for comp in components:
                    comp_code = comp["component_item_code"]
                    comp_qty = output_qty * float(comp["quantity"])
                    stock = self.document_repo.get_stock(
                        conn, comp_code, warehouse
                    )
                    if stock + 1e-6 < comp_qty:
                        raise ValueError(
                            f"Stok komponen {comp_code} tidak cukup untuk "
                            f"produksi ({stock:g} < {comp_qty:g})."
                        )
                    comp_cost = self.document_repo.get_avg_cost(conn, comp_code)
                    comp_total = comp_qty * comp_cost
                    total_cost += comp_total
                    self.document_repo.insert_movement(
                        conn, comp_code, warehouse, doc_type, doc_number,
                        date_iso, qty_out=comp_qty,
                        unit_cost=comp_cost, total_cost=comp_total,
                    )
            else:
                total_cost = output_qty * float(line["unit_price"])

            output_unit_cost = total_cost / output_qty if output_qty else 0.0
            old_stock = self.document_repo.get_stock(
                conn, output_item, warehouse
            )
            self.document_repo.insert_movement(
                conn, output_item, warehouse, doc_type, doc_number, date_iso,
                qty_in=output_qty, unit_cost=output_unit_cost,
                total_cost=total_cost,
            )
            self._update_avg(
                conn, output_item, old_stock, output_qty, output_unit_cost
            )