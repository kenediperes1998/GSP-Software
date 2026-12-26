ACC_CASH = "1000"
ACC_AR = "1100"
ACC_INVENTORY = "1200"
ACC_WIP = "1250"
ACC_TAX_IN = "1300"
ACC_AP = "2000"
ACC_GRNI = "2100"
ACC_TAX_OUT = "2200"
ACC_SALES = "4000"
ACC_COGS = "5000"


class AccountingService:
    def __init__(self, document_repo, journal_repo):
        self.document_repo = document_repo
        self.journal_repo = journal_repo

    @staticmethod
    def _add(entries, account, debit=0.0, credit=0.0):
        if debit > 1e-6 or credit > 1e-6:
            entries.append((account, float(debit), float(credit)))

    def post_journal(self, conn, doc, lines):
        doc_type = doc["document_type"]
        doc_number = doc["document_number"]
        date_iso = doc["document_date"]
        net_total = float(doc["net_total"] or 0)
        subtotal = float(doc["subtotal"] or 0)
        discount = float(doc["discount"] or 0)
        tax = float(doc["tax"] or 0)
        net_sales = subtotal - discount

        entries = []

        if doc_type == "Goods Received Note":
            self._add(entries, ACC_INVENTORY, debit=net_sales)
            self._add(entries, ACC_GRNI, credit=net_sales)

        elif doc_type == "Purchase Invoice":
            self._add(entries, ACC_GRNI, debit=net_sales)
            if tax > 1e-6:
                self._add(entries, ACC_TAX_IN, debit=tax)
            self._add(entries, ACC_AP, credit=net_total)

        elif doc_type == "Direct Purchase":
            self._add(entries, ACC_INVENTORY, debit=net_sales)
            if tax > 1e-6:
                self._add(entries, ACC_TAX_IN, debit=tax)
            self._add(entries, ACC_AP, credit=net_total)

        elif doc_type == "Purchase Return":
            self._add(entries, ACC_AP, debit=net_total)
            self._add(entries, ACC_INVENTORY, credit=net_sales)
            if tax > 1e-6:
                self._add(entries, ACC_TAX_IN, credit=tax)

        elif doc_type == "Delivery Order":
            total_cogs = sum(
                float(line["quantity"]) * self.document_repo.get_avg_cost(
                    conn, line["item_code"]
                ) for line in lines
            )
            if total_cogs > 1e-6:
                self._add(entries, ACC_COGS, debit=total_cogs)
                self._add(entries, ACC_INVENTORY, credit=total_cogs)

        elif doc_type == "Sales Invoice":
            self._add(entries, ACC_AR, debit=net_total)
            self._add(entries, ACC_SALES, credit=net_sales)
            if tax > 1e-6:
                self._add(entries, ACC_TAX_OUT, credit=tax)

        elif doc_type == "Direct Sales":
            self._add(entries, ACC_AR, debit=net_total)
            self._add(entries, ACC_SALES, credit=net_sales)
            if tax > 1e-6:
                self._add(entries, ACC_TAX_OUT, credit=tax)
            total_cogs = sum(
                float(line["quantity"]) * self.document_repo.get_avg_cost(
                    conn, line["item_code"]
                ) for line in lines
            )
            if total_cogs > 1e-6:
                self._add(entries, ACC_COGS, debit=total_cogs)
                self._add(entries, ACC_INVENTORY, credit=total_cogs)

        elif doc_type == "Sales Return":
            self._add(entries, ACC_SALES, debit=net_sales)
            if tax > 1e-6:
                self._add(entries, ACC_TAX_OUT, debit=tax)
            self._add(entries, ACC_AR, credit=net_total)
            total_cogs = sum(
                float(line["quantity"]) * self.document_repo.get_avg_cost(
                    conn, line["item_code"]
                ) for line in lines
            )
            if total_cogs > 1e-6:
                self._add(entries, ACC_INVENTORY, debit=total_cogs)
                self._add(entries, ACC_COGS, credit=total_cogs)
        
        elif doc_type == "Production / Work Order":
            total_wip = 0.0
            for line in lines:
                output_item = line["item_code"]
                output_qty = float(line["quantity"])
                bom_row = conn.execute(
                    "SELECT id FROM boms WHERE output_item_code=? AND active=1",
                    (output_item,),
                ).fetchone()
                components = conn.execute(
                    "SELECT component_item_code, quantity "
                    "FROM bom_components WHERE bom_id=?",
                    (bom_row["id"],),
                ).fetchall() if bom_row else []
                if components:
                    for comp in components:
                        comp_qty = output_qty * float(comp["quantity"])
                        total_wip += comp_qty * self.document_repo.get_avg_cost(
                            conn, comp["component_item_code"]
                        )
                else:
                    total_wip += output_qty * float(line["unit_price"])
            if total_wip > 1e-6:
                self._add(entries, ACC_WIP, debit=total_wip)
                self._add(entries, ACC_INVENTORY, credit=total_wip)
                self._add(entries, ACC_INVENTORY, debit=total_wip)
                self._add(entries, ACC_WIP, credit=total_wip)

        if not entries:
            return

        entry_id = self.journal_repo.insert_entry(
            conn, date_iso, doc_type, doc_number,
            f"{doc_type} {doc_number}",
        )
        for account, debit, credit in entries:
            self.journal_repo.insert_line(conn, entry_id, account, debit, credit)