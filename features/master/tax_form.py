import sqlite3
from tkinter import ttk

import customtkinter as ctk

from features.base_form import BaseForm
from ui.components import Toast, ui_font

try:
    from models.database import DatabaseError
except ImportError:
    DatabaseError = sqlite3.Error


class TaxForm(BaseForm):
    def __init__(self, master):
        super().__init__(master, "Tax Configuration", 1000, 680)
        self.database = master.database
        self.tax_id = None
        self.inputs = {}

        body = ctk.CTkFrame(self.content, fg_color="transparent")
        body.pack(expand=True, fill="both", padx=8, pady=8)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        form = ctk.CTkFrame(body, fg_color="white", corner_radius=10)
        form.grid(row=0, column=0, sticky="nsw", padx=(0, 12))
        ctk.CTkLabel(
            form, text="Tax Configuration",
            font=ui_font(14, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=16, pady=14)

        for row, (key, label) in enumerate((
            ("code", "Code"), ("name", "Name"), ("rate", "Rate (%)"),
            ("account_gl", "GL Account"),
        ), start=1):
            ctk.CTkLabel(form, text=label, width=110, anchor="w").grid(
                row=row, column=0, sticky="w", padx=(16, 8), pady=5,
            )
            entry = ctk.CTkEntry(form, width=220)
            entry.grid(row=row, column=1, sticky="w", padx=(0, 16), pady=5)
            self.inputs[key] = entry

        self.active = ctk.CTkCheckBox(form, text="Aktif")
        self.active.select()
        self.active.grid(row=5, column=1, sticky="w", padx=(0, 16), pady=5)
        actions = ctk.CTkFrame(form, fg_color="transparent")
        actions.grid(row=6, column=0, columnspan=2, sticky="w", padx=16, pady=14)
        ctk.CTkButton(actions, text="Simpan", command=self.save).pack(side="left")
        ctk.CTkButton(
            actions, text="Baru", command=self.new_record,
        ).pack(side="left", padx=6)

        self.tree = ttk.Treeview(
            body, columns=("code", "name", "rate", "account_gl", "active"),
            show="headings", height=18,
        )
        for column, heading, width in (
            ("code", "Code", 120), ("name", "Name", 200),
            ("rate", "Rate (%)", 100), ("account_gl", "GL Account", 130),
            ("active", "Active", 80),
        ):
            self.tree.heading(column, text=heading)
            self.tree.column(column, width=width, anchor="w")
        self.tree.grid(row=0, column=1, sticky="nsew")
        self.tree.bind("<<TreeviewSelect>>", self.select_record)

        self.toolbar_buttons["💾 Save"].configure(command=self.save)
        self.toolbar_buttons["➕ New"].configure(command=self.new_record)
        self.refresh()

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        for row in self.database.list_taxes():
            self.tree.insert(
                "", "end", iid=str(row["id"]),
                values=(
                    row["code"], row["name"], row["rate"],
                    row["account_gl"] if row["account_gl"] is not None else "",
                    "Yes" if row["active"] else "No",
                ),
            )

    def select_record(self, _event=None):
        selected = self.tree.selection()
        if not selected:
            return
        self.tax_id = int(selected[0])
        row = self.database.fetchone(
            "SELECT * FROM taxes WHERE id=?", (self.tax_id,),
        )
        if not row:
            return
        for key in self.inputs:
            self.inputs[key].delete(0, "end")
            # FIX: jangan tampilkan "None" untuk kolom nullable.
            value = row[key] if key in row.keys() else ""
            self.inputs[key].insert(0, "" if value is None else str(value))
        self.active.select() if row["active"] else self.active.deselect()

    def new_record(self):
        self.tax_id = None
        for entry in self.inputs.values():
            entry.delete(0, "end")
        self.inputs["rate"].insert(0, "0")
        self.active.select()
        self.tree.selection_remove(self.tree.selection())

    def save(self):
        try:
            self.tax_id = self.database.save_tax(
                self.inputs["code"].get(),
                self.inputs["name"].get(),
                self.inputs["rate"].get(),
                self.inputs["account_gl"].get(),
                active=self.active.get(),
                tax_id=self.tax_id,
            )
        except (ValueError, sqlite3.Error, DatabaseError) as error:
            self.show_inline_error(error)
            return
        self.refresh()
        self.clear_inline_error()
        Toast(self.app, "Konfigurasi pajak berhasil disimpan")