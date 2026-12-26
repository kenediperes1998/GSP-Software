"""Modal picker untuk memilih dokumen sumber (PO/SO/GRN/DO) yang posted.

Acceptance (FEAT-001):
- Filter by document_type
- Hanya tampilkan dokumen berstatus 'posted'
- Search by nomor dokumen / partner
- Double-click / Enter → return pilihan
"""
from __future__ import annotations

from tkinter import ttk

import customtkinter as ctk

from ui.components import style_tree, ui_font


class DocumentPicker(ctk.CTkToplevel):
    def __init__(
        self,
        parent,
        database,
        document_type: str,
        title: str | None = None,
    ):
        super().__init__(parent)
        self.title(title or f"Pilih {document_type}")
        self.geometry("760x500")
        self.minsize(600, 380)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self.database = database
        self.document_type = document_type
        self.result: dict | None = None
        self._all_docs: list[dict] = []

        self._build_ui()
        self._load_documents()

        self.search_entry.focus_set()
        self.bind("<Escape>", lambda _e: self._cancel())

    def _build_ui(self) -> None:
        search_frame = ctk.CTkFrame(self, fg_color="transparent")
        search_frame.pack(fill="x", padx=12, pady=(12, 6))
        ctk.CTkLabel(search_frame, text="Cari:").pack(side="left")
        self.search_entry = ctk.CTkEntry(
            search_frame, width=420,
            placeholder_text="Nomor dokumen atau partner...",
        )
        self.search_entry.pack(side="left", padx=(6, 0), fill="x", expand=True)
        self.search_entry.bind("<KeyRelease>", lambda _e: self._apply_filter())
        self.search_entry.bind("<Return>", lambda _e: self._select_current())

        tree_wrap = ctk.CTkFrame(self, fg_color="transparent")
        tree_wrap.pack(fill="both", expand=True, padx=12, pady=6)

        style_tree()
        columns = ("number", "date", "partner", "total", "reference")
        self.tree = ttk.Treeview(
            tree_wrap, columns=columns, show="headings",
            style="Modern.Treeview", height=16,
        )
        self.tree.heading("number", text="Nomor")
        self.tree.heading("date", text="Tanggal")
        self.tree.heading("partner", text="Partner")
        self.tree.heading("total", text="Total")
        self.tree.heading("reference", text="Referensi")
        self.tree.column("number", width=140, anchor="w")
        self.tree.column("date", width=100, anchor="w")
        self.tree.column("partner", width=200, anchor="w")
        self.tree.column("total", width=130, anchor="e")
        self.tree.column("reference", width=140, anchor="w")

        scrollbar = ctk.CTkScrollbar(tree_wrap, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.tree.bind("<Double-1>", lambda _e: self._select_current())
        self.tree.bind("<Return>", lambda _e: self._select_current())

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=12, pady=(6, 12))
        self.status_label = ctk.CTkLabel(btn_frame, text="", anchor="w")
        self.status_label.pack(side="left")
        ctk.CTkButton(
            btn_frame, text="Batal", width=100, fg_color="#64748b",
            command=self._cancel,
        ).pack(side="right", padx=(6, 0))
        ctk.CTkButton(
            btn_frame, text="Pilih", width=100, fg_color="#059669",
            command=self._select_current,
        ).pack(side="right")

    def _load_documents(self) -> None:
        self._all_docs = []
        try:
            rows = self.database.fetchall(
                "SELECT d.document_number, d.document_date, "
                "       COALESCE(p.partner_name, d.partner_code, '') "
                "         AS partner_name, "
                "       d.net_total, d.reference_number "
                "FROM documents d "
                "LEFT JOIN partners p ON p.partner_code = d.partner_code "
                "WHERE d.document_type = ? AND d.status = 'posted' "
                "ORDER BY d.id DESC LIMIT 500",
                (self.document_type,),
            )
            for r in rows:
                self._all_docs.append({
                    "document_number": r["document_number"],
                    "document_date": r["document_date"],
                    "partner_name": r["partner_name"] or "",
                    "partner_code": r["partner_code"] if "partner_code" in r.keys() else "",
                    "net_total": float(r["net_total"] or 0),
                    "reference_number": r["reference_number"] or "",
                })
        except Exception as exc:  # pragma: no cover
            self.status_label.configure(
                text=f"Gagal memuat dokumen: {exc}", text_color="#dc2626",
            )
        self._apply_filter()

    def _visible_docs(self) -> list[dict]:
        q = self.search_entry.get().strip().lower()
        if not q:
            return self._all_docs
        return [
            d for d in self._all_docs
            if q in d["document_number"].lower()
            or q in d["partner_name"].lower()
        ]

    def _apply_filter(self) -> None:
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        visible = self._visible_docs()
        for i, d in enumerate(visible):
            self.tree.insert(
                "", "end", iid=d["document_number"],
                values=(
                    d["document_number"], d["document_date"],
                    d["partner_name"], f"{d['net_total']:,.2f}",
                    d["reference_number"],
                ),
                tags=("odd",) if i % 2 else (),
            )
        self.status_label.configure(
            text=f"{len(visible)} dari {len(self._all_docs)} dokumen posted",
        )

    def _select_current(self) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        number = sel[0]
        for d in self._all_docs:
            if d["document_number"] == number:
                self.result = d
                self.destroy()
                return

    def _cancel(self) -> None:
        self.result = None
        self.destroy()