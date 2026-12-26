"""Modal picker untuk memilih item dari database.

Acceptance (FEAT-001):
- Search by kode/nama (real-time filter)
- Treeview: kode, nama, grup, harga, UOM
- Double-click / Enter → return pilihan
- Escape → batal
- price_field: "sales_price" (untuk dokumen penjualan) atau
  "last_purchase" (untuk dokumen pembelian)
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

import customtkinter as ctk

from ui.components import style_tree, ui_font


class ItemPicker(ctk.CTkToplevel):
    """Modal dialog untuk memilih item.

    Usage:
        picker = ItemPicker(parent, database, price_field="sales_price")
        parent.wait_window(picker)
        if picker.result:
            code  = picker.result["item_code"]
            price = picker.result["price"]
    """

    def __init__(
        self,
        parent,
        database,
        title: str = "Pilih Item",
        price_field: str = "sales_price",
    ):
        super().__init__(parent)
        self.title(title)
        self.geometry("760x540")
        self.minsize(600, 400)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        if price_field not in ("sales_price", "last_purchase"):
            price_field = "sales_price"

        self.database = database
        self.price_field = price_field
        self.result: dict | None = None
        self._all_items: list[dict] = []

        self._build_ui()
        self._load_items()

        self.search_entry.focus_set()
        self.bind("<Escape>", lambda _e: self._cancel())

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        search_frame = ctk.CTkFrame(self, fg_color="transparent")
        search_frame.pack(fill="x", padx=12, pady=(12, 6))
        ctk.CTkLabel(search_frame, text="Cari:").pack(side="left")
        self.search_entry = ctk.CTkEntry(
            search_frame, width=420,
            placeholder_text="Kode atau nama item...",
        )
        self.search_entry.pack(side="left", padx=(6, 0), fill="x", expand=True)
        self.search_entry.bind("<KeyRelease>", lambda _e: self._apply_filter())
        self.search_entry.bind("<Return>", lambda _e: self._select_current())

        tree_wrap = ctk.CTkFrame(self, fg_color="transparent")
        tree_wrap.pack(fill="both", expand=True, padx=12, pady=6)

        style_tree()
        columns = ("code", "name", "group", "price", "uom")
        self.tree = ttk.Treeview(
            tree_wrap, columns=columns, show="headings",
            style="Modern.Treeview", height=16,
        )
        self.tree.heading("code", text="Kode")
        self.tree.heading("name", text="Nama")
        self.tree.heading("group", text="Grup")
        self.tree.heading("price", text="Harga")
        self.tree.heading("uom", text="UOM")
        self.tree.column("code", width=120, anchor="w")
        self.tree.column("name", width=300, anchor="w")
        self.tree.column("group", width=110, anchor="w")
        self.tree.column("price", width=120, anchor="e")
        self.tree.column("uom", width=60, anchor="w")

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

    # --------------------------------------------------------------- Data
    def _load_items(self) -> None:
        self._all_items = []
        try:
            rows = self.database.fetchall(
                "SELECT item_code, item_name, item_group, "
                f"{self.price_field} AS price, uom "
                "FROM items WHERE active = 1 "
                "ORDER BY item_code"
            )
            for r in rows:
                self._all_items.append({
                    "item_code": r["item_code"],
                    "item_name": r["item_name"] or "",
                    "item_group": r["item_group"] or "",
                    "price": float(r["price"] or 0),
                    "uom": r["uom"] or "PCS",
                })
        except Exception as exc:  # pragma: no cover - UI path
            self.status_label.configure(
                text=f"Gagal memuat item: {exc}", text_color="#dc2626",
            )
        self._apply_filter()

    def _visible_items(self) -> list[dict]:
        q = self.search_entry.get().strip().lower()
        if not q:
            return self._all_items
        return [
            it for it in self._all_items
            if q in it["item_code"].lower() or q in it["item_name"].lower()
        ]

    def _apply_filter(self) -> None:
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        visible = self._visible_items()
        for i, item in enumerate(visible):
            self.tree.insert(
                "", "end", iid=item["item_code"],
                values=(
                    item["item_code"], item["item_name"],
                    item["item_group"], f"{item['price']:,.2f}", item["uom"],
                ),
                tags=("odd",) if i % 2 else (),
            )
        self.status_label.configure(
            text=f"{len(visible)} dari {len(self._all_items)} item",
        )

    # ------------------------------------------------------------ Action
    def _select_current(self) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        code = sel[0]
        for it in self._all_items:
            if it["item_code"] == code:
                self.result = it
                self.destroy()
                return

    def _cancel(self) -> None:
        self.result = None
        self.destroy()