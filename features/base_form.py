import csv
import datetime
import math
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

import customtkinter as ctk

from config import (
    ACCENT,
    AGING_BUCKETS_DEFAULT,
    CARD_BG,
    CARD_BORDER,
    DANGER,
    FORM_BG,
    FORM_READONLY_BG,
    FORM_REQUIRED_LABELS,
    FORM_TOOLBAR_BG,
    FORM_TOOLBAR_BORDER,
    SHOW_POST_CONFIRM_DEFAULT,
    TEXT_MUTED,
    TEXT_PRIMARY,
)
from ui.components import Toast, style_tree, ui_font, zebra_color

try:
    from models.database import DatabaseError, IntegrityError
except ImportError:
    import sqlite3

    DatabaseError = sqlite3.Error
    IntegrityError = sqlite3.IntegrityError
from models.database import Database
from services.calculations import calculate_document_totals
from services.export import export_to_xlsx
from services.printing import generate_document_pdf, open_pdf_preview
from services.report_cache import (
    get_report_cache,
    invalidate_report_cache,
    report_cache_version,
    set_report_cache,
)
from services.source_documents import reference_labels_for, resolve_source_type
from services.validation import validate_payment
from ui.pickers import DocumentPicker, ItemPicker, PartnerPicker
from ui.widgets.autocomplete_combo import AutocompleteCombo
from ui.widgets.date_entry import DateEntry

SALES_DOCUMENT_TYPES = frozenset({
    "Sales Order", "Delivery Order", "Sales Invoice",
    "Direct Sales", "Sales Return", "Sales Receipt",
    "Pre-SO Header", "Pre-SO Detail",
})


def _apply_compact_tree_style():
    """Samakan tipografi Treeview agar proporsional dan tidak terlalu besar."""
    style = ttk.Style()
    style.configure("Modern.Treeview", font=ui_font(10), rowheight=28)
    style.configure(
        "Modern.Treeview.Heading",
        font=ui_font(10, "bold"),
        padding=(6, 4),
    )


class BaseForm(ctk.CTkFrame):

    def __init__(self, master, title, width=900, height=700):
        super().__init__(master.main_area, fg_color=FORM_BG)
        self.pack(expand=True, fill="both")
        self.app = master
        self.database = master.database
        self.form_title = title
        self._destroyed = False

        self.toolbar = ctk.CTkFrame(
            self, height=48, corner_radius=0,
            fg_color=FORM_TOOLBAR_BG, border_width=1, border_color=FORM_TOOLBAR_BORDER,
        )
        self.toolbar.pack(side="top", fill="x")

        tools = ["➕ New", "💾 Save", "🔍 Find", "🖨️ Print", "❌ Delete", "⚙️ Tools"]
        self.toolbar_buttons = {}
        for tool in tools:
            button = ctk.CTkButton(
                self.toolbar, text=tool, fg_color="transparent",
                text_color=("#334155", "#e2e8f0"),
                hover_color=("#e2e8f0", "#334155"),
                width=82, height=32, corner_radius=8, font=ui_font(12),
            )
            button.pack(side="left", padx=4, pady=8)
            self.toolbar_buttons[tool] = button

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(12, 4))
        ctk.CTkLabel(
            header, text=title,
            font=ui_font(18, "bold"), text_color=TEXT_PRIMARY,
        ).pack(side="left")
        ctk.CTkButton(
            header, text="✕ Tutup", width=92, height=32, corner_radius=8,
            fg_color="#ef4444", hover_color="#dc2626", font=ui_font(12),
            command=master.show_overview,
        ).pack(side="right")

        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.pack(expand=True, fill="both", padx=20, pady=(8, 20))
        self.inline_error_label = ctk.CTkLabel(
            self.content, text="", text_color=DANGER, anchor="w",
        )

        root = self.winfo_toplevel()

        def bind_shortcut(sequence, callback):
            self._shortcut_ids[sequence] = root.bind(
                sequence,
                lambda _event: (callback(), "break")[1],
            )

        self._shortcut_ids = {
            "<Control-n>": root.bind("<Control-n>", lambda _e: self.toolbar_buttons["➕ New"].invoke()),
            "<Control-s>": root.bind("<Control-s>", lambda _e: self.toolbar_buttons["💾 Save"].invoke()),
            "<F2>": root.bind("<F2>", lambda _e: self.toolbar_buttons["🔍 Find"].invoke()),
            "<Escape>": root.bind("<Escape>", lambda _e: self.app.show_overview()),
        }
        bind_shortcut(
            "<Control-p>",
            lambda: self.toolbar_buttons["🖨️ Print"].invoke(),
        )
        bind_shortcut(
            "<Control-f>",
            lambda: self.toolbar_buttons["🔍 Find"].invoke(),
        )
        bind_shortcut("<F9>", lambda: self.toolbar_buttons["💾 Save"].invoke())
        bind_shortcut(
            "<Control-Shift-N>",
            lambda: self.toolbar_buttons["➕ New"].invoke(),
        )
        bind_shortcut(
            "<F4>",
            lambda: self.post_button.invoke()
            if hasattr(self, "post_button") else None,
        )
        bind_shortcut(
            "<F5>",
            lambda: self.process_button.invoke()
            if hasattr(self, "process_button") else None,
        )

    def show_inline_error(self, message):
        if not self.inline_error_label.winfo_manager():
            children = [
                widget for widget in self.content.winfo_children()
                if widget is not self.inline_error_label
                and widget.winfo_manager()
            ]
            kwargs = {"fill": "x", "padx": 8, "pady": (0, 5)}
            if children:
                kwargs["before"] = children[0]
            self.inline_error_label.pack(**kwargs)
        self.inline_error_label.configure(text=str(message))

    def clear_inline_error(self):
        self.inline_error_label.configure(text="")
        self.inline_error_label.pack_forget()

    def show_progress(self):
        if getattr(self, "_progress_bar", None):
            return
        self._progress_bar = ctk.CTkProgressBar(
            self.content, mode="indeterminate",
        )
        self._progress_bar.place(relx=0.5, rely=0.5, anchor="center")
        self._progress_bar.start()

    def hide_progress(self):
        progress = getattr(self, "_progress_bar", None)
        if progress:
            progress.stop()
            progress.destroy()
            self._progress_bar = None

    def destroy(self):
        self._destroyed = True
        try:
            root = self.winfo_toplevel()
            for sequence, funcid in getattr(self, "_shortcut_ids", {}).items():
                if funcid:
                    try:
                        root.unbind(sequence, funcid)
                    except tk.TclError:
                        pass
        except tk.TclError:
            pass
        super().destroy()


class PlaceholderForm(BaseForm):

    def __init__(self, master, title):
        super().__init__(master, title, 700, 500)
        ctk.CTkLabel(
            self.content,
            text=f"🚧  {title}\n\nForm ini sedang dalam pengembangan",
            font=ui_font(20, "bold"),
            text_color=TEXT_MUTED,
            justify="center",
        ).pack(expand=True)


