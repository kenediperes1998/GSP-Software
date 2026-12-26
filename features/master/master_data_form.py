import sqlite3
from tkinter import messagebox, ttk

import customtkinter as ctk

from features.base_form import BaseForm
from services.report_cache import invalidate_report_cache
from ui.components import Toast, ui_font
from ui.widgets.autocomplete_combo import AutocompleteCombo

try:
    from models.database import DatabaseError
except ImportError:
    DatabaseError = sqlite3.Error


class MasterDataForm(BaseForm):
    """CRUD terkontrol untuk barang, partner, dan gudang (split view tanpa tab)."""
    ALLOWED_TABLES = frozenset({"items", "partners", "warehouses"})

    def __init__(self, master, title, table, kind="", fields=()):
        if table not in self.ALLOWED_TABLES:
            raise ValueError(f"Tabel master tidak dikenali: {table}")
        super().__init__(master, title, 1000, 680)
        self.database = master.database
        self.table = table
        self.kind = kind
        self.fields = fields
        self.record_id = None
        self.inputs = {}

        body = ctk.CTkFrame(self.content, fg_color="transparent")
        body.pack(expand=True, fill="both", padx=8, pady=8)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        # ---------------- Panel form (kiri) ----------------
        form_card = ctk.CTkFrame(
            body, fg_color="white", corner_radius=10,
            border_width=1, border_color="#e2e8f0",
        )
        form_card.grid(row=0, column=0, sticky="nsw", padx=(0, 12))
        form_card.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            form_card, text=title,
            font=ui_font(14, "bold"), text_color="#1e293b",
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=16, pady=(14, 8))

        for index, (key, label, default) in enumerate(self.fields, start=1):
            ctk.CTkLabel(
                form_card, text=f"{label}:", width=140, anchor="w",
            ).grid(row=index, column=0, sticky="w", padx=(16, 8), pady=5)
            if key == "active":
                widget = ctk.CTkCheckBox(form_card, text="Aktif")
                if default:
                    widget.select()
            else:
                widget = ctk.CTkEntry(form_card, width=240)
                if default:
                    widget.insert(0, str(default))
            widget.grid(row=index, column=1, sticky="w", padx=(0, 16), pady=5)
            self.inputs[key] = widget

        actions = ctk.CTkFrame(form_card, fg_color="transparent")
        actions.grid(
            row=len(self.fields) + 1, column=0, columnspan=2,
            sticky="w", padx=16, pady=(14, 16),
        )
        ctk.CTkButton(actions, text="Simpan", width=90, command=self.save).pack(
            side="left", padx=(0, 6)
        )
        ctk.CTkButton(actions, text="Baru", width=70, command=self.new_record).pack(
            side="left", padx=6
        )
        ctk.CTkButton(
            actions, text="Nonaktifkan", width=110, fg_color="#b91c1c",
            hover_color="#991b1b", command=self.deactivate,
        ).pack(side="left", padx=6)

        # ---------------- Panel tabel (kanan) ----------------
        table_card = ctk.CTkFrame(
            body, fg_color="white", corner_radius=10,
            border_width=1, border_color="#e2e8f0",
        )
        table_card.grid(row=0, column=1, sticky="nsew")
        table_card.grid_rowconfigure(1, weight=1)
        table_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            table_card, text=f"Daftar {title}",
            font=ui_font(14, "bold"), text_color="#1e293b",
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(14, 8))

        columns = tuple(key for key, _, _ in self.fields if key != "active")
        self.tree = ttk.Treeview(
            table_card, columns=columns, show="headings", height=18,
        )
        for key, label, _ in self.fields:
            if key != "active":
                self.tree.heading(key, text=label)
                self.tree.column(
                    key,
                    width=max(110, 900 // max(len(columns), 1)),
                    anchor="w",
                )
        self.tree.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 14))
        self.tree.bind("<<TreeviewSelect>>", self.select_record)

        self.toolbar_buttons["➕ New"].configure(command=self.new_record)
        self.toolbar_buttons["💾 Save"].configure(command=self.save)
        self.toolbar_buttons["🔍 Find"].configure(command=self.search)
        self.toolbar_buttons["❌ Delete"].configure(command=self.deactivate)
        self.refresh()

    def _values(self):
        values = {}
        for key, _, _ in self.fields:
            widget = self.inputs[key]
            values[key] = (
                bool(widget.get()) if key == "active" else widget.get().strip()
            )
        if self.table == "partners":
            values["type"] = self.kind
        return values

    def save(self):
        try:
            self.record_id = self.database.save_master(
                self.table, self._values(), self.record_id
            )
        except (ValueError, sqlite3.Error, DatabaseError) as error:
            self.show_inline_error(error)
            return
        self.refresh()
        invalidate_report_cache(self.database)
        AutocompleteCombo.invalidate_cache()
        self.clear_inline_error()
        Toast(self.app, "Data berhasil disimpan.")

    def refresh(self):
        for row_id in self.tree.get_children():
            self.tree.delete(row_id)
        for row in self.database.list_master(self.table, self.kind):
            displayed = []
            for key, _, _ in self.fields:
                if key != "active":
                    displayed.append(row[key] if key in row.keys() else "")
            self.tree.insert("", "end", iid=str(row["id"]), values=displayed)

    def select_record(self, _event=None):
        selected = self.tree.selection()
        if not selected:
            return
        self.record_id = int(selected[0])
        row = self.database.fetchone(
            f"SELECT * FROM {self.table} WHERE id=?", (self.record_id,)
        )
        if not row:
            return
        for key, _, _ in self.fields:
            widget = self.inputs[key]
            value = row[key] if key in row.keys() else ""
            if key == "active":
                widget.select() if value else widget.deselect()
            else:
                widget.delete(0, "end")
                widget.insert(0, "" if value is None else str(value))

    def new_record(self):
        self.clear_inline_error()
        self.record_id = None
        for key, _, default in self.fields:
            widget = self.inputs[key]
            if key == "active":
                widget.select() if default else widget.deselect()
            else:
                widget.delete(0, "end")
                if default:
                    widget.insert(0, str(default))
        self.tree.selection_remove(self.tree.selection())

    def deactivate(self):
        if self.record_id is None:
            self.show_inline_error("Pilih record yang akan dinonaktifkan.")
            return
        if not messagebox.askyesno(
            "Nonaktifkan Master",
            "Nonaktifkan record ini?\n"
            "Record tidak dihapus dan tetap dapat direferensi oleh transaksi lama.",
            parent=self,
        ):
            return
        values = self._values()
        values["active"] = False
        try:
            self.database.save_master(self.table, values, self.record_id)
        except (ValueError, sqlite3.Error, DatabaseError) as error:
            self.show_inline_error(error)
            return
        self.refresh()
        invalidate_report_cache(self.database)
        AutocompleteCombo.invalidate_cache()
        self.new_record()

    def search(self):
        search_text = ctk.CTkInputDialog(
            text="Masukkan kode atau nama untuk mencari:",
            title="Cari Master",
        ).get_input()
        if not search_text:
            return
        code_column, name_column = {
            "items": ("item_code", "item_name"),
            "partners": ("partner_code", "partner_name"),
            "warehouses": ("warehouse_code", "warehouse_name"),
        }[self.table]
        sql = (
            f"SELECT id FROM {self.table} WHERE "
            f"({code_column} LIKE ? OR {name_column} LIKE ?)"
        )
        parameters = [f"%{search_text}%", f"%{search_text}%"]
        if self.table == "partners":
            sql += " AND partner_type=?"
            parameters.append(self.kind)
        sql += " ORDER BY id LIMIT 1"
        match = self.database.fetchone(sql, parameters)
        if match and self.tree.exists(str(match["id"])):
            self.tree.selection_set(str(match["id"]))
            self.tree.see(str(match["id"]))
            self.select_record()
        else:
            Toast(self.app, "Data tidak ditemukan.", "info")