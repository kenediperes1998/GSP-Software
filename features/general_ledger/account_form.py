import sqlite3
from tkinter import ttk

import customtkinter as ctk

from features.base_form import BaseForm
from ui.components import Toast, ui_font

try:
    from models.database import DatabaseError
except ImportError:
    DatabaseError = sqlite3.Error


class AccountForm(BaseForm):
    def __init__(self, master):
        super().__init__(master, "Account", 1000, 680)
        self.database = master.database

        body = ctk.CTkFrame(self.content, fg_color="transparent")
        body.pack(expand=True, fill="both", padx=8, pady=8)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        # ---------------- Panel form (kiri) ----------------
        editing = ctk.CTkFrame(
            body, fg_color="white", corner_radius=10,
            border_width=1, border_color="#e2e8f0",
        )
        editing.grid(row=0, column=0, sticky="nsw", padx=(0, 12))
        editing.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            editing, text="Editing Akun",
            font=ui_font(14, "bold"), text_color="#1e293b",
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=16, pady=(14, 8))

        self.code_entry = ctk.CTkEntry(editing, width=240)
        self.name_entry = ctk.CTkEntry(editing, width=240)
        self.type_select = ctk.CTkOptionMenu(
            editing,
            values=["Asset", "Liability", "Equity", "Revenue", "Expense"],
            width=240,
        )
        self.type_select.set("Asset")
        fields = [
            ("Account Code", self.code_entry),
            ("Account Name", self.name_entry),
            ("Account Type", self.type_select),
        ]
        for row, (label, widget) in enumerate(fields, start=1):
            ctk.CTkLabel(
                editing, text=label + ":", width=130, anchor="w",
            ).grid(row=row, column=0, sticky="w", padx=(16, 8), pady=8)
            widget.grid(row=row, column=1, sticky="w", padx=(0, 16), pady=8)
        ctk.CTkButton(editing, text="Simpan Akun", command=self.save_account).grid(
            row=len(fields) + 1, column=0, columnspan=2,
            sticky="w", padx=16, pady=(14, 16),
        )

        # ---------------- Panel tabel (kanan) ----------------
        browsing = ctk.CTkFrame(
            body, fg_color="white", corner_radius=10,
            border_width=1, border_color="#e2e8f0",
        )
        browsing.grid(row=0, column=1, sticky="nsew")
        browsing.grid_rowconfigure(1, weight=1)
        browsing.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            browsing, text="Daftar Akun",
            font=ui_font(14, "bold"), text_color="#1e293b",
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(14, 8))

        columns = (
            "account_code", "account_name", "account_type",
            "debit", "credit", "balance",
        )
        self.tree = ttk.Treeview(
            browsing, columns=columns, show="headings", height=18,
        )
        for column, heading, width in (
            ("account_code", "Account Code", 110),
            ("account_name", "Account Name", 200),
            ("account_type", "Type", 100),
            ("debit", "Debit", 110),
            ("credit", "Credit", 110),
            ("balance", "Balance", 120),
        ):
            self.tree.heading(column, text=heading)
            self.tree.column(
                column,
                width=width,
                anchor="e" if column in columns[3:] else "w",
            )
        self.tree.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 14))

        self.toolbar_buttons["💾 Save"].configure(command=self.save_account)
        self.toolbar_buttons["🔍 Find"].configure(command=self.refresh)
        self.refresh()

    def save_account(self):
        try:
            self.database.save_account(
                self.code_entry.get(),
                self.name_entry.get(),
                self.type_select.get(),
            )
        except (ValueError, sqlite3.Error, DatabaseError) as error:
            self.show_inline_error(error)
            return
        self.refresh()
        self.clear_inline_error()
        Toast(self.app, "Akun berhasil disimpan.")

    def refresh(self):
        for row_id in self.tree.get_children():
            self.tree.delete(row_id)
        for account in self.database.get_account_balances():
            self.tree.insert(
                "",
                "end",
                values=(
                    account["account_code"],
                    account["account_name"],
                    account["account_type"],
                    f"{account['debit']:,.2f}",
                    f"{account['credit']:,.2f}",
                    f"{account['balance']:,.2f}",
                ),
            )