class TransactionForm(BaseForm):

    def __init__(self, master, title, header_fields=None, width=1100, height=700):
        super().__init__(master, title, width, height)
        self.document_type = title
        self.document_id = None
        self._status = "draft"
        self._codes = {}
        # Simpan discount_percent asli per baris (keyed by tree iid) agar
        # tidak dihitung ulang dari nominal saat find_document().
        self._line_discount_percent = {}
        header_fields = header_fields or [
            ("Document Number", ""),
            ("Date", datetime.date.today().strftime("%d-%m-%Y")),
            ("Partner", ""),
            ("Warehouse", ""),
            ("Reference", ""),
        ]

        # Header fields dalam card agar terpisah visual dari entry bar.
        header_card = ctk.CTkFrame(
            self.content, fg_color=CARD_BG, corner_radius=12,
            border_width=1, border_color=CARD_BORDER,
        )
        header_card.pack(fill="x", pady=(0, 12))

        header = ctk.CTkFrame(header_card, fg_color="transparent")
        header.pack(fill="x", padx=12, pady=12)
        self.header_entries = {}

        for index, (label, value) in enumerate(header_fields):
            row, column = divmod(index, 2)
            display_label = f"{label} *:" if label in FORM_REQUIRED_LABELS else f"{label}:"
            ctk.CTkLabel(header, text=display_label, width=130, anchor="w").grid(
                row=row, column=column * 2, sticky="w", padx=(0, 8), pady=4
            )

            if label in {"Partner", "Supplier", "Customer"}:
                partner_type = (
                    "customer" if self.document_type in SALES_DOCUMENT_TYPES
                    else "supplier"
                )
                entry = _PartnerField(
                    header,
                    values_provider=lambda kind=partner_type: [
                        row["partner_code"]
                        for row in self.database.list_master("partners", kind)
                        if row["active"]
                    ],
                    cache_key=f"{id(self.database)}:partners:{partner_type}",
                    picker_kind=partner_type,
                    database=self.database,
                    width=220,
                )

            elif label == "Warehouse":
                entry = AutocompleteCombo(
                    header,
                    values_provider=lambda: [
                        row["warehouse_code"]
                        for row in self.database.list_master("warehouses")
                        if row["active"]
                    ],
                    cache_key=f"{id(self.database)}:warehouses",
                    width=220,
                )

            else:
                if label in {"Date", "Due Date", "Target Date"}:
                    entry = DateEntry(header, width=220)
                else:
                    entry = ctk.CTkEntry(header, width=220)
            entry.grid(row=row, column=column * 2 + 1, sticky="w", padx=(0, 18), pady=4)
            if value:
                entry.insert(0, value)
            self.header_entries[label] = entry

        entry_bar = ctk.CTkFrame(
            self.content, fg_color=CARD_BG, corner_radius=12,
            border_width=1, border_color=CARD_BORDER,
        )
        entry_bar.pack(fill="x", pady=(0, 12))

        # FEAT-001: in_code + tombol "⋯" untuk buka ItemPicker
        code_frame = ctk.CTkFrame(entry_bar, fg_color="transparent")
        code_frame.pack(side="left", padx=6, pady=8)
        self.in_code = ctk.CTkEntry(code_frame, placeholder_text="Kode item", width=110)
        self.in_code.pack(side="left")
        ctk.CTkButton(
            code_frame, text="⋯", width=32, height=28, corner_radius=6,
            fg_color="transparent",
            text_color=("#64748b", "#94a3b8"),
            hover_color=("#f1f5f9", "#334155"),
            border_width=1, border_color=CARD_BORDER,
            command=self._pick_item,
        ).pack(side="left", padx=(4, 0))

        self.in_qty = ctk.CTkEntry(entry_bar, placeholder_text="Qty", width=80)
        self.in_price = ctk.CTkEntry(entry_bar, placeholder_text="Harga", width=110)
        self.in_disc = ctk.CTkEntry(entry_bar, placeholder_text="Disc %", width=80)
        for widget in (self.in_qty, self.in_price, self.in_disc):
            widget.pack(side="left", padx=6, pady=8)

        ctk.CTkButton(
            entry_bar, text="＋ Tambah", width=90, height=32, corner_radius=8,
            command=self.add_line_inline,
        ).pack(side="left", padx=6)
        ctk.CTkLabel(
            entry_bar, text="Enter untuk pindah kolom", text_color=TEXT_MUTED,
            font=ui_font(11),
        ).pack(side="left", padx=10)
        self.in_code.bind("<Return>", lambda _e: self._fill_price())
        self.in_qty.bind("<Return>", lambda _e: self.in_price.focus())
        self.in_price.bind("<Return>", lambda _e: self.in_disc.focus())
        self.in_disc.bind("<Return>", lambda _e: self.add_line_inline())

        style_tree()
        _apply_compact_tree_style()
        columns = ("Item", "Description", "Qty", "UOM", "Price", "Disc", "Tax", "Total")
        tree_wrap = ctk.CTkFrame(self.content, fg_color="transparent")
        tree_wrap.pack(fill="both", expand=True)
        tree_wrap.grid_rowconfigure(0, weight=1)
        tree_wrap.grid_columnconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            tree_wrap, columns=columns, show="headings",
            style="Modern.Treeview", height=12,
        )
        scrollbar = ctk.CTkScrollbar(tree_wrap, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        column_widths = (100, 280, 70, 70, 110, 70, 70, 110)
        for column, col_width in zip(columns, column_widths):
            self.tree.heading(column, text=column, anchor="w")
            self.tree.column(
                column,
                width=col_width,
                minwidth=40,
                anchor="w",
                stretch=False,
            )
        self.tree.tag_configure("odd", background=zebra_color())

        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

        total_base = sum(column_widths)
        self._tree_resizing = False

        def _resize_columns(event=None):
            if self._tree_resizing:
                return
            width = event.width if event is not None else self.tree.winfo_width()
            if width <= 1:
                return
            new_widths = [
                max(40, int(width * base / total_base))
                for base in column_widths
            ]
            diff = width - sum(new_widths)
            if diff:
                new_widths[1] = max(40, new_widths[1] + diff)
            self._tree_resizing = True
            try:
                for column, new_width in zip(columns, new_widths):
                    self.tree.column(column, width=new_width)
            finally:
                self._tree_resizing = False

        self.tree.bind("<Configure>", _resize_columns)
        self.tree.after_idle(_resize_columns)

        footer = ctk.CTkFrame(self.content, fg_color="transparent")
        footer.pack(fill="x", pady=(12, 0))

        left_footer = ctk.CTkFrame(footer, fg_color="transparent")
        left_footer.pack(side="left", fill="y", anchor="nw")

        line_actions = ctk.CTkFrame(left_footer, fg_color="transparent")
        line_actions.pack(anchor="w")
        ctk.CTkButton(
            line_actions, text="Hapus Baris", width=100, height=32, corner_radius=8,
            command=self.remove_line,
        ).pack(side="left")
        ctk.CTkButton(
            line_actions, text="Ambil Dokumen Sumber", width=170, height=32,
            corner_radius=8, command=self.load_source_document,
        ).pack(side="left", padx=(5, 0))

        self.total_qty_label = ctk.CTkLabel(
            left_footer, text="Total Qty: 0", anchor="w",
            font=ui_font(11, "bold"), text_color=TEXT_PRIMARY,
        )
        self.total_qty_label.pack(anchor="w", pady=(8, 0))

        tax_settings = ctk.CTkFrame(left_footer, fg_color="transparent")
        tax_settings.pack(anchor="w", pady=(6, 0))
        ctk.CTkLabel(tax_settings, text="Tax Code:", font=ui_font(11)).pack(
            side="left", padx=(0, 5)
        )
        self._selected_tax_code = ""
        tax_codes = ["Custom"] + [
            row["code"] for row in self.database.list_taxes(active_only=True)
        ]
        self.tax_code_menu = ctk.CTkOptionMenu(
            tax_settings, values=tax_codes, width=125,
            command=self._on_tax_code_selected,
        )
        self.tax_code_menu.set("Custom")
        self.tax_code_menu.pack(side="left", padx=(0, 10))
        ctk.CTkLabel(tax_settings, text="Tax Rate (%):", font=ui_font(11)).pack(
            side="left", padx=(0, 5)
        )
        self.tax_rate_entry = ctk.CTkEntry(tax_settings, width=80)
        self.tax_rate_entry.insert(0, "0")
        self.tax_rate_entry.pack(side="left")
        self.tax_rate_entry.bind("<KeyRelease>", self._on_tax_rate_changed)

        totals = ctk.CTkFrame(
            footer, fg_color=CARD_BG, corner_radius=12,
            border_width=1, border_color=CARD_BORDER,
        )
        totals.pack(side="right", anchor="ne", padx=(12, 0))
        totals.grid_columnconfigure(1, weight=1)
        self.total_labels = {}
        for row, label in enumerate(("Sub Total", "Discount", "Tax", "Net Total")):
            is_net = label == "Net Total"
            label_font = ui_font(11, "bold") if is_net else ui_font(10)
            ctk.CTkLabel(
                totals, text=f"{label}:", font=label_font,
                text_color=TEXT_PRIMARY,
            ).grid(row=row, column=0, sticky="e", padx=(12, 6), pady=2)
            value = ctk.CTkLabel(
                totals, text="0.00", width=110, anchor="e",
                font=label_font,
                text_color=ACCENT if is_net else TEXT_PRIMARY,
            )
            value.grid(row=row, column=1, sticky="e", padx=(0, 12), pady=2)
            self.total_labels[label] = value

        self.toolbar_buttons["➕ New"].configure(command=self.new_document)
        self.toolbar_buttons["💾 Save"].configure(command=self.save_draft)
        self.toolbar_buttons["🔍 Find"].configure(command=self.find_document)
        self.toolbar_buttons["❌ Delete"].configure(command=self.delete_document)
        self.toolbar_buttons["🖨️ Print"].configure(command=self.print_document)
        self.post_button = ctk.CTkButton(
            self.toolbar, text="Post", fg_color="#059669", width=70,
            height=32, corner_radius=8,
            command=self.post_document,
        )
        self.post_button.pack(side="left", padx=4, pady=8)

        self.status_badge = ctk.CTkLabel(
            self.toolbar, text="DRAFT", fg_color="#f59e0b",
            text_color="white", corner_radius=8, width=70, height=28,
        )
        self.status_badge.pack(side="right", padx=12)

    # ----------------------------------------------------- Validasi internal
    def _validate_before_save(self):
        """Validasi field wajib + tax rate sebelum menyimpan.

        Date dilewati karena _save() auto-default ke hari ini saat kosong
        (perilaku lama dipertahankan untuk kompatibilitas data).
        """
        skip_labels = {"Date"}
        missing = []
        for label in FORM_REQUIRED_LABELS:
            if label in skip_labels:
                continue
            entry = self.header_entries.get(label)
            if entry is None:
                continue
            value = entry.get()
            if not value or not str(value).strip():
                missing.append(label)
        if missing:
            raise ValueError(
                "Field wajib belum diisi: " + ", ".join(sorted(missing))
            )
        tax_raw = (self.tax_rate_entry.get() or "").strip()
        if tax_raw:
            try:
                tr = float(tax_raw)
                # FIX: nan/inf lolos perbandingan <0 / >100, harus dicek finite.
                if not math.isfinite(tr) or tr < 0 or tr > 100:
                    raise ValueError
            except ValueError:
                raise ValueError(
                    f"Tax rate tidak valid: {tax_raw!r} (harus angka 0-100)"
                )

    def _insert_row(self, values, discount_percent=None):
        iid = self.tree.insert(
            "", "end", values=values,
            tags=("odd",) if len(self.tree.get_children()) % 2 else (),
        )
        self._codes[iid] = str(values[0])
        if discount_percent is not None:
            self._line_discount_percent[iid] = float(discount_percent)
        return iid

    def _clear_rows(self):
        for row_id in self.tree.get_children():
            self.tree.delete(row_id)
        self._codes.clear()
        self._line_discount_percent.clear()

    def _restripe(self):
        for index, row_id in enumerate(self.tree.get_children()):
            self.tree.item(row_id, tags=("odd",) if index % 2 else ())

    def _entry_value(self, *labels):
        for label in labels:
            entry = self.header_entries.get(label)
            if entry:
                value = entry.get()
                return value.strip() if isinstance(value, str) else ""
        return ""

    def _fill_price(self):
        item = self.database.fetchone(
            "SELECT sales_price, last_purchase, active FROM items WHERE item_code=?",
            (self.in_code.get().strip(),),
        )
        if not item or not item["active"]:
            self.show_inline_error("Item tidak ditemukan atau tidak aktif")
            return
        if self.document_type in SALES_DOCUMENT_TYPES:
            price = item["sales_price"]
        else:
            price = item["last_purchase"]
        self.in_price.delete(0, "end")
        self.in_price.insert(0, str(price))
        if not self.in_qty.get():
            self.in_qty.insert(0, "1")
        self.in_qty.focus()

    def _pick_item(self) -> None:
        """FEAT-001: buka ItemPicker dan isi field entry bar."""
        price_field = (
            "sales_price" if self.document_type in SALES_DOCUMENT_TYPES
            else "last_purchase"
        )
        picker = ItemPicker(
            self, self.database,
            title=f"Pilih Item — {self.document_type}",
            price_field=price_field,
        )
        self.wait_window(picker)
        if not picker.result:
            return
        self.in_code.delete(0, "end")
        self.in_code.insert(0, picker.result["item_code"])
        self.in_price.delete(0, "end")
        self.in_price.insert(0, str(picker.result["price"]))
        if not self.in_qty.get():
            self.in_qty.insert(0, "1")
        self.in_qty.focus()

    def _on_tax_code_selected(self, code):
        if code == "Custom":
            self._selected_tax_code = ""
            return
        tax = self.database.fetchone(
            "SELECT rate FROM taxes WHERE code=? AND active=1", (code,),
        )
        if not tax:
            raise ValueError(f"Tax code tidak aktif atau tidak ditemukan: {code}")
        self._selected_tax_code = code
        self.tax_rate_entry.delete(0, "end")
        self.tax_rate_entry.insert(0, str(tax["rate"]))
        self.recalculate()

    def _on_tax_rate_changed(self, _event=None):
        self._selected_tax_code = ""
        self.tax_code_menu.set("Custom")
        self.recalculate()

    def add_line_inline(self):
        if self._status != "draft":
            Toast(self.app, "Dokumen posted tidak dapat diubah", "error")
            return
        try:
            qty = float(self.in_qty.get() or 1)
            price = float(self.in_price.get())
            disc = float(self.in_disc.get() or 0)
            if qty <= 0 or price < 0 or not 0 <= disc <= 100:
                raise ValueError
        except ValueError:
            self.show_inline_error("Qty, harga, atau diskon tidak valid")
            return
        item = self.database.fetchone(
            "SELECT item_code, item_name, active FROM items WHERE item_code=?",
            (self.in_code.get().strip(),),
        )
        if not item or not item["active"]:
            self.show_inline_error("Item tidak ditemukan atau tidak aktif")
            return
        try:
            line_result = calculate_document_totals(
                [{"quantity": qty, "unit_price": price, "discount_percent": disc}],
                0,
            )
            total = float(line_result.subtotal - line_result.discount)
        except (ValueError, AttributeError):
            total = qty * price * (1 - disc / 100)
        self._insert_row((
            item["item_code"], item["item_name"], qty, "PCS", price, disc, "0", total,
        ), discount_percent=disc)

        for widget in (self.in_code, self.in_qty, self.in_price, self.in_disc):
            widget.delete(0, "end")
        self.in_code.focus()
        self.recalculate()

    def load_source_document(self):
        source_type = resolve_source_type(self.document_type)
        if not source_type:
            Toast(self.app, "Menu ini tidak mengambil detail dari dokumen sumber", "info")
            return

        picker = DocumentPicker(
            self, self.database, source_type,
            title=f"Pilih {source_type}",
        )
        self.wait_window(picker)
        if not picker.result:
            return
        number = picker.result["document_number"]

        try:
            source, lines = self.database.get_source_remaining(source_type, number)
        except ValueError as error:
            self.show_inline_error(error)
            return
        if not lines:
            Toast(self.app, "Semua kuantitas sumber sudah diproses", "info")
            return

        # Konfirmasi jika grid sudah berisi baris — agar input manual tidak
        # hilang tanpa peringatan saat mengganti dengan detail sumber.
        existing = len(self.tree.get_children())
        if existing and not messagebox.askyesno(
            "Ambil Dokumen Sumber",
            f"Mengganti {existing} baris yang ada dengan {len(lines)} baris "
            f"dari {number}?",
            parent=self,
        ):
            return

        reference_labels = reference_labels_for(source_type)
        for label in reference_labels:
            entry = self.header_entries.get(label)
            if entry:
                entry.delete(0, "end")
                entry.insert(0, number.strip())
                break
        for label in ("Supplier", "Customer", "Partner"):
            entry = self.header_entries.get(label)
            if entry:
                entry.delete(0, "end")
                entry.insert(0, source["partner_code"] or "")
                break
        warehouse_entry = self.header_entries.get("Warehouse")
        if warehouse_entry:
            warehouse_entry.delete(0, "end")
            warehouse_entry.insert(0, source["warehouse_code"] or "")
        self._clear_rows()
        for line in lines:
            self._insert_row((
                line["item_code"], line["item_name"] or "", line["quantity"],
                line["uom"] or "", line["unit_price"], 0, 0,
                line["quantity"] * line["unit_price"],
            ), discount_percent=0)
        self.recalculate()
        Toast(self.app, f"{len(lines)} item dengan sisa kuantitas dimuat", "info")

    def remove_line(self):
        if self._status != "draft":
            Toast(self.app, "Dokumen posted tidak dapat diubah", "error")
            return
        for row_id in self.tree.selection():
            self.tree.delete(row_id)
            self._codes.pop(row_id, None)
            self._line_discount_percent.pop(row_id, None)
        self._restripe()
        self.recalculate()

    def _lines(self):
        lines = []
        for row_id in self.tree.get_children():
            values = self.tree.item(row_id, "values")
            code = self._codes.get(row_id, str(values[0]) if values else "")
            if not values or not code.strip():
                continue
            disc_pct = self._line_discount_percent.get(row_id, values[5])
            lines.append({
                "item_code": code,
                "quantity": values[2],
                "uom": values[3],
                "unit_price": values[4],
                "discount_percent": disc_pct,
            })
        return lines

    def _lock_form(self, locked: bool):
        if not hasattr(self, "_original_fg_colors"):
            self._original_fg_colors = {}
        state = "disabled" if locked else "normal"
        # FIX: tax_code_menu ikut di-lock agar dropdown tidak bisa diubah visual
        # saat dokumen posted (meski _save() sudah menolak perubahan).
        widgets = list(self.header_entries.values()) + [
            self.in_code, self.in_qty, self.in_price, self.in_disc,
            self.tax_rate_entry, self.tax_code_menu,
        ]
        for widget in widgets:
            if locked:
                if id(widget) not in self._original_fg_colors:
                    try:
                        self._original_fg_colors[id(widget)] = widget.cget("fg_color")
                    except Exception:
                        pass
                try:
                    widget.configure(state=state, fg_color=FORM_READONLY_BG)
                except Exception:
                    try:
                        widget.configure(state=state)
                    except Exception:
                        pass
            else:
                original = self._original_fg_colors.pop(id(widget), None)
                try:
                    if original is not None:
                        widget.configure(state=state, fg_color=original)
                    else:
                        widget.configure(state=state)
                except Exception:
                    pass
        if hasattr(self, "toolbar_buttons"):
            for key in ("💾 Save", "❌ Delete"):
                try:
                    self.toolbar_buttons[key].configure(state=state)
                except tk.TclError:
                    pass
        if hasattr(self, "post_button"):
            try:
                self.post_button.configure(state=state)
            except tk.TclError:
                pass

    def recalculate(self):
        lines = self._lines()
        try:
            totals = calculate_document_totals(
                lines, self.tax_rate_entry.get() or 0,
            )
        except ValueError:
            totals = calculate_document_totals(lines, 0)

        self.total_qty_label.configure(text=f"Total Qty: {float(totals.quantity):g}")
        for label, amount in (
            ("Sub Total", totals.subtotal),
            ("Discount",  totals.discount),
            ("Tax",       totals.tax),
            ("Net Total", totals.net_total),
        ):
            self.total_labels[label].configure(text=f"{float(amount):,.2f}")

    def _save(self):
        if self._status != "draft":
            raise ValueError("Dokumen posted tidak dapat diubah")
        self._validate_before_save()

        number = self._entry_value(
            "Document Number", "PO Number", "SO Number", "GRN Number",
            "Invoice Number", "Payment Number", "Return Number", "DO Number",
            "DS Number", "WO Number", "Pre-SO Number", "Receipt Number",
            "DP Number", "Deposit Number",
        )
        if not number:
            number = self.database.next_document_number(self.document_type)
            for label, entry in self.header_entries.items():
                if "Number" in label:
                    entry.delete(0, "end")
                    entry.insert(0, number)
                    break

        date_value = self._entry_value("Date")
        if not date_value:
            date_value = datetime.date.today().strftime("%d-%m-%Y")
        partner = self._entry_value("Partner", "Supplier", "Customer")
        warehouse = self._entry_value("Warehouse")
        reference = self._entry_value(
            "Reference", "Purchase Order", "Sales Order", "GRN Reference",
            "Delivery Reference", "Invoice Reference", "Invoice / GRN", "Invoice / DO",
        )
        due_date = self._entry_value("Due Date", "Target Date")

        # Normalisasi tax rate: kosong → "0"; nilai non-numerik sudah ditolak
        # oleh _validate_before_save().
        tax_rate_value = (self.tax_rate_entry.get() or "").strip() or "0"

        self.document_id = self.database.save_document(
            self.document_type,
            number,
            date_value,
            self._lines(),
            partner_code=partner,
            warehouse_code=warehouse,
            reference_number=reference,
            due_date=due_date,
            tax_rate=tax_rate_value,
            tax_code=self._selected_tax_code,
            created_by=(getattr(self.app, "current_user", {}) or {}).get("username", ""),
            document_id=self.document_id,
        )
        return number

    def save_draft(self):
        self.toolbar_buttons["💾 Save"].configure(state="disabled")
        try:
            number = self._save()
        except (ValueError, IntegrityError, DatabaseError) as error:
            self.show_inline_error(error)
            return
        finally:
            if self._status == "draft":
                self.toolbar_buttons["💾 Save"].configure(state="normal")
        invalidate_report_cache(self.database)
        self.clear_inline_error()
        Toast(self.app, f"Draft {number} berhasil disimpan")

    def post_document(self):
        if self._status != "draft":
            Toast(
                self.app,
                f"Dokumen berstatus {self._status} tidak dapat diposting ulang",
                "info",
            )
            return

        # Validasi dulu sebelum menampilkan dialog konfirmasi agar user tidak
        # mengonfirmasi data yang toh akan gagal disimpan.
        try:
            self._validate_before_save()
        except ValueError as error:
            self.show_inline_error(error)
            return
        self.clear_inline_error()

        settings = getattr(self.app, "settings", {})
        if settings.get(
            "SHOW_POST_CONFIRM",
            settings.get("show_post_confirm", SHOW_POST_CONFIRM_DEFAULT),
        ):
            number = self._entry_value(
                "Document Number", "PO Number", "SO Number", "GRN Number",
                "Invoice Number", "Return Number", "DO Number",
            ) or "(baru)"
            net_total = self.total_labels["Net Total"].cget("text")
            date = self._entry_value("Date") or "(belum diisi)"
            partner = self._entry_value("Partner", "Supplier", "Customer") or "(none)"
            line_count = len(self.tree.get_children())
            if not messagebox.askyesno(
                "Konfirmasi Posting",
                f"Nomor: {number}\nTanggal: {date}\nPartner: {partner}\n"
                f"Total: {net_total}\nJumlah baris: {line_count}\n\n"
                "Lanjutkan posting?",
                parent=self,
            ):
                return
        self.post_button.configure(state="disabled")
        self.toolbar_buttons["💾 Save"].configure(state="disabled")
        try:
            number = self._save()
        except (ValueError, IntegrityError, DatabaseError) as error:
            self.show_inline_error(error)
            self.post_button.configure(state="normal")
            self.toolbar_buttons["💾 Save"].configure(state="normal")
            return
        invalidate_report_cache(self.database)
        self.clear_inline_error()
        self.show_progress()
        document_id = self.document_id
        database_path = self.database.path
        root = self.winfo_toplevel()

        def post():
            database = None
            error = None
            try:
                database = Database(path=database_path)
                database.post_document(document_id)
                invalidate_report_cache(self.database)
            # FIX: tangkap Exception (bukan hanya tuple spesifik) agar
            # exception tak terduga tidak membuat UI macet permanen —
            # root.after() di bawah selalu dipanggil.
            except Exception as exc:
                error = exc
            finally:
                if database is not None:
                    database.close()
            try:
                root.after(0, lambda: self._finish_post(number, error))
            except tk.TclError:
                pass

        threading.Thread(target=post, daemon=True).start()

    def _finish_post(self, number, error):
        if self._destroyed or not self.winfo_exists():
            return
        self.hide_progress()
        self.post_button.configure(state="normal")
        self.toolbar_buttons["💾 Save"].configure(state="normal")
        if error is not None:
            self.show_inline_error(error)
            return
        invalidate_report_cache(self.database)
        self._status = "posted"
        self._lock_form(True)
        self.status_badge.configure(text="POSTED", fg_color="#059669")
        Toast(self.app, f"Dokumen {number} berhasil diposting")

    def print_document(self):
        if self.document_id is None:
            Toast(self.app, "Simpan atau buka dokumen sebelum mencetak", "info")
            return
        try:
            document = self.database.fetchone(
                "SELECT * FROM documents WHERE id=?", (self.document_id,),
            )
            lines = self.database.get_document_lines(self.document_id)
            path = generate_document_pdf(document, lines)
            open_pdf_preview(path)
        except (
            ImportError, OSError, RuntimeError, ValueError, DatabaseError,
        ) as error:
            Toast(self.app, f"Gagal membuat preview PDF: {error}", "error", 5000)
            return
        Toast(self.app, "Preview PDF dibuka")

    def find_document(self):
        number = simpledialog.askstring(
            "Cari Dokumen", "Nomor dokumen:", parent=self
        )
        if not number:
            return
        document = self.database.get_document(self.document_type, number.strip())
        if not document:
            Toast(self.app, "Dokumen tidak ditemukan", "info")
            return
        self.document_id = document["id"]
        self._status = document["status"]
        header_values = {
            "Document Number": document["document_number"],
            "PO Number": document["document_number"],
            "SO Number": document["document_number"],
            "GRN Number": document["document_number"],
            "DP Number": document["document_number"],
            "DS Number": document["document_number"],
            "DO Number": document["document_number"],
            "WO Number": document["document_number"],
            "Pre-SO Number": document["document_number"],
            "Invoice Number": document["document_number"],
            "Payment Number": document["document_number"],
            "Return Number": document["document_number"],
            "Receipt Number": document["document_number"],
            "Deposit Number": document["document_number"],
            "Date": document["document_date"],
            "Partner": document["partner_code"] or "",
            "Supplier": document["partner_code"] or "",
            "Customer": document["partner_code"] or "",
            "Warehouse": document["warehouse_code"] or "",
            "Reference": document["reference_number"] or "",
            "Purchase Order": document["reference_number"] or "",
            "Sales Order": document["reference_number"] or "",
            "GRN Reference": document["reference_number"] or "",
            "Delivery Reference": document["reference_number"] or "",
            "Invoice / GRN": document["reference_number"] or "",
            "Invoice / DO": document["reference_number"] or "",
            "Due Date": document["due_date"] or "",
            "Target Date": document["due_date"] or "",
        }
        for label, entry in self.header_entries.items():
            if label in header_values:
                entry.delete(0, "end")
                entry.insert(0, header_values[label])
        net_before_tax = float(document["subtotal"] or 0) - float(document["discount"] or 0)
        tax_rate = (
            float(document["tax"] or 0) / net_before_tax * 100
            if net_before_tax else 0
        )
        self.tax_rate_entry.delete(0, "end")
        self.tax_rate_entry.insert(0, f"{tax_rate:g}")
        tax_code = document["tax_code"] if "tax_code" in document.keys() else None
        if tax_code and tax_code in self.tax_code_menu.cget("values"):
            self._selected_tax_code = tax_code
            self.tax_code_menu.set(tax_code)
        else:
            self._selected_tax_code = ""
            self.tax_code_menu.set("Custom")
        self._clear_rows()
        for line in self.database.get_document_lines(self.document_id):
            # FIX D2: pakai discount_percent dari DB jika kolom ADA — bahkan
            # saat nilainya 0. Kondisi lama `and line["discount_percent"]`
            # membuat diskon 0% jatuh ke recompute nominal (salah dan
            # melanggar kontrak yang ditulis di _lines()).
            row_keys = line.keys()
            if "discount_percent" in row_keys:
                discount_percent = float(line["discount_percent"] or 0)
            else:
                gross = line["quantity"] * line["unit_price"]
                discount_percent = (line["discount"] / gross * 100) if gross else 0
            self._insert_row((
                line["item_code"], line["item_name"] or "", line["quantity"],
                line["uom"] or "", line["unit_price"], discount_percent,
                line["tax"], line["line_total"],
            ), discount_percent=discount_percent)
        self.recalculate()
        posted = document["status"] == "posted"
        self.status_badge.configure(
            text=str(document["status"]).upper(),
            fg_color="#059669" if posted else "#f59e0b",
        )
        self._lock_form(document["status"] != "draft")
        if document["status"] != "draft":
            Toast(
                self.app,
                f"Dokumen berstatus {document['status']} dan tidak dapat diubah",
                "info", 3500,
            )

    def delete_document(self):
        if self.document_id is None:
            Toast(self.app, "Cari atau simpan draft terlebih dahulu", "info")
            return
        if self._status != "draft":
            Toast(self.app, "Hanya dokumen draft yang bisa dihapus", "error")
            return
        if not messagebox.askyesno(
            "Hapus Draft", "Hapus draft dokumen ini?", parent=self
        ):
            return
        try:
            self.database.cancel_document(self.document_id)
        except ValueError as error:
            self.show_inline_error(error)
            return
        self.new_document()
        Toast(self.app, "Draft berhasil dihapus")

    def new_document(self):
        self.clear_inline_error()
        self.document_id = None
        self._status = "draft"
        today_str = datetime.date.today().strftime("%d-%m-%Y")

        try:
            new_number = self.database.next_document_number(self.document_type)
        except Exception:
            new_number = ""

        for label, entry in self.header_entries.items():
            entry.delete(0, "end")
            if label == "Date":
                entry.insert(0, today_str)
            elif "Number" in label and new_number:
                entry.insert(0, new_number)

        self.tax_rate_entry.delete(0, "end")
        self.tax_rate_entry.insert(0, "0")
        self._selected_tax_code = ""
        self.tax_code_menu.set("Custom")

        for widget in (self.in_code, self.in_qty, self.in_price, self.in_disc):
            widget.delete(0, "end")

        self._clear_rows()
        self._lock_form(False)
        self.status_badge.configure(text="DRAFT", fg_color="#f59e0b")
        self.recalculate()


class PaymentForm(BaseForm):
    """Form penerimaan/pembayaran yang memposting jurnal dan alokasi piutang/utang."""

    def __init__(self, master, title, payment_type, partner_label="Partner"):
        super().__init__(master, title, 760, 560)
        self.payment_type = payment_type
        self.partner_label = partner_label
        self.inputs = {}

        card = ctk.CTkFrame(
            self.content, fg_color=CARD_BG, corner_radius=12,
            border_width=1, border_color=CARD_BORDER,
        )
        card.pack(fill="both", expand=True, padx=10, pady=10)
        form = ctk.CTkFrame(card, fg_color="transparent")
        form.pack(anchor="nw", padx=28, pady=24)

        fields = [
            ("document_number", "Document Number", ""),
            ("document_date", "Date (DD-MM-YYYY)", datetime.date.today().strftime("%d-%m-%Y")),
            ("partner_code", partner_label + " Code", ""),
        ]
        _date_fields = {"document_date"}

        if payment_type in {"Sales Receipt", "Purchase Payment"}:
            fields.append(("invoice_number", "Invoice Number", ""))
        fields.extend([
            ("cash_account", "Cash / Bank Account Code", "1000"),
            ("amount", "Amount", ""),
        ])
        if payment_type in {"Cash & Bank Payment", "Cash & Bank Deposit"}:
            offset_default = "4000" if payment_type == "Cash & Bank Deposit" else "5000"
            fields.append(("offset_account", "Offset Account Code", offset_default))
        fields.append(("description", "Description / Reference", ""))

        if payment_type in {"Sales Receipt", "Purchase Payment"}:
            required_keys = {"document_date", "partner_code", "amount", "invoice_number"}
        else:
            required_keys = {"document_date", "amount"}

        for row, (key, label, default) in enumerate(fields):
            display_label = f"{label} *:" if key in required_keys else f"{label}:"
            ctk.CTkLabel(form, text=display_label, width=200, anchor="w").grid(
                row=row, column=0, sticky="w", pady=7
            )
            if key in _date_fields:
                entry = DateEntry(form, width=350)
            else:
                entry = ctk.CTkEntry(form, width=350)
            entry.grid(row=row, column=1, sticky="w", pady=7)
            if default:
                entry.insert(0, default)
            self.inputs[key] = entry

        ctk.CTkLabel(
            card,
            text="Transaksi disimpan langsung sebagai posted dan tidak dapat dihapus.",
            text_color=TEXT_MUTED,
        ).pack(anchor="w", padx=28, pady=(0, 10))
        self.save_button = ctk.CTkButton(
            card, text="Simpan & Posting", width=170, height=34, corner_radius=8,
            fg_color="#059669", command=self.save_payment,
        )
        self.save_button.pack(anchor="w", padx=28, pady=(0, 22))

        self.toolbar_buttons["💾 Save"].configure(command=self.save_payment)
        self.toolbar_buttons["➕ New"].configure(command=self.clear_form)

    def save_payment(self):
        values = {key: entry.get().strip() for key, entry in self.inputs.items()}

        # Validasi field wajib sebelum memanggil validate_payment/DB. Sebelumnya
        # hanya partner_code & amount yang divalidasi (lewat validate_payment),
        # sehingga Date / Invoice Number / akun bisa kosong dan baru gagal
        # (atau tersimpan tidak lengkap) di DB.
        missing = []
        if not values.get("document_date"):
            missing.append("Date")
        if not values.get("cash_account"):
            missing.append("Cash / Bank Account Code")
        if self.payment_type in {"Sales Receipt", "Purchase Payment"}:
            if not values.get("invoice_number"):
                missing.append("Invoice Number")
            # FIX: partner_code ditandai wajib di UI untuk Sales Receipt /
            # Purchase Payment, tetapi sebelumnya tidak dicek di sini.
            if not values.get("partner_code"):
                missing.append(f"{self.partner_label} Code")
        if self.payment_type in {"Cash & Bank Payment", "Cash & Bank Deposit"}:
            if not values.get("offset_account"):
                missing.append("Offset Account Code")
        if missing:
            self.show_inline_error(
                "Field wajib belum diisi: " + ", ".join(missing)
            )
            return

        try:
            normalized = validate_payment(
                payment_type=self.payment_type,
                partner_code=values["partner_code"],
                amount=values["amount"],
            )
        except ValueError as error:
            self.show_inline_error(error)
            return

        amount = float(normalized["amount"])

        self.save_button.configure(state="disabled")
        self.toolbar_buttons["💾 Save"].configure(state="disabled")
        try:
            number = values["document_number"] or self.database.next_document_number(
                self.payment_type
            )
            if self.payment_type in {"Sales Receipt", "Purchase Payment"}:
                self.database.record_payment(
                    self.payment_type, number, values["document_date"],
                    values["partner_code"], amount,
                    values["invoice_number"], values["cash_account"] or "1000",
                )
            else:
                self.database.record_cash_entry(
                    self.payment_type, number, values["document_date"],
                    amount, values["cash_account"] or "1000",
                    values["offset_account"], values["partner_code"],
                    values["description"],
                )
        except (ValueError, IntegrityError, DatabaseError) as error:
            self.show_inline_error(error)
            return
        finally:
            self.save_button.configure(state="normal")
            self.toolbar_buttons["💾 Save"].configure(state="normal")
        invalidate_report_cache(self.database)
        self.clear_inline_error()
        Toast(self.app, f"{self.payment_type} {number} telah diposting")
        self.clear_form()

    def clear_form(self):
        defaults = {
            "document_date": datetime.date.today().strftime("%d-%m-%Y"),
            "cash_account": "1000",
            "offset_account": (
                "4000" if self.payment_type == "Cash & Bank Deposit" else "5000"
            ),
        }
        for key, entry in self.inputs.items():
            entry.delete(0, "end")
            if key in defaults:
                entry.insert(0, defaults[key])


class ReportForm(BaseForm):
    """Kerangka laporan dengan filter, grid hasil, dan ringkasan."""

    def __init__(self, master, title, columns=None, width=1100, height=650):
        super().__init__(master, title, width, height)
        self.report_type = (
            "purchase" if "purchase" in title.lower()
            else "sales" if "sales" in title.lower()
            else "production" if "production" in title.lower()
            else "ledger" if "ledger" in title.lower()
            else "invoice"
        )
        self.report_mode = "Detail"

        # Filter dalam card agar terpisah dari tree.
        filters_card = ctk.CTkFrame(
            self.content, fg_color=CARD_BG, corner_radius=12,
            border_width=1, border_color=CARD_BORDER,
        )
        filters_card.pack(fill="x", pady=(0, 12))
        filters = ctk.CTkFrame(filters_card, fg_color="transparent")
        filters.pack(fill="x", padx=12, pady=12)

        today = datetime.date.today()
        filter_fields = (
            ("Period From", today.replace(day=1).strftime("%d-%m-%Y"), 0, 0),
            ("Period To", today.strftime("%d-%m-%Y"), 0, 2),
            ("Partner", "", 0, 4),
            ("Document Number", "", 0, 6),
            ("Item", "", 1, 0),
            ("Warehouse", "", 1, 2),
        )
        self.filter_entries = {}

        _date_filter_labels = {"Period From", "Period To"}
        for label, value, row, column in filter_fields:
            ctk.CTkLabel(filters, text=f"{label}:").grid(
                row=row, column=column, sticky="w", padx=(0, 5),
                pady=(0, 8) if row == 0 else (0, 0),
            )
            if label in _date_filter_labels:
                entry = DateEntry(filters, width=145)
            else:
                entry = ctk.CTkEntry(filters, width=145)
            entry.grid(
                row=row, column=column + 1, sticky="w", padx=(0, 10),
                pady=(0, 8) if row == 0 else (0, 0),
            )
            if value:
                entry.insert(0, value)
            self.filter_entries[label] = entry

        ctk.CTkLabel(filters, text="Report:").grid(
            row=2, column=0, sticky="w", padx=(0, 5), pady=(8, 0)
        )
        modes = ["Detail"] if self.report_type == "ledger" else (
            ["Summary", "Detail", "Outstanding", "Aging", "Payment", "Mutation"]
            if self.report_type in {"purchase", "sales"}
            else ["Summary", "Detail", "Mutation"]
        )
        self.mode_filter = ctk.CTkOptionMenu(
            filters, values=modes, width=145, command=self.set_report_mode
        )
        self.mode_filter.set(self.report_mode)
        self.mode_filter.grid(row=2, column=1, sticky="w", pady=(8, 0))
        ctk.CTkLabel(filters, text="Status:").grid(
            row=2, column=2, sticky="w", padx=(8, 5), pady=(8, 0)
        )
        self.status_filter = ctk.CTkOptionMenu(
            filters, values=["All", "draft", "posted", "closed"], width=120
        )
        self.status_filter.grid(row=2, column=3, sticky="w", pady=(8, 0))
        ctk.CTkButton(
            filters, text="Clear", width=70, height=32, corner_radius=8,
            command=self.clear_filters,
        ).grid(row=2, column=4, pady=(8, 0), padx=(8, 0))
        self.process_button = ctk.CTkButton(
            filters, text="Process", width=90, height=32, corner_radius=8,
            command=self.process_report,
        )
        self.process_button.grid(row=2, column=5, pady=(8, 0), padx=(8, 0))
        self.refresh_button = ctk.CTkButton(
            filters, text="Refresh", width=90, height=32, corner_radius=8,
            command=lambda: self.process_report(bypass_cache=True),
        )
        self.refresh_button.grid(row=2, column=6, pady=(8, 0), padx=(8, 0))

        columns = columns or ("Document", "Date", "Partner", "Status", "Amount")
        style_tree()
        _apply_compact_tree_style()
        tree_wrap = ctk.CTkFrame(self.content, fg_color="transparent")
        tree_wrap.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(
            tree_wrap, columns=columns, show="headings",
            style="Modern.Treeview", height=18,
        )
        scrollbar = ctk.CTkScrollbar(tree_wrap, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        for column in columns:
            self.tree.heading(column, text=column, anchor="w")
            self.tree.column(column, width=max(110, 800 // len(columns)), anchor="w")
        self.tree.tag_configure("odd", background=zebra_color())
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        footer = ctk.CTkFrame(self.content, fg_color="transparent")
        footer.pack(fill="x", pady=(8, 0))
        self.summary_label = ctk.CTkLabel(footer, text="Belum ada data")
        self.summary_label.pack(side="left")
        ctk.CTkButton(
            footer, text="Print", width=80, height=32, corner_radius=8,
            command=lambda: Toast(self.app, "Cetak laporan belum dikonfigurasi", "info"),
        ).pack(side="right", padx=5)
        ctk.CTkButton(
            footer, text="Export CSV", width=110, height=32, corner_radius=8,
            command=self.export_csv,
        ).pack(side="right")
        ctk.CTkButton(
            footer, text="Export Excel", width=120, height=32, corner_radius=8,
            command=self.export_xlsx,
        ).pack(side="right", padx=5)

    def clear_filters(self):
        today = datetime.date.today()
        defaults = {
            "Period From": today.replace(day=1).strftime("%d-%m-%Y"),
            "Period To": today.strftime("%d-%m-%Y"),
            "Partner": "",
            "Document Number": "",
            "Item": "",
            "Warehouse": "",
        }
        for label, entry in self.filter_entries.items():
            entry.delete(0, "end")
            if defaults[label]:
                entry.insert(0, defaults[label])
        self.mode_filter.set("Detail")
        self.report_mode = "Detail"
        self.status_filter.set("All")
        for row_id in self.tree.get_children():
            self.tree.delete(row_id)
        self.summary_label.configure(text="Belum ada data")

    def set_report_mode(self, mode):
        self.report_mode = mode

    def _report_cache_key(self):
        return (
            id(self.database), report_cache_version(self.database),
            self.report_type, self.report_mode,
            self.filter_entries["Period From"].get(),
            self.filter_entries["Period To"].get(),
            self.filter_entries["Partner"].get().strip(),
            self.filter_entries["Document Number"].get().strip(),
            self.filter_entries["Item"].get().strip(),
            self.filter_entries["Warehouse"].get().strip(),
            self.status_filter.get(),
            getattr(self, "_document_type", "All"),
        )

    @staticmethod
    def _query_report_rows(database, query):
        (
            report_type, report_mode, date_from, date_to, partner,
            document_number, item_filter, warehouse, status,
        ) = query
        if report_type == "ledger":
            return database.get_subsidiary_ledger(
                date_from, date_to, partner,
                warehouse_code=warehouse, document_number=document_number,
            )
        if report_mode in {"Summary", "Detail"}:
            return database.get_report_rows(
                report_type, date_from, date_to,
                partner_code=partner, status=status,
                item_filter=item_filter, warehouse_code=warehouse,
                document_number=document_number,
            )
        return database.get_operational_report_rows(
            report_type, report_mode, date_from, date_to,
            partner_code=partner, item_filter=item_filter,
            warehouse_code=warehouse, document_number=document_number,
        )

    def _start_report_fetch(self, cache_key):
        if getattr(self, "_report_loading", False):
            return
        self._report_loading = True
        self.process_button.configure(state="disabled")
        self.refresh_button.configure(state="disabled")
        self.show_progress()
        root = self.winfo_toplevel()
        database_path = self.database.path
        query = (
            self.report_type, self.report_mode,
            self.filter_entries["Period From"].get(),
            self.filter_entries["Period To"].get(),
            self.filter_entries["Partner"].get().strip(),
            self.filter_entries["Document Number"].get().strip(),
            self.filter_entries["Item"].get().strip(),
            self.filter_entries["Warehouse"].get().strip(),
            self.status_filter.get(),
        )

        def fetch():
            rows = None
            error = None
            database = None
            try:
                database = Database(path=database_path)
                rows = [
                    dict(row) for row in self._query_report_rows(database, query)
                ]
            # FIX: tangkap Exception agar UI selalu pulih.
            except Exception as exc:
                error = exc
            finally:
                if database is not None:
                    database.close()
            try:
                root.after(
                    0, lambda: self._finish_report_fetch(cache_key, rows, error)
                )
            except tk.TclError:
                pass

        threading.Thread(target=fetch, daemon=True).start()

    def _finish_report_fetch(self, cache_key, rows, error):
        self._report_loading = False
        if self._destroyed or not self.winfo_exists():
            return
        self.hide_progress()
        self.process_button.configure(state="normal")
        self.refresh_button.configure(state="normal")
        if error is not None:
            Toast(self.app, str(error), "error", 4000)
            return
        if cache_key != self._report_cache_key():
            self.process_report()
            return
        set_report_cache(cache_key, rows)
        self.process_report()

    def process_report(self, bypass_cache=False):
        if getattr(self, "_report_loading", False):
            return
        cache_key = self._report_cache_key()
        rows = None if bypass_cache else get_report_cache(cache_key)
        if rows is None:
            self._start_report_fetch(cache_key)
            return

        self.process_button.configure(state="disabled")
        try:
            if self.report_type in {"purchase", "sales"} and self.report_mode in {
                "Summary", "Detail", "Outstanding", "Aging", "Payment"
            }:
                headings = {
                    "Summary": ("Document", "Date", "Partner", "Status", "Amount"),
                    "Detail": ("Document", "Date", "Partner", "Item", "Qty", "Amount", "Status"),
                    "Outstanding": (
                        "Document", "Date", "Partner", "Item", "Qty", "Due Date", "Status", "Amount"
                    ),
                    "Aging": (
                        "Document", "Date", "Due Date", "Partner", "Age Bucket", "Status", "Amount"
                    ),
                    "Payment": ("Document", "Date", "Partner", "Reference", "Amount", "Status"),
                }
                self._set_tree_columns(headings[self.report_mode])
            elif self.report_mode == "Mutation":
                self._set_tree_columns((
                    "Date", "Document", "Item", "Warehouse",
                    "Qty In", "Qty Out", "Qty", "Unit Cost", "Amount",
                ))

            if self.report_mode == "Summary":
                aggregated = {}
                for row in rows:
                    number = row["document_number"]
                    if number not in aggregated:
                        aggregated[number] = dict(row)
                rows = list(aggregated.values())
            if self.report_mode == "Aging":
                buckets = self.app.settings.get(
                    "aging_buckets", AGING_BUCKETS_DEFAULT,
                )
                if (
                    not isinstance(buckets, (list, tuple))
                    or len(buckets) != 3
                    or any(not isinstance(value, int) or value < 0 for value in buckets)
                    or tuple(sorted(set(buckets))) != tuple(buckets)
                ):
                    Toast(
                        self.app,
                        "aging_buckets harus berisi tiga batas integer menaik.",
                        "error", 4000,
                    )
                    return
                labels = (
                    f"0-{buckets[0]}",
                    f"{buckets[0] + 1}-{buckets[1]}",
                    f"{buckets[1] + 1}-{buckets[2]}",
                    f">{buckets[2]}",
                )
                rows = [
                    {
                        **dict(row),
                        "age_bucket": labels[
                            0 if int(row["days_overdue"] or 0) <= buckets[0]
                            else 1 if int(row["days_overdue"] or 0) <= buckets[1]
                            else 2 if int(row["days_overdue"] or 0) <= buckets[2]
                            else 3
                        ],
                    }
                    for row in rows
                ]

            for row_id in self.tree.get_children():
                self.tree.delete(row_id)

            document_totals = {}
            sum_amount = 0.0
            if self.report_type == "ledger":
                sum_amount = sum(float(row["debit"] or 0) for row in rows)
            elif self.report_mode == "Mutation":
                for row in rows:
                    row_keys = row.keys()
                    qty_in = float(row["quantity_in"] or 0) if "quantity_in" in row_keys else 0.0
                    qty_out = float(row["quantity_out"] or 0) if "quantity_out" in row_keys else 0.0
                    unit_cost = float(row["unit_cost"] or 0) if "unit_cost" in row_keys else 0.0
                    sum_amount += (qty_in + qty_out) * unit_cost
            else:
                for row in rows:
                    document_totals[row["document_number"]] = float(row["net_total"] or 0)
                sum_amount = sum(document_totals.values())

            aliases = {
                "document": "document_number", "date": "document_date",
                "supplier": "partner_name", "customer": "partner_name",
                "partner": "partner_name", "item": "item_name",
                "qty": "quantity", "amount": "net_total",
                "work_order": "document_number", "target": "due_date",
                "machine": "warehouse_code",
                "account": "account_code", "balance": "balance",
                "due_date": "due_date", "days_overdue": "days_overdue",
                "age_bucket": "age_bucket",
                "reference": "reference_number", "qty_in": "quantity_in",
                "qty_out": "quantity_out", "unit_cost": "unit_cost",
                "warehouse": "warehouse_code",
            }
            for index, row in enumerate(rows):
                values = []
                row_keys = row.keys()
                for column in self.tree["columns"]:
                    key = column.lower().replace(" ", "_")
                    source_key = aliases.get(key, key)
                    value = row[source_key] if source_key in row_keys else ""
                    if key == "status":
                        value = str(value).title()
                    if key in {"amount", "debit", "credit", "balance"} and value != "":
                        value = f"{float(value):,.2f}"
                    values.append(value if value is not None else "")
                self.tree.insert(
                    "", "end", values=values, tags=("odd",) if index % 2 else ()
                )
            self.summary_label.configure(
                text=f"{len(rows)} baris | Total dokumen: {sum_amount:,.2f}"
            )
        finally:
            self.process_button.configure(state="normal")
            self.refresh_button.configure(state="normal")

    def _set_tree_columns(self, headings):
        self.tree.configure(columns=headings)
        for heading in headings:
            self.tree.heading(heading, text=heading, anchor="w")
            self.tree.column(
                heading, width=max(100, 900 // len(headings)), anchor="w"
            )

    def export_csv(self):
        rows = [self.tree.item(row_id, "values") for row_id in self.tree.get_children()]
        if not rows:
            Toast(self.app, "Tidak ada data untuk diekspor", "info")
            return
        path = filedialog.asksaveasfilename(
            parent=self,
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
            title="Simpan laporan",
        )
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file)
            writer.writerow(self.tree["columns"])
            writer.writerows(rows)
        Toast(self.app, "Laporan berhasil diekspor ke CSV")

    def export_xlsx(self):
        rows = [self.tree.item(row_id, "values") for row_id in self.tree.get_children()]
        if not rows:
            Toast(self.app, "Tidak ada data untuk diekspor", "info")
            return
        path = filedialog.asksaveasfilename(
            parent=self,
            defaultextension=".xlsx",
            filetypes=[("Excel Workbook", "*.xlsx")],
            title="Simpan laporan",
        )
        if not path:
            return
        try:
            export_to_xlsx(self.tree["columns"], rows, path)
        except (OSError, ImportError) as error:
            Toast(self.app, f"Gagal mengekspor Excel: {error}", "error", 4000)
            return
        Toast(self.app, "Laporan berhasil diekspor ke Excel")


class _PartnerField(ctk.CTkFrame):

    def __init__(
        self, master, values_provider, cache_key,
        picker_kind: str, database, width: int = 220, **kwargs,
    ):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.combo = AutocompleteCombo(
            self, values_provider=values_provider,
            cache_key=cache_key, width=max(80, width - 36),
        )
        self.combo.pack(side="left")
        self._picker_kind = picker_kind
        self._database = database
        ctk.CTkButton(
            self, text="⋯", width=32, height=28, corner_radius=6,
            fg_color="transparent",
            text_color=("#64748b", "#94a3b8"),
            hover_color=("#f1f5f9", "#334155"),
            border_width=1, border_color=CARD_BORDER,
            command=self._open_picker,
        ).pack(side="left", padx=(4, 0))

    # -------------------------------------------- CTkEntry-compatible API
    def get(self) -> str:
        return self.combo.get()

    def insert(self, _index, value) -> None:
        self.combo.set(str(value) if value is not None else "")

    def delete(self, _first, _last=None) -> None:
        self.combo.set("")

    def configure(self, **kwargs):
        if "state" in kwargs:
            self.combo.configure(state=kwargs.pop("state"))
        if kwargs:
            super().configure(**kwargs)

    def cget(self, key: str):
        if key == "state":
            return self.combo.cget("state")
        return super().cget(key)

    # -------------------------------------------------------------- Picker
    def _open_picker(self) -> None:
        picker = PartnerPicker(
            self.winfo_toplevel(), self._database, kind=self._picker_kind,
        )
        self.wait_window(picker)
        if picker.result:
            self.combo.set(picker.result["partner_code"])