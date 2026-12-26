import sqlite3
from tkinter import simpledialog, ttk

import customtkinter as ctk

from config import (
    CARD_BG,
    FORM_BG,
    FORM_LABEL_COLOR,
    FORM_TOOLBAR_BG,
    FORM_TOOLBAR_BORDER,
    TEXT_PRIMARY,
)
from features.base_form import BaseForm
from ui.components import Toast, ui_font

try:
    from models.database import DatabaseError
except ImportError:
    DatabaseError = sqlite3.Error


class BillOfMaterialsForm(BaseForm):
    def __init__(self, master):
        super().__init__(master, "Bill of Materials", 1080, 680)
        self.database = master.database

        body = ctk.CTkFrame(self.content, fg_color="transparent")
        body.pack(expand=True, fill="both", padx=8, pady=8)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        # ---------------- Panel kiri (editing) ----------------
        editing = ctk.CTkFrame(
            body, fg_color="white", corner_radius=10,
            border_width=1, border_color="#e2e8f0",
        )
        editing.grid(row=0, column=0, sticky="ns", padx=(0, 12))
        editing.grid_columnconfigure(0, weight=1)
        editing.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(
            editing, text="Editing BOM",
            font=ui_font(14, "bold"), text_color="#1e293b",
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(14, 8))

        item_frame = ctk.CTkFrame(editing, fg_color="transparent")
        item_frame.grid(row=1, column=0, sticky="ew", padx=16)
        ctk.CTkLabel(item_frame, text="Item Hasil (kode):", anchor="w").pack(
            anchor="w"
        )
        self.output_entry = ctk.CTkEntry(item_frame, width=380)
        self.output_entry.pack(anchor="w", pady=(4, 10))

        self.component_tree = ttk.Treeview(
            editing,
            columns=("item_code", "item_name", "quantity", "uom"),
            show="headings",
            height=14,
        )
        self._configure_tree(self.component_tree)
        self.component_tree.grid(row=2, column=0, sticky="nsew", padx=16)

        actions = ctk.CTkFrame(editing, fg_color="transparent")
        actions.grid(row=3, column=0, sticky="ew", padx=16, pady=12)
        ctk.CTkButton(
            actions, text="Tambah Komponen", command=self.add_component
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            actions, text="Hapus Komponen", command=self.remove_component
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            actions, text="BOM Baru", command=self.new_bom
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            actions, text="Simpan BOM", fg_color="#059669", command=self.save
        ).pack(side="right")

        # ---------------- Panel kanan (browsing) ----------------
        browsing = ctk.CTkFrame(
            body, fg_color="white", corner_radius=10,
            border_width=1, border_color="#e2e8f0",
        )
        browsing.grid(row=0, column=1, sticky="nsew")
        browsing.grid_rowconfigure(1, weight=1)
        browsing.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            browsing, text="Daftar BOM",
            font=ui_font(14, "bold"), text_color="#1e293b",
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(14, 8))

        self.bom_tree = ttk.Treeview(
            browsing,
            columns=("output_item_code", "item_name", "component_count", "active"),
            show="headings",
            height=18,
        )
        for column, heading, width in (
            ("output_item_code", "Item Hasil", 160),
            ("item_name", "Nama Barang", 260),
            ("component_count", "Jumlah Komponen", 150),
            ("active", "Aktif", 80),
        ):
            self.bom_tree.heading(column, text=heading)
            self.bom_tree.column(column, width=width)
        self.bom_tree.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 14))
        self.bom_tree.bind("<<TreeviewSelect>>", self.select_bom)

        self.toolbar_buttons["💾 Save"].configure(command=self.save)
        self.toolbar_buttons["➕ New"].configure(command=self.new_bom)
        self.refresh()

    @staticmethod
    def _configure_tree(tree):
        for column, heading, width in (
            ("item_code", "Kode Komponen", 140),
            ("item_name", "Nama Komponen", 280),
            ("quantity", "Qty per Hasil", 110),
            ("uom", "UOM", 90),
        ):
            tree.heading(column, text=heading)
            tree.column(column, width=width)

    def add_component(self):
        from ui.pickers import ItemPicker
        picker = ItemPicker(
            self, self.database,
            title="Pilih Komponen BOM",
            price_field="last_purchase",
        )
        self.wait_window(picker)
        if not picker.result:
            return
        code = picker.result["item_code"]
        item = self.database.fetchone(
            "SELECT item_name, active FROM items WHERE item_code=?",
            (code.strip(),),
        )
        if not item or not item["active"]:
            self.show_inline_error("Komponen tidak ditemukan atau tidak aktif.")
            return

        quantity = simpledialog.askstring(
            "Kuantitas",
            "Jumlah komponen per 1 item hasil:",
            initialvalue="1",
            parent=self,
        )
        if quantity is None:
            return
        try:
            if float(quantity) <= 0:
                raise ValueError
        except ValueError:
            self.show_inline_error("Kuantitas harus lebih besar dari nol.")
            return
        uom = simpledialog.askstring(
            "Satuan", "Satuan:", initialvalue="PCS", parent=self
        )
        self.component_tree.insert(
            "", "end",
            values=(
                code.strip(), item["item_name"], float(quantity), uom or "PCS"
            ),
        )

    def remove_component(self):
        for row_id in self.component_tree.selection():
            self.component_tree.delete(row_id)

    def save(self):
        components = [
            {
                "item_code": self.component_tree.item(row_id, "values")[0],
                "quantity": self.component_tree.item(row_id, "values")[2],
                "uom": self.component_tree.item(row_id, "values")[3],
            }
            for row_id in self.component_tree.get_children()
        ]
        try:
            self.database.save_bom(self.output_entry.get(), components)
        except (ValueError, sqlite3.Error, DatabaseError) as error:
            self.show_inline_error(error)
            return
        self.refresh()
        self.clear_inline_error()
        Toast(self.app, "Bill of Materials berhasil disimpan.")

    def refresh(self):
        for row_id in self.bom_tree.get_children():
            self.bom_tree.delete(row_id)
        for bom in self.database.list_boms():
            self.bom_tree.insert(
                "", "end", iid=str(bom["id"]),
                values=(
                    bom["output_item_code"], bom["item_name"],
                    bom["component_count"], "Ya" if bom["active"] else "Tidak",
                ),
            )

    def select_bom(self, _event=None):
        selected = self.bom_tree.selection()
        if not selected:
            return
        output_code = self.bom_tree.item(selected[0], "values")[0]
        self.output_entry.delete(0, "end")
        self.output_entry.insert(0, output_code)
        for row_id in self.component_tree.get_children():
            self.component_tree.delete(row_id)
        for index, component in enumerate(self.database.get_bom(output_code)):
            self.component_tree.insert(
                "", "end", iid=f"component-{index}",
                values=(
                    component["component_item_code"], component["item_name"],
                    component["quantity"], component["uom"],
                ),
            )

    def new_bom(self):
        self.output_entry.delete(0, "end")
        for row_id in self.component_tree.get_children():
            self.component_tree.delete(row_id)
        self.output_entry.focus_set()