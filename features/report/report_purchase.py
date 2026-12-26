"""Laporan pembelian (Purchase Report).

Fitur di atas ReportForm:
- Mode Summary/Detail/Outstanding/Aging/Payment/Mutation (dari base).
- Filter Document Type: All / Purchase Order / Goods Received Note /
  Purchase Invoice / Direct Purchase / Purchase Return.

Catatan implementasi:
Filter Document Type bergantung pada `models.database.get_report_rows()`
mengembalikan kolom ``document_type`` di setiap row. Bila DB tidak
mengembalikan kolom tersebut, laporan tetap menampilkan seluruh dokumen
pembelian dan menampilkan toast info sekali (tidak memalsukan hasil).
"""

import customtkinter as ctk

from features.base_form import ReportForm
from ui.components import Toast

PURCHASE_DOCUMENT_TYPES = {
    "All": (),
    "Purchase Order": ("Purchase Order",),
    "Goods Received Note": ("Goods Received Note",),
    "Purchase Invoice": ("Purchase Invoice",),
    "Direct Purchase": ("Direct Purchase",),
    "Purchase Return": ("Purchase Return",),
}


class PurchaseReportForm(ReportForm):
    """Laporan pembelian dengan filter jenis dokumen tambahan."""

    def __init__(self, master):
        super().__init__(master, "Purchase Report", (
            "Document", "Date", "Partner", "Item", "Qty", "Amount", "Status"
        ))
        self._document_type = "All"
        self._doc_type_warned = False
        self._add_document_type_filter()

    # ---------- UI: dropdown filter tambahan ----------
    def _add_document_type_filter(self):
        wrapper = ctk.CTkFrame(self.content, fg_color="transparent")
        wrapper.pack(fill="x", pady=(0, 8), before=self.tree.master)
        ctk.CTkLabel(wrapper, text="Document Type:").pack(side="left", padx=(0, 5))
        self.doc_type_menu = ctk.CTkOptionMenu(
            wrapper,
            values=list(PURCHASE_DOCUMENT_TYPES.keys()),
            width=190,
            command=self._on_document_type_change,
        )
        self.doc_type_menu.set("All")
        self.doc_type_menu.pack(side="left")

    def _on_document_type_change(self, value):
        self._document_type = value

    # ---------- sisipkan kolom Document Type ke tree ----------
    def _set_tree_columns(self, headings):
        headings = tuple(headings)
        if self.report_mode != "Mutation" and "Document Type" not in headings:
            headings = headings + ("Document Type",)
        super()._set_tree_columns(headings)

    # ---------- filter setelah Process ----------
    def process_report(self, bypass_cache=False):
        super().process_report(bypass_cache=bypass_cache)
        self._filter_tree_by_document_type()

    def _filter_tree_by_document_type(self):
        allowed = PURCHASE_DOCUMENT_TYPES.get(self._document_type, ())
        if not allowed:
            return
        columns = list(self.tree["columns"])
        if "Document Type" not in columns:
            return
        idx = columns.index("Document Type")
        rows = list(self.tree.get_children())
        if not rows:
            return

        allowed_lower = {value.lower() for value in allowed}
        typed = False
        to_delete = []
        for row_id in rows:
            values = self.tree.item(row_id, "values")
            if idx >= len(values):
                continue
            doc_type = str(values[idx]).strip()
            if not doc_type:
                continue
            typed = True
            if doc_type.lower() not in allowed_lower:
                to_delete.append(row_id)

        if not typed:
            if not self._doc_type_warned:
                self._doc_type_warned = True
                Toast(
                    self.app,
                    "Filter Document Type membutuhkan get_report_rows() "
                    "mengembalikan kolom 'document_type'. Menampilkan semua "
                    "dokumen pembelian.",
                    "info", 6000,
                )
            return

        for row_id in to_delete:
            self.tree.delete(row_id)

        visible = len(self.tree.get_children())
        self.summary_label.configure(
            text=f"{visible} baris | filter: {self._document_type}"
        )

    # ---------- reset filter tambahan saat Clear ----------
    def clear_filters(self):
        super().clear_filters()
        if hasattr(self, "doc_type_menu"):
            self.doc_type_menu.set("All")
            self._document_type = "All"