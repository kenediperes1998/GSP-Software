"""Modal picker untuk memilih partner (customer / supplier).

Acceptance (FEAT-001):
- Filter by kind: "customer" atau "supplier"
- Search by kode/nama
- Treeview: kode, nama, kontak, telepon
- Double-click / Enter → return pilihan
"""
from __future__ import annotations

from tkinter import ttk

import customtkinter as ctk

from ui.components import style_tree, ui_font


class PartnerPicker(ctk.CTkToplevel):
    def __init__(
        self,
        parent,
        database,
        kind: str = "customer",
        title: str | None = None,
    ):
        super().__init__(parent)
        if kind not in ("customer", "supplier"):
            kind = "customer"
        self.kind = kind
        self.title(title or f"Pilih {kind.title()}")
        self.geometry("720x500")
        self.minsize(560, 380)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self.database = database
        self.result: dict | None = None
        self._all_partners: list[dict] = []

        self._build_ui()
        self._load_partners()

        self.search_entry.focus_set()
        self.bind("<Escape>", lambda _e: self._cancel())

    def _build_ui(self) -> None:
        search_frame = ctk.CTkFrame(self, fg_color="transparent")
        search_frame.pack(fill="x", padx=12, pady=(12, 6))
        ctk.CTkLabel(search_frame, text="Cari:").pack(side="left")
        self.search_entry = ctk.CTkEntry(
            search_frame, width=400,
            placeholder_text="Kode atau nama partner...",
        )
        self.search_entry.pack(side="left", padx=(6, 0), fill="x", expand=True)
        self.search_entry.bind("<KeyRelease>", lambda _e: self._apply_filter())
        self.search_entry.bind("<Return>", lambda _e: self._select_current())

        tree_wrap = ctk.CTkFrame(self, fg_color="transparent")
        tree_wrap.pack(fill="both", expand=True, padx=12, pady=6)

        style_tree()
        columns = ("code", "name", "contact", "phone")
        self.tree = ttk.Treeview(
            tree_wrap, columns=columns, show="headings",
            style="Modern.Treeview", height=16,
        )
        self.tree.heading("code", text="Kode")
        self.tree.heading("name", text="Nama")
        self.tree.heading("contact", text="Kontak")
        self.tree.heading("phone", text="Telepon")
        self.tree.column("code", width=120, anchor="w")
        self.tree.column("name", width=280, anchor="w")
        self.tree.column("contact", width=140, anchor="w")
        self.tree.column("phone", width=130, anchor="w")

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

    def _load_partners(self) -> None:
        self._all_partners = []
        try:
            rows = self.database.fetchall(
                "SELECT partner_code, partner_name, contact, phone "
                "FROM partners WHERE partner_type = ? AND active = 1 "
                "ORDER BY partner_code",
                (self.kind,),
            )
            for r in rows:
                self._all_partners.append({
                    "partner_code": r["partner_code"],
                    "partner_name": r["partner_name"] or "",
                    "contact": r["contact"] or "",
                    "phone": r["phone"] or "",
                })
        except Exception as exc:  # pragma: no cover
            self.status_label.configure(
                text=f"Gagal memuat partner: {exc}", text_color="#dc2626",
            )
        self._apply_filter()

    def _visible_partners(self) -> list[dict]:
        q = self.search_entry.get().strip().lower()
        if not q:
            return self._all_partners
        return [
            p for p in self._all_partners
            if q in p["partner_code"].lower() or q in p["partner_name"].lower()
        ]

    def _apply_filter(self) -> None:
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        visible = self._visible_partners()
        for i, p in enumerate(visible):
            self.tree.insert(
                "", "end", iid=p["partner_code"],
                values=(
                    p["partner_code"], p["partner_name"],
                    p["contact"], p["phone"],
                ),
                tags=("odd",) if i % 2 else (),
            )
        self.status_label.configure(
            text=f"{len(visible)} dari {len(self._all_partners)} partner",
        )

    def _select_current(self) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        code = sel[0]
        for p in self._all_partners:
            if p["partner_code"] == code:
                self.result = p
                self.destroy()
                return

    def _cancel(self) -> None:
        self.result = None
        self.destroy()