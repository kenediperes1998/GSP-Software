from __future__ import annotations

import ctypes
import datetime
import hashlib
import json
import sqlite3
import sys as _sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk

if _sys.platform == "win32" and hasattr(ctypes, "windll"):
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass

import customtkinter as ctk

from config import (
    ACCENT,
    APP_GEOMETRY,
    APP_ICON_PATH,
    APP_MIN_HEIGHT,
    APP_MIN_WIDTH,
    APP_TITLE,
    APP_VERSION,
    APPEARANCE_MODE,
    CARD_BG,
    CARD_BORDER,
    COLOR_THEME,
    DANGER,
    DB_BACKEND,
    DB_SERVER_HOST,
    FONT_SCALE_DEFAULT,
    LANGUAGE,
    MAIN_BG,
    MYSQL_CONFIG,
    POSTGRES_CONFIG,
    SIDEBAR_ACTIVE_BG,
    SIDEBAR_ACTIVE_TEXT,
    SIDEBAR_BG,
    SIDEBAR_LOGO_COLOR,
    SIDEBAR_MENU_HOVER,
    SIDEBAR_MENU_TEXT,
    SIDEBAR_SUBMENU_HOVER,
    SIDEBAR_SUBMENU_TEXT,
    SQL_SERVER,
    SQL_SERVER_DRIVER_OPTIONS,
    SQLITE_PATH,
    STATUS_BG,
    STATUS_CLOCK_TEXT,
    STATUS_INFO,
    STATUS_TEXT,
    SUPPORTED_BACKENDS,
    SUCCESS,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TOPNAV_BG,
    TOPNAV_HEIGHT,
    get_backend_config,
)

from features.base_form import PlaceholderForm
from features.general_ledger.account_form import AccountForm
from features.general_ledger.cash_bank_deposit import CashBankDepositForm
from features.general_ledger.cash_bank_payment import CashBankPaymentForm
from features.general_ledger.subsidiary_ledger import SubsidiaryLedgerForm
from features.master.bom_form import BillOfMaterialsForm
from features.master.customer_form import CustomerForm
from features.master.items_form import ItemForm
from features.master.supplier_form import SupplierForm
from features.master.tax_form import TaxForm
from features.master.warehouse_form import WarehouseForm
from features.report.report_production import ProductionReportForm
from features.report.report_purchase import PurchaseReportForm
from features.report.report_sales import SalesReportForm
from features.transaction.delivery_order_form import DeliveryOrderForm
from features.transaction.direct_purchase_form import DirectPurchaseForm
from features.transaction.direct_sales_form import DirectSalesForm
from features.transaction.goods_received_form import GoodsReceivedForm
from features.transaction.pre_so_detail_form import PreSODetailForm
from features.transaction.pre_so_header_form import PreSOHeaderForm
from features.transaction.production_form import ProductionForm
from features.transaction.purchase_invoice_form import PurchaseInvoiceForm
from features.transaction.purchase_order_form import PurchaseOrderForm
from features.transaction.purchase_payment_form import PurchasePaymentForm
from features.transaction.purchase_return_form import PurchaseReturnForm
from features.transaction.sales_invoice_form import SalesInvoiceForm
from features.transaction.sales_order_form import SalesOrderForm
from features.transaction.sales_receipt_form import SalesReceiptForm
from features.transaction.sales_return_form import SalesReturnForm
from models.backend_factory import is_backend_available 
from models.database import Database
from security.password import hash_password
import sql_server_discovery
from ui.components import (
    ICON,
    ModernTable,
    NavButton,
    StatCard,
    Toast,
    set_font_scale,
    style_tree,
    ui_font,
    zebra_color,
)

if getattr(_sys, "frozen", False):
    SETTINGS_FILE = Path(_sys.executable).resolve().parent / "settings.json"
else:
    SETTINGS_FILE = Path(__file__).resolve().parent / "settings.json"
READONLY_BG = ("#f1f5f9", "#334155")

GLYPH_SUN = "\u2600\uFE0E"
GLYPH_MOON = "\u263E"

FORM_MODULE = {
    "Items": "Master", "Supplier": "Master", "Customer": "Master",
    "Tax": "Master",
    "Warehouses": "Master", "Bill of Materials": "Master",
    "PO Management": "Transaction",
    "Purchase Order": "Transaction", "Goods Received Note": "Transaction",
    "Purchase Invoice": "Transaction", "Direct Purchase": "Transaction",
    "Purchase Return": "Transaction", "Purchase Payment": "Transaction",
    "Pre-SO Header": "Transaction", "Pre-SO Detail": "Transaction",
    "Sales Order": "Transaction", "Delivery Order": "Transaction",
    "Sales Invoice": "Transaction", "Direct Sales": "Transaction",
    "Sales Return": "Transaction", "Sales Receipt": "Transaction",
    "Production": "Transaction",
    "Purchase Report": "Report", "Sales Report": "Report",
    "Production Report": "Report",
    "Account": "General Ledger", "Cash & Bank Payment": "General Ledger",
    "Cash & Bank Deposit": "General Ledger",
    "Subsidiary Ledger": "General Ledger",
}

ALL_MENU_LABELS = [
    "Overview", "Profile", "Pengaturan", "Settings", "Help",
    "Items", "Supplier", "Customer", "Warehouses", "Tax", "Bill of Materials",
    "PO Management", "Purchase Order", "Goods Received Note",
    "Purchase Invoice", "Direct Purchase", "Purchase Return",
    "Purchase Payment", "Pre-SO Header", "Pre-SO Detail",
    "Sales Order", "Delivery Order", "Sales Invoice",
    "Direct Sales", "Sales Return", "Sales Receipt", "Production",
    "Purchase Report", "Sales Report", "Production Report",
    "Account", "Cash & Bank Payment", "Cash & Bank Deposit",
    "Subsidiary Ledger",
]

_HARI_ID = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
_BULAN_ID = ["Januari", "Februari", "Maret", "April", "Mei", "Juni",
             "Juli", "Agustus", "September", "Oktober", "November", "Desember"]

def _format_date_locale(dt, language):
    if language == "Indonesia":
        return f"{_HARI_ID[dt.weekday()]}, {dt.day} {_BULAN_ID[dt.month - 1]} {dt.year}"
    return dt.strftime("%A, %d %B %Y")

def load_app_settings():
    if not SETTINGS_FILE.exists():
        return {}
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}

def save_app_settings(s):
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(s, f, indent=2, ensure_ascii=False)
    except OSError:
        pass

def _resolve_db_backend():
    s = load_app_settings()
    b = s.get("db_backend", DB_BACKEND)
    return b if b in SUPPORTED_BACKENDS else DB_BACKEND

def _resolve_sqlite_path():
    s = load_app_settings()
    p = s.get("db_sqlite_path") or SQLITE_PATH
    host = s.get("db_server_host") or DB_SERVER_HOST or ""
    if not host:
        return p
    if p.startswith("\\\\"):
        parts = p.lstrip("\\").split("\\", 1)
        if len(parts) == 2:
            return f"\\\\{host}\\{parts[1]}"
    return p

class DatabaseConfigurationError(RuntimeError):
    pass

def _validate_database_configuration():
    backend = _resolve_db_backend()
    if backend not in SUPPORTED_BACKENDS:
        raise DatabaseConfigurationError(
            f"DB_BACKEND='{backend}' tidak dikenal. "
            f"Pilihan: {', '.join(SUPPORTED_BACKENDS)}."
        )
    if backend == "sqlite":
        sqlite_path = _resolve_sqlite_path()
        if not sqlite_path:
            raise DatabaseConfigurationError("Path SQLite kosong.")
        if sqlite_path.startswith("\\\\"):
            raise DatabaseConfigurationError(
                "DB_BACKEND='sqlite' menolak path UNC; gunakan path lokal."
            )
        return
    settings = load_app_settings()
    config = get_backend_config(backend, settings)
    if backend == "sqlserver":
        for k in ("driver", "server", "database"):
            if not str(config.get(k, "")).strip():
                raise DatabaseConfigurationError(
                    f"SQL Server {k} wajib diisi (input oleh user)."
                )
        if str(config.get("authentication", "sql")).lower() != "windows":
            if not str(config.get("username", "")).strip():
                raise DatabaseConfigurationError(
                    "Username SQL Server wajib diisi untuk SQL Server Authentication."
                )
    elif backend in ("mysql", "postgres"):
        if (not str(config.get("host", "")).strip()
                or not str(config.get("database", "")).strip()):
            raise DatabaseConfigurationError(
                f"Host & database {backend} wajib diisi."
            )

def _build_database():
    _validate_database_configuration()
    backend = _resolve_db_backend()
    settings = load_app_settings()
    config = get_backend_config(backend, settings)
    return Database(backend=backend, config=config)

_ICON_CANDIDATES_ICO = ("icon.ico", "app.ico", "gsp.ico", "logo.ico")
_ICON_CANDIDATES_PNG = ("icon.png", "app.png", "gsp.png", "logo.png")


def _asset_path(filename: str):
    """Cari assets/<filename> di dev source & PyInstaller bundle."""
    candidates = []
    meipass = getattr(_sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "assets" / filename)
        candidates.append(Path(meipass) / filename)
    candidates.append(Path(__file__).resolve().parent / "assets" / filename)
    if getattr(_sys, "frozen", False):
        exe_dir = Path(_sys.executable).resolve().parent
        candidates.append(exe_dir / "assets" / filename)
        candidates.append(exe_dir / "_internal" / "assets" / filename)
    for p in candidates:
        if p.exists():
            return p
    return None


def _find_icon_ico():
    for name in _ICON_CANDIDATES_ICO:
        p = _asset_path(name)
        if p:
            return p
    return None


def _find_icon_png():
    for name in _ICON_CANDIDATES_PNG:
        p = _asset_path(name)
        if p:
            return p
    return None


def _apply_window_icon(window) -> None:
    ico = _find_icon_ico()
    if ico:
        try:
            window.iconbitmap(str(ico))
            return
        except Exception:
            pass
    png = _find_icon_png()
    if png:
        try:
            from PIL import Image, ImageTk
            img = Image.open(png)
            photo = ImageTk.PhotoImage(img)
            window.iconphoto(True, photo)
            window._icon_photo = photo
            return
        except Exception:
            pass

class LoginWindow(ctk.CTk):
    def __init__(self):
        super().__init__()
        s = load_app_settings()
        ctk.set_appearance_mode(s.get("appearance", APPEARANCE_MODE))
        ctk.set_default_color_theme(s.get("theme", COLOR_THEME))
        set_font_scale(s.get("font_scale", FONT_SCALE_DEFAULT))

        self.authenticated = False
        self.current_user = None
        self.database = _build_database()
        self.database.initialize()
        self.title("Login - GSP ERP")
        self.geometry("850x500")
        self.minsize(850, 500)
        self.resizable(False, False)
        self.configure(fg_color=("#e9eef5", "#0f172a"))
        self.grid_columnconfigure((0, 1), weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        brand = ctk.CTkFrame(self, fg_color="#1e293b", corner_radius=0)
        brand.grid(row=0, column=0, sticky="nsew")
        ctk.CTkLabel(brand, text="GSP", font=ui_font(44, "bold"),
                     text_color="#38bdf8").pack(pady=(72, 8))
        ctk.CTkLabel(brand, text="PT. GLOBAL SEJAHTERA\nPOLYMER",
                     font=ui_font(20, "bold"), text_color="#ffffff",
                     justify="center").pack()
        ctk.CTkLabel(brand, text="Enterprise Resource Planning",
                     font=ui_font(12), text_color="#94a3b8").pack(pady=(18, 0))
        login_logo = self._make_login_logo(brand)
        if login_logo is not None:
            login_logo.pack(pady=(24, 0))

        panel = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=0)
        panel.grid(row=0, column=1, sticky="nsew")
        form = ctk.CTkFrame(panel, fg_color="transparent")
        form.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(form, text="Selamat Datang",
                     font=ui_font(26, "bold"),
                     text_color=TEXT_PRIMARY).grid(row=0, column=0, columnspan=2,
                                                   sticky="w", pady=(0, 6))
        ctk.CTkLabel(form, text="Masuk ke sistem GSP ERP",
                     text_color=TEXT_MUTED).grid(row=1, column=0, columnspan=2,
                                                 sticky="w", pady=(0, 22))
        ctk.CTkLabel(form, text="Username", text_color=TEXT_MUTED,
                     anchor="w").grid(row=2, column=0, columnspan=2, sticky="w",
                                      pady=(0, 5))
        self.username_entry = ctk.CTkEntry(form, width=320, height=42,
                                           placeholder_text="Masukkan username")
        self.username_entry.grid(row=3, column=0, columnspan=2, pady=(0, 12))
        ctk.CTkLabel(form, text="Password", text_color=TEXT_MUTED,
                     anchor="w").grid(row=4, column=0, columnspan=2, sticky="w",
                                      pady=(0, 5))
        self.password_entry = ctk.CTkEntry(form, width=320, height=42,
                                           placeholder_text="Masukkan password",
                                           show="•")
        self.password_entry.grid(row=5, column=0, columnspan=2, pady=(0, 8))
        self.remember_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(form, text="Ingat saya", variable=self.remember_var,
                        text_color=TEXT_MUTED).grid(row=6, column=0, sticky="w",
                                                    pady=(4, 14))
        ctk.CTkButton(form, text="Masuk", width=320, height=44,
                      fg_color="#2563eb", hover_color="#1d4ed8",
                      font=ui_font(14, "bold"),
                      command=self.authenticate).grid(row=7, column=0, columnspan=2,
                                                      pady=(0, 10))
        self.error_label = ctk.CTkLabel(form, text="", text_color="#dc2626",
                                        height=20)
        self.error_label.grid(row=8, column=0, columnspan=2)

        self.username_entry.insert(0, "admin")
        self.username_entry.bind("<Return>", lambda e: self.password_entry.focus())
        self.password_entry.bind("<Return>", lambda e: self.authenticate())
        self.password_entry.focus()
        _apply_window_icon(self)
    
    def _make_login_logo(self, parent):
        if not APP_ICON_PATH:
            return None
        try:
            from PIL import Image
            im = Image.open(APP_ICON_PATH)
            ico = getattr(im, "ico", None)
            if ico is not None and hasattr(ico, "getimage"):
                try:
                    sizes = list(ico.sizes())
                    if sizes:
                        best = max(sizes, key=lambda wh: wh[0] * wh[1])
                        im = ico.getimage(best)
                except Exception:
                    pass
            pil_img = im.convert("RGBA")
            self._login_logo_img = ctk.CTkImage(
                light_image=pil_img, dark_image=pil_img, size=(140, 140),
            )
            return ctk.CTkLabel(
                parent, image=self._login_logo_img, text="",
                fg_color="transparent",
            )
        except Exception:
            return None

    def authenticate(self):
        u = self.username_entry.get().strip()
        p = self.password_entry.get()
        if not u or not p:
            self.error_label.configure(text="Username dan password wajib diisi.")
            return
        user = self.database.authenticate_user(u, p)
        if not user:
            self.error_label.configure(text="Username atau password salah.")
            self.password_entry.delete(0, "end")
            return
        self.authenticated = True
        self.current_user = dict(user)
        self.destroy()


class ModernERPApp(ctk.CTk):        
    def __init__(self, current_user=None):
        super().__init__()
        self.settings = load_app_settings()
        self.language = self.settings.get("language", LANGUAGE)
        self.current_user = dict(current_user) if current_user else {}
        ctk.set_appearance_mode(self.settings.get("appearance", APPEARANCE_MODE))
        ctk.set_default_color_theme(self.settings.get("theme", COLOR_THEME))
        set_font_scale(self.settings.get("font_scale", FONT_SCALE_DEFAULT))
        self.database = _build_database()
        self.database.initialize()

        self.title(APP_TITLE)
        self.geometry(APP_GEOMETRY)
        self.minsize(APP_MIN_WIDTH, APP_MIN_HEIGHT)
        self.attributes("-alpha", 0.0)

        self.grid_rowconfigure(0, weight=0, minsize=TOPNAV_HEIGHT)
        self.grid_rowconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=0)
        self.grid_columnconfigure(1, weight=1)

        self.active_menu = None
        self.menu_buttons = {}
        self.sub_frames = {}
        self.logout_requested = False
        self._current_page = "Overview"
        self._current_module = None

        self.create_sidebar()
        self.create_topnav()
        self.create_main_content()
        self.create_status_bar()
        self.update_clock()
        self._schedule_auto_lock()
        self.after(100, self.fade_in)
        _apply_window_icon(self)
    
    def tr(self, id_txt, en_txt):
        lang = getattr(self, "language", LANGUAGE)
        return id_txt if lang == "Indonesia" else en_txt
    
    _FEATURE_LABELS = {
        # Pages
        "Overview": ("Ringkasan", "Overview"),
        "Profile": ("Profil", "Profile"),
        "Settings": ("Pengaturan", "Settings"),
        "Pengaturan": ("Pengaturan", "Settings"),
        "Help": ("Bantuan", "Help"),
        # Modules
        "Master": ("Data Master", "Master"),
        "Transaction": ("Transaksi", "Transaction"),
        "Report": ("Laporan", "Report"),
        "General Ledger": ("Buku Besar", "General Ledger"),
        # Categories
        "Pembelian": ("Pembelian", "Purchasing"),
        "Penjualan": ("Penjualan", "Sales"),
        "Produksi": ("Produksi", "Production"),
        # Master
        "Items": ("Barang", "Items"),
        "Supplier": ("Pemasok", "Supplier"),
        "Customer": ("Pelanggan", "Customer"),
        "Warehouses": ("Gudang", "Warehouses"),
        "Tax": ("Pajak", "Tax"),
        "Bill of Materials": ("Struktur Produk (BOM)", "Bill of Materials"),
        # Transactions
        "PO Management": ("Manajemen PO", "PO Management"),
        "Purchase Order": ("Pesanan Pembelian", "Purchase Order"),
        "Goods Received Note": ("Penerimaan Barang", "Goods Received Note"),
        "Purchase Invoice": ("Faktur Pembelian", "Purchase Invoice"),
        "Direct Purchase": ("Pembelian Langsung", "Direct Purchase"),
        "Purchase Return": ("Retur Pembelian", "Purchase Return"),
        "Purchase Payment": ("Pembayaran Pembelian", "Purchase Payment"),
        "Pre-SO Header": ("Header Pra-SO", "Pre-SO Header"),
        "Pre-SO Detail": ("Detail Pra-SO", "Pre-SO Detail"),
        "Sales Order": ("Pesanan Penjualan", "Sales Order"),
        "Delivery Order": ("Surat Jalan", "Delivery Order"),
        "Sales Invoice": ("Faktur Penjualan", "Sales Invoice"),
        "Direct Sales": ("Penjualan Langsung", "Direct Sales"),
        "Sales Return": ("Retur Penjualan", "Sales Return"),
        "Sales Receipt": ("Penerimaan Penjualan", "Sales Receipt"),
        "Production": ("Produksi", "Production"),
        # Reports
        "Purchase Report": ("Laporan Pembelian", "Purchase Report"),
        "Sales Report": ("Laporan Penjualan", "Sales Report"),
        "Production Report": ("Laporan Produksi", "Production Report"),
        # General Ledger
        "Account": ("Akun", "Account"),
        "Cash & Bank Payment": ("Pembayaran Kas & Bank", "Cash & Bank Payment"),
        "Cash & Bank Deposit": ("Penerimaan Kas & Bank", "Cash & Bank Deposit"),
        "Subsidiary Ledger": ("Buku Besar Pembantu", "Subsidiary Ledger"),
    }

    def _translate_feature(self, name):
        pair = self._FEATURE_LABELS.get(name)
        if pair:
            return self.tr(pair[0], pair[1])
        return name
    
    def change_language(self, lang):
        if lang == self.language:
            return
        self.language = lang
        self.settings["language"] = lang
        save_app_settings(self.settings)
        if hasattr(self, "_lang_btn"):
            self._lang_btn.configure(text="ID" if lang == "Indonesia" else "EN")
        self._rebuild_sidebar()
        self.open_page("Settings")

    def _rebuild_sidebar(self):
        self.sidebar.destroy()
        self.menu_buttons.clear()
        self.sub_frames.clear()
        self.direct_nav.clear()
        self.active_menu = None
        self.create_sidebar()
    
    def _make_brand_logo(self, parent):
        if not APP_ICON_PATH:
            return None
        try:
            from PIL import Image
            img = Image.open(APP_ICON_PATH).convert("RGBA")
            self._brand_logo_img = ctk.CTkImage(
                light_image=img, dark_image=img, size=(36, 36),
            )
            return ctk.CTkLabel(
                parent, image=self._brand_logo_img, text="",
                fg_color="transparent",
            )
        except Exception:
            return None

    def _logout(self):
        if not messagebox.askyesno(
            self.tr("Logout", "Logout"),
            self.tr("Keluar dari sesi ini?\nSemua data yang belum disimpan akan hilang.",
                    "Log out of this session?\nAny unsaved data will be lost."),
            parent=self):
            return
        self.current_user = {}
        self.logout_requested = True
        self.destroy()

    def fade_in(self):
        a = self.attributes("-alpha")
        if a < 1.0:
            self.attributes("-alpha", min(1.0, a + 0.05))
            self.after(20, self.fade_in)

    def create_sidebar(self):
        self.sidebar = ctk.CTkFrame(self, width=260, corner_radius=0,
                                    fg_color=SIDEBAR_BG)
        self.sidebar.grid(row=0, column=0, rowspan=2, sticky="nsew")
        self.sidebar.grid_columnconfigure(0, weight=1)
        self.sidebar.grid_rowconfigure(2, weight=1)
        
        brand = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand.grid(row=0, column=0, padx=20, pady=(24, 14), sticky="ew")

        brand_logo = self._make_brand_logo(brand)
        if brand_logo is not None:
            brand_logo.pack(side="left", padx=(0, 10))
        else:
            brand_icon = ctk.CTkFrame(brand, width=32, height=32, corner_radius=8,
                                      fg_color=SIDEBAR_LOGO_COLOR)
            brand_icon.pack(side="left", padx=(0, 10))
            brand_icon.pack_propagate(False)
            ctk.CTkLabel(brand_icon, text="G", font=ui_font(16, "bold"),
                         text_color="#0f172a").pack(expand=True)
        brand_text = ctk.CTkFrame(brand, fg_color="transparent")
        
        brand_text.pack(side="left")
        ctk.CTkLabel(brand_text, text="GSP ERP",
                     font=ui_font("h2", "bold"),
                     text_color=SIDEBAR_LOGO_COLOR, anchor="w").pack(anchor="w")
        ctk.CTkLabel(brand_text, text="Global Sejahtera Polymer",
                     font=ui_font("caption"), text_color="#94a3b8",
                     anchor="w").pack(anchor="w")

        self.direct_nav = {}
        overview_btn = NavButton(
            self.sidebar, ICON["home"], self._translate_feature("Overview"),
            command=lambda: self.open_page("Overview"),
            show_chevron=False,
        )
        overview_btn.grid(row=1, column=0, sticky="ew", padx=8, pady=(0, 6))
        self.direct_nav["Overview"] = overview_btn
        overview_btn.set_active(True)

        self.menu_area = ctk.CTkScrollableFrame(
            self.sidebar, fg_color="transparent", corner_radius=0,
            scrollbar_button_color="#475569")
        self.menu_area.grid(row=2, column=0, sticky="nsew", padx=4)
        
        menus = {
            ("master", "Master", ICON["master"]): [
                ("items", "Items"), ("supplier", "Supplier"),
                ("customer", "Customer"), ("warehouse", "Warehouses"),
                ("tax", "Tax"),
                ("bom", "Bill of Materials"),
            ],
            ("transaction", "Transaction", ICON["transaction"]): [
                ("po_mgmt", "PO Management"),
                (None, "Pembelian", [
                    "Purchase Order", "Goods Received Note",
                    "Purchase Invoice", "Direct Purchase",
                    "Purchase Return", "Purchase Payment"]),
                (None, "Penjualan", [
                    "Pre-SO Header", "Pre-SO Detail", "Sales Order",
                    "Delivery Order", "Sales Invoice", "Direct Sales",
                    "Sales Return", "Sales Receipt"]),
                (None, "Produksi", ["Production"]),
            ],
            ("report", "Report", ICON["report"]): [
                ("r_purchase", "Purchase Report"),
                ("r_sales", "Sales Report"),
                ("r_production", "Production Report"),
            ],
            ("ledger", "General Ledger", ICON["ledger"]): [
                ("account", "Account"),
                ("cashpay", "Cash & Bank Payment"),
                ("cashdep", "Cash & Bank Deposit"),
                ("sub_ledger", "Subsidiary Ledger"),
            ],
        }

        direct_icons = {
            "Items": ICON["package"], "Supplier": ICON["people"],
            "Customer": ICON["people"], "Warehouses": ICON["warehouse"],
            "Tax": ICON["ledger"],
            "Bill of Materials": ICON["document"],
            "PO Management": ICON["document"],
            "Purchase Report": ICON["chart"], "Sales Report": ICON["chart"],
            "Production Report": ICON["chart"],
            "Account": ICON["ledger"],
            "Cash & Bank Payment": ICON["receivable"],
            "Cash & Bank Deposit": ICON["receivable"],
            "Subsidiary Ledger": ICON["chart"],
        }
            
        for (_, sec_label, sec_icon), entries in menus.items():
            section_btn = NavButton(
                self.menu_area, sec_icon, self._translate_feature(sec_label),
                command=lambda name=sec_label: self.toggle_menu(name),
                show_chevron=True, is_section=True,
            )
            
            section_btn.pack(fill="x", padx=6, pady=(6, 0))
            sub_frame = ctk.CTkFrame(self.menu_area, fg_color="transparent")
            for entry in entries:
                
                if len(entry) == 3:
                    _, cat_title, cat_items = entry
                    ctk.CTkLabel(sub_frame,
                                 text=self._translate_feature(cat_title).upper(),
                                 font=ui_font("micro", "bold"),
                                 text_color="#64748b", anchor="w"
                                 ).pack(fill="x", padx=(18, 0), pady=(10, 2))
                    for item in cat_items:
                        NavButton(
                            sub_frame, ICON["dot"],
                            self._translate_feature(item),
                            command=lambda name=item: self.open_form(name),
                            font_size="small", indent=10,
                        ).pack(fill="x")
                else:
                    _, item_label = entry
                    NavButton(
                        sub_frame,
                        direct_icons.get(item_label, ICON["dot"]),
                        self._translate_feature(item_label),
                        command=lambda name=item_label: self.open_form(name),
                        font_size="small", indent=6,
                    ).pack(fill="x")
    
            sub_frame.pack_forget()
            self.menu_buttons[sec_label] = section_btn
            self.sub_frames[sec_label] = sub_frame

        bottom = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        bottom.grid(row=3, column=0, sticky="ew", padx=8, pady=(10, 12))
        ctk.CTkFrame(bottom, height=1, fg_color="#334155").pack(
            fill="x", pady=(0, 8))
            
        for icon_t, label, page in [
            (ICON["profile"], self.tr("Profil", "Profile"), "Profile"),
            (ICON["settings"], self.tr("Pengaturan", "Settings"), "Settings"),
            (ICON["help"], self.tr("Bantuan", "Help"), "Help"),
        ]:
            nav = NavButton(bottom, icon_t, label,
                            command=lambda name=page: self.open_page(name))
            nav.pack(fill="x", pady=1)
            self.direct_nav[page] = nav    
            
        ctk.CTkFrame(bottom, height=1, fg_color="#334155").pack(
            fill="x", pady=(8, 6))
        logout_nav = NavButton(bottom, ICON["logout"], "Logout",
                               command=self._logout)
        logout_nav.pack(fill="x", pady=1)
        logout_nav.icon_label.configure(text_color="#f87171")
        logout_nav.text_label.configure(text_color="#f87171")

    def create_topnav(self):
        """Top navigation bar dengan breadcrumb, search, dan quick toggles."""
        self.topnav = ctk.CTkFrame(
            self, height=TOPNAV_HEIGHT, corner_radius=0,
            fg_color=TOPNAV_BG, border_width=0,
        )
        self.topnav.grid(row=0, column=1, sticky="ew")
        self.topnav.grid_propagate(False)

        self._page_title_label = ctk.CTkLabel(
            self.topnav, text="Overview",
            font=ui_font("h2", "bold"),
            text_color=TEXT_PRIMARY, anchor="w",
        )
        self._page_title_label.pack(side="left", padx=(24, 0), pady=10)

        right = ctk.CTkFrame(self.topnav, fg_color="transparent")
        right.pack(side="right", padx=(0, 16), pady=10)

        user = self.current_user or {}
        dn = user.get("display_name") or user.get("username") or "User"
        ini = "".join(p[0] for p in dn.split()[:2]).upper() or "U"

        self._user_btn = ctk.CTkButton(
            right, text=f"  {ini}  {dn}  ", height=32,
            fg_color=("#f1f5f9", "#334155"),
            hover_color=("#e2e8f0", "#475569"),
            text_color=TEXT_PRIMARY,
            font=ui_font("small", "bold"),
            command=lambda: self.open_page("Profile"),
        )
        self._user_btn.pack(side="left", padx=(8, 0))

        self._notif_btn = ctk.CTkButton(
            right, text=ICON["alert"], width=40, height=32,
            fg_color="transparent", text_color=TEXT_MUTED,
            hover_color=("#f1f5f9", "#334155"),
            font=ui_font("body"),
            command=self._on_notif_click,
        )
        self._notif_btn.pack(side="left", padx=2)

        appearance = self.settings.get("appearance", APPEARANCE_MODE)
        self._theme_btn = ctk.CTkButton(
            right,
            text=GLYPH_SUN if appearance == "Light" else GLYPH_MOON,
            width=40, height=32,
            fg_color="transparent", text_color=TEXT_MUTED,
            hover_color=("#f1f5f9", "#334155"),
            font=ui_font("body"),
            command=self._toggle_theme,
        )
        self._theme_btn.pack(side="left", padx=2)
        
        # Language toggle
        self._lang_btn = ctk.CTkButton(
            right,
            text="ID" if getattr(self, "language", LANGUAGE) == "Indonesia" else "EN",
            width=40, height=32,
            fg_color="transparent", text_color=TEXT_MUTED,
            hover_color=("#f1f5f9", "#334155"),
            font=ui_font("small", "bold"),
            command=self._toggle_language,
        )
        self._lang_btn.pack(side="left", padx=2)

        self._search_entry = ctk.CTkEntry(
            right, placeholder_text=self.tr("Cari menu...", "Search menu..."),
            width=180, height=32, font=ui_font("small"),
        )
        self._search_entry.pack(side="left", padx=(0, 12))
        self._search_entry.bind("<Return>", self._quick_search)

        self._notif_refresh()
    
    def _set_page_location(self, page, module=None):
        """Update topnav breadcrumb & current page tracking.
        `page`/`module` tetap key internal (English); tampilan diterjemahkan.
        """
        self._current_page = page
        self._current_module = module
        page_disp = self._translate_feature(page)
        if module:
            mod_disp = self._translate_feature(module)
            self._page_title_label.configure(text=f"{mod_disp}  /  {page_disp}")
        else:
            self._page_title_label.configure(text=page_disp)
    
    def _toggle_language(self):
        new = "English" if self.language == "Indonesia" else "Indonesia"
        self.language = new
        self.settings["language"] = new
        save_app_settings(self.settings)
        self._lang_btn.configure(text="ID" if new == "Indonesia" else "EN")
        self._rebuild_sidebar()

        current = getattr(self, "_current_page", "Overview")
        if current in ("Overview", "Profile", "Settings", "Help"):
            self.open_page(current)
        elif current == "PO Management":
            self.clear_main_area()
            self.show_po_management()
        else:
            self.open_form(current)

        Toast(
            self,
            ("Bahasa diubah ke Indonesia" if new == "Indonesia"
             else "Language changed to English"),
            "info", 1800,
        )

    def _toggle_theme(self):
        current = self.settings.get("appearance", APPEARANCE_MODE)
        new = "Dark" if current == "Light" else "Light"
        ctk.set_appearance_mode(new)
        self.settings["appearance"] = new
        save_app_settings(self.settings)
        self._theme_btn.configure(
            text=GLYPH_SUN if new == "Light" else GLYPH_MOON,
        )
        if self._current_page == "Overview":
            self.show_overview()
        Toast(
            self,
            f"Mode {'Terang' if new == 'Light' else 'Gelap'} aktif",
            "info", 1500,
        )

    def _count_overdue(self):
        try:
            rows = self.database.get_outstanding_documents(limit=500)
        except Exception:
            return 0
        return sum(
            1 for r in rows
            if (self._days_overdue(r["due_date"]) or 0) > 0
        )

    def _notif_refresh(self):
        n = self._count_overdue()
        if n > 0:
            self._notif_btn.configure(
                text=f"{ICON['alert']} {n}", width=68,
                text_color="#dc2626",
            )
        else:
            self._notif_btn.configure(
                text=ICON["alert"], width=40,
                text_color=TEXT_MUTED,
            )

    def _on_notif_click(self):
        self.open_page("Overview")
    
    def _quick_search(self, _event=None):
        q = self._search_entry.get().strip().lower()
        if not q:
            return
        page_alias = {
            "overview": "Overview", "ringkasan": "Overview",
            "profile": "Profile", "profil": "Profile",
            "pengaturan": "Settings", "settings": "Settings",
            "help": "Help", "bantuan": "Help",
        }
        for internal in ALL_MENU_LABELS:
            candidates = {
                internal.lower(),
                self._translate_feature(internal).lower(),
            }
            if any(q in c for c in candidates):
                self._search_entry.delete(0, "end")
                key = internal.lower()
                if key in page_alias:
                    self.open_page(page_alias[key])
                elif internal == "Pengaturan":
                    self.open_page("Settings")
                else:
                    self.open_form(internal)
                return
        Toast(self, f"Tidak ditemukan: {q}", "info", 1800)

    # ---------- NAVIGATION ----------
    def toggle_menu(self, menu_name):
        for button in self.direct_nav.values():
            button.set_active(False)
        if self.active_menu == menu_name:
            self.sub_frames[menu_name].pack_forget()
            self.menu_buttons[menu_name].set_active(False)
            self.menu_buttons[menu_name].set_expanded(False)
            self.active_menu = None
            return
        if self.active_menu:
            self.sub_frames[self.active_menu].pack_forget()
            self.menu_buttons[self.active_menu].set_active(False)
            self.menu_buttons[self.active_menu].set_expanded(False)
        self.sub_frames[menu_name].pack(
            fill="x", padx=14, pady=2, after=self.menu_buttons[menu_name])
        self.menu_buttons[menu_name].set_active(True)
        self.menu_buttons[menu_name].set_expanded(True)
        self.active_menu = menu_name
    
    def open_page(self, page_name):
        if self.active_menu:
            self.sub_frames[self.active_menu].pack_forget()
            self.menu_buttons[self.active_menu].set_active(False)
            self.menu_buttons[self.active_menu].set_expanded(False)
            self.active_menu = None
        for name, button in self.direct_nav.items():
            button.set_active(name == page_name)
        if page_name == "Overview":
            self.show_overview()
        elif page_name == "Profile":
            self.show_profile()
        elif page_name == "Settings":
            self.show_settings()
        elif page_name == "Help":
            self.show_help()

    def open_form(self, form_name):
        for button in self.direct_nav.values():
            button.set_active(False)
        if form_name == "PO Management":
            self.clear_main_area()
            self.show_po_management()
            return
        form_classes = {
            "Items": ItemForm, "Supplier": SupplierForm,
            "Customer": CustomerForm, "Warehouses": WarehouseForm,
            "Tax": TaxForm,
            "Bill of Materials": BillOfMaterialsForm,
            "Purchase Order": PurchaseOrderForm,
            "Goods Received Note": GoodsReceivedForm,
            "Purchase Invoice": PurchaseInvoiceForm,
            "Direct Purchase": DirectPurchaseForm,
            "Purchase Return": PurchaseReturnForm,
            "Purchase Payment": PurchasePaymentForm,
            "Pre-SO Header": PreSOHeaderForm,
            "Pre-SO Detail": PreSODetailForm,
            "Sales Order": SalesOrderForm,
            "Delivery Order": DeliveryOrderForm,
            "Sales Invoice": SalesInvoiceForm,
            "Direct Sales": DirectSalesForm,
            "Sales Return": SalesReturnForm,
            "Sales Receipt": SalesReceiptForm,
            "Production": ProductionForm,
            "Purchase Report": PurchaseReportForm,
            "Sales Report": SalesReportForm,
            "Production Report": ProductionReportForm,
            "Account": AccountForm,
            "Cash & Bank Payment": CashBankPaymentForm,
            "Cash & Bank Deposit": CashBankDepositForm,
            "Subsidiary Ledger": SubsidiaryLedgerForm,
        }
        self.clear_main_area()
        self._set_page_location(form_name, FORM_MODULE.get(form_name))
        fc = form_classes.get(form_name)
        if fc:
            fc(self)
        else:
            PlaceholderForm(self, form_name)

    def create_main_content(self):
        self.main_area = ctk.CTkFrame(self, fg_color=MAIN_BG, corner_radius=0)
        self.main_area.grid(row=1, column=1, sticky="nsew")
        self.show_overview()

    def clear_main_area(self):
        for w in self.main_area.winfo_children():
            w.destroy()

    def _safe_fetchall(self, sql, params=()):
        try:
            if hasattr(self.database, "fetchall"):
                return self.database.fetchall(sql, params)
        except Exception:
            pass
        try:
            with self.database.connect() as conn:
                return conn.execute(sql, params).fetchall()
        except Exception:
            return []

    def _chart_theme(self):
        mode = ctk.get_appearance_mode()
        idx = 0 if mode == "Light" else 1

        def pick(c, fb):
            if isinstance(c, tuple) and len(c) > idx:
                return c[idx]
            return c if isinstance(c, str) else fb
        return {
            "bg": pick(CARD_BG, "#ffffff"),
            "text": pick(TEXT_MUTED, "#64748b"),
            "strong": pick(TEXT_PRIMARY, "#1e293b"),
            "accent": "#2563eb" if mode == "Light" else "#38bdf8",
        }

    def show_overview(self):
        self.clear_main_area()
        self._set_page_location("Overview")

        header = ctk.CTkFrame(self.main_area, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(16, 12))
        ctk.CTkLabel(
            header,
            text=_format_date_locale(datetime.datetime.now(), self.language),
            font=ui_font("caption"), text_color=TEXT_MUTED,
        ).pack(side="left", pady=(8, 0))

        quick = ctk.CTkFrame(header, fg_color="transparent")
        quick.pack(side="right")
        for label, form_name, color, hover in [
            (self.tr("+ Purchase Order", "+ Purchase Order"),
             "Purchase Order", "#2563eb", "#1d4ed8"),
            (self.tr("+ Sales Order", "+ Sales Order"),
             "Sales Order", "#059669", "#047857"),
            (self.tr("+ Sales Invoice", "+ Sales Invoice"),
             "Sales Invoice", "#7c3aed", "#6d28d9"),
        ]:
            ctk.CTkButton(
                quick, text=label, width=155, height=36,
                fg_color=color, hover_color=hover,
                font=ui_font("small", "bold"),
                command=lambda n=form_name: self.open_form(n),
            ).pack(side="left", padx=4)

        scroll = ctk.CTkScrollableFrame(
            self.main_area, fg_color="transparent",
            scrollbar_button_color="#cbd5e1")
        scroll.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        item_count = (self._safe_fetchall(
            "SELECT COUNT(*) AS total FROM items WHERE active=1")
            or [{"total": 0}])[0]["total"]
        partner_count = (self._safe_fetchall(
            "SELECT COUNT(*) AS total FROM partners WHERE active=1")
            or [{"total": 0}])[0]["total"]
        document_count = (self._safe_fetchall(
            "SELECT COUNT(*) AS total FROM documents")
            or [{"total": 0}])[0]["total"]
        warehouse_count = (self._safe_fetchall(
            "SELECT COUNT(*) AS total FROM warehouses WHERE active=1")
            or [{"total": 0}])[0]["total"]

        try:
            receivable, payable = self.database.get_outstanding_summary()
        except Exception:
            receivable = payable = 0
        try:
            outstanding_rows = self.database.get_outstanding_documents(limit=20)
        except Exception:
            outstanding_rows = []
        overdue_count = sum(
            1 for row in outstanding_rows
            if (self._days_overdue(row["due_date"]) or 0) > 0
        )

        cards = ctk.CTkFrame(scroll, fg_color="transparent")
        cards.pack(fill="x", pady=(0, 10))
        for i in range(4):
            cards.grid_columnconfigure(i, weight=1)
        for column, (title, value, color, glyph) in enumerate([
            (self.tr("Barang Aktif", "Active Items"),
             item_count, "#2563eb", ICON["package"]),
            (self.tr("Vendor / Customer", "Partners"),
             partner_count, "#059669", ICON["people"]),
            (self.tr("Total Dokumen", "Documents"),
             document_count, "#7c3aed", ICON["document"]),
            (self.tr("Gudang Aktif", "Warehouses"),
             warehouse_count, "#ea580c", ICON["warehouse"]),
        ]):
            StatCard(cards, title, value, color, glyph=glyph).grid(
                row=0, column=column, padx=6, sticky="nsew")

        cards_out = ctk.CTkFrame(scroll, fg_color="transparent")
        cards_out.pack(fill="x", pady=(0, 10))
        for i in range(4):
            cards_out.grid_columnconfigure(i, weight=1)
        for column, (title, value, color, prefix, glyph) in enumerate([
            (self.tr("Piutang (AR)", "Receivables"),
             receivable, "#0891b2", "Rp ", ICON["receivable"]),
            (self.tr("Utang (AP)", "Payables"),
             payable, "#dc2626", "Rp ", ICON["payable"]),
            (self.tr("Jatuh Tempo", "Overdue"),
             overdue_count, "#ea580c", "", ICON["overdue"]),
            (self.tr("Total Outstanding", "Total Outstanding"),
             receivable + payable, "#7c3aed", "Rp ", ICON["total"]),
        ]):
            StatCard(cards_out, title, value, color, prefix=prefix, glyph=glyph
                     ).grid(row=0, column=column, padx=6, sticky="nsew")

        middle = ctk.CTkFrame(scroll, fg_color="transparent")
        middle.pack(fill="x", pady=(0, 10))
        middle.grid_columnconfigure((0, 1), weight=1)
        self._overview_monthly_chart(middle, 0)
        self._overview_low_stock(middle, 1)
        self._overview_recent_documents(scroll)
        self._overview_outstanding(scroll, outstanding_rows)

        ctk.CTkLabel(
            scroll,
            text=f"GSP ERP • v{APP_VERSION}  |  {len(outstanding_rows)} "
                 + self.tr("dokumen outstanding", "outstanding documents"),
            font=ui_font("caption"), text_color=TEXT_MUTED,
        ).pack(anchor="e", pady=(4, 12), padx=6)

        self._notif_refresh()

    def _section_header(self, parent, glyph, title):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(14, 8))
        ctk.CTkLabel(row, text=glyph, font=ui_font("body", "bold"),
                     text_color="#2563eb").pack(side="left", padx=(0, 8))
        ctk.CTkLabel(row, text=title, font=ui_font("h3", "bold"),
                     text_color=TEXT_PRIMARY).pack(side="left")
        return row

    def _overview_monthly_chart(self, parent, column):
        card = ctk.CTkFrame(parent, fg_color=CARD_BG, border_width=1,
                            border_color=CARD_BORDER, corner_radius=12)
        card.grid(row=0, column=column, padx=6, sticky="nsew")
        self._section_header(card, ICON["chart"],
                             self.tr("List Pengiriman", "Delivery List"))
        rows = self._safe_fetchall(
            """SELECT substr(document_date, 1, 7) AS ym,
                    SUM(net_total) AS total, COUNT(*) AS cnt
            FROM documents
            GROUP BY ym ORDER BY ym DESC LIMIT 6""")
        rows = list(reversed(rows)) if rows else []
        theme = self._chart_theme()
        canvas = tk.Canvas(card, height=170, bg=theme["bg"],
                           highlightthickness=0)
        canvas.pack(fill="x", padx=14, pady=(6, 14))
        canvas.update_idletasks()
        width = canvas.winfo_width() or 420
        if not rows:
            canvas.create_text(width / 2, 80,
                               text=self.tr("Belum ada data transaksi",
                                            "No transaction data yet"),
                               fill=theme["text"], font=ui_font("small"))
            return
        max_val = max((float(r["total"] or 0) for r in rows), default=1) or 1
        n = len(rows)
        step = (width - 40) / n
        bar_w = min(38, step * 0.55)
        for i, row in enumerate(rows):
            val = float(row["total"] or 0)
            bar_h = max(2, (val / max_val) * 110)
            cx = 20 + i * step + step / 2
            base_y = 140
            canvas.create_rectangle(cx - bar_w / 2, base_y - bar_h,
                                    cx + bar_w / 2, base_y,
                                    fill=theme["accent"], outline="")
            try:
                ml = datetime.datetime.strptime(
                    row["ym"] + "-01", "%Y-%m-%d").strftime("%b")
            except Exception:
                ml = str(row["ym"])[-2:]
            canvas.create_text(cx, base_y + 12, text=ml,
                               fill=theme["text"], font=ui_font("micro"))
            canvas.create_text(
                cx, base_y - bar_h - 8,
                text=(f"{val/1_000_000:.1f}M" if val >= 1_000_000
                      else f"{val/1_000:.0f}K" if val >= 1_000
                      else f"{val:.0f}"),
                fill=theme["strong"], font=ui_font("micro", "bold"))
    
    def _overview_low_stock(self, parent, column):
        card = ctk.CTkFrame(parent, fg_color=CARD_BG, border_width=1,
                            border_color=CARD_BORDER, corner_radius=12)
        card.grid(row=0, column=column, padx=6, sticky="nsew")
        self._section_header(card, ICON["alert"],
                             self.tr("Stok Menipis", "Low Stock Alerts"))
        rows = self._safe_fetchall(
            """SELECT i.item_code, i.item_name,
                      COALESCE(SUM(m.quantity_in), 0)
                        - COALESCE(SUM(m.quantity_out), 0) AS qty
               FROM items i
               LEFT JOIN stock_movements m ON m.item_code = i.item_code
               WHERE i.active = 1
               GROUP BY i.item_code, i.item_name
               HAVING qty < 10
               ORDER BY qty ASC
               LIMIT 6"""
        )
        if not rows:
            ctk.CTkLabel(
                card,
                text=self.tr(
                    "Data stok belum tersedia.\n"
                    "Silakan buat transaksi masuk terlebih dahulu.",
                    "Stock data unavailable.\n"
                    "Create a receipt transaction first."),
                text_color=TEXT_MUTED, justify="left",
            ).pack(anchor="w", padx=18, pady=20)
            return
        for row in rows:
            qty_val = float(row["qty"] or 0)
            line = ctk.CTkFrame(card, fg_color="transparent")
            line.pack(fill="x", padx=18, pady=3)
            ctk.CTkLabel(line, text=f"• {row['item_code']}",
                         font=ui_font("small", "bold"),
                         text_color=TEXT_PRIMARY, anchor="w").pack(side="left")
            ctk.CTkLabel(line, text=f"{qty_val:g}",
                         font=ui_font("small", "bold"),
                         text_color=("#dc2626" if qty_val <= 0 else "#ea580c"),
                         anchor="e").pack(side="right")
        ctk.CTkLabel(
            card,
            text=self.tr("Segera lakukan pembelian ulang.",
                         "Reorder soon to avoid stock-out."),
            font=ui_font("micro"), text_color=TEXT_MUTED,
        ).pack(anchor="w", padx=18, pady=(10, 16))

    def _overview_recent_documents(self, parent):
        card = ctk.CTkFrame(parent, fg_color=CARD_BG, border_width=1,
                            border_color=CARD_BORDER, corner_radius=12)
        card.pack(fill="x", pady=(0, 10))
        header = self._section_header(card, ICON["clock"],
                                      self.tr("Dokumen Terbaru",
                                              "Recent Documents"))
        ctk.CTkButton(
            header, text=self.tr("Lihat Semua →", "View All →"),
            width=110, height=26, fg_color="transparent",
            text_color="#2563eb", hover_color=("#e0e7ff", "#1e3a8a"),
            command=lambda: self.open_form("Sales Invoice"),
        ).pack(side="right")
        rows = self._safe_fetchall(
            """SELECT document_number, document_type, document_date,
                      partner_code, net_total, status
               FROM documents ORDER BY id DESC LIMIT 6""")
        if not rows:
            ctk.CTkLabel(card, text=self.tr("Belum ada dokumen.",
                                            "No documents yet."),
                         text_color=TEXT_MUTED).pack(anchor="w", padx=18,
                                                     pady=20)
            return
        table = ModernTable(
            card,
            columns=("no", "type", "date", "partner", "total", "status"),
            headings=(self.tr("Nomor", "Number"), self.tr("Tipe", "Type"),
                      self.tr("Tanggal", "Date"), self.tr("Partner", "Partner"),
                      self.tr("Total", "Total"), self.tr("Status", "Status")),
            widths=(150, 130, 100, 150, 120, 90),
            align={"total": "e"},
        )
        table.pack(fill="x", padx=18, pady=(4, 16))
        table.set_rows([
            (row["document_number"], row["document_type"],
             row["document_date"], row["partner_code"] or "-",
             f"{float(row['net_total'] or 0):,.2f}",
             str(row["status"]).title())
            for row in rows])

    def _overview_outstanding(self, parent, outstanding_rows):
        card = ctk.CTkFrame(parent, fg_color=CARD_BG, border_width=1,
                            border_color=CARD_BORDER, corner_radius=12)
        card.pack(fill="both", expand=True)
        self._section_header(
            card, ICON["briefcase"],
            self.tr("Dokumen Outstanding (Piutang & Utang)",
                    "Outstanding Documents (AR & AP)"))
        if not outstanding_rows:
            ctk.CTkLabel(
                card,
                text=self.tr(
                    "Tidak ada dokumen outstanding. Semua invoice sudah lunas.",
                    "No outstanding documents. All invoices are fully paid."),
                text_color=TEXT_MUTED,
            ).pack(anchor="w", padx=18, pady=24)
            return
        table = ModernTable(
            card,
            columns=("document", "type", "date", "due", "partner",
                     "total", "paid", "outstanding", "age"),
            headings=(self.tr("Dokumen", "Document"), self.tr("Tipe", "Type"),
                      self.tr("Tanggal", "Date"),
                      self.tr("Jatuh Tempo", "Due Date"),
                      self.tr("Vendor", "Partner"), self.tr("Total", "Total"),
                      self.tr("Dibayar", "Paid"),
                      self.tr("Sisa", "Outstanding"), self.tr("Umur", "Age")),
            widths=(150, 70, 95, 95, 180, 110, 100, 110, 80),
            align={"total": "e", "paid": "e", "outstanding": "e",
                   "age": "e"},
        )
        table.pack(fill="both", expand=True, padx=18, pady=(4, 16))
        rows = []
        for row in outstanding_rows:
            is_rec = row["document_type"] == "Sales Invoice"
            tl = (self.tr("Piutang", "AR") if is_rec
                  else self.tr("Utang", "AP"))
            overdue = self._days_overdue(row["due_date"])
            if overdue is None:
                age_text = "-"
            elif overdue > 0:
                age_text = f"{overdue} hr ⚠"
            else:
                age_text = f"{-overdue} hr"
            rows.append((
                row["document_number"], tl, row["document_date"],
                row["due_date"] or "-", row["partner_name"],
                f"{float(row['net_total'] or 0):,.2f}",
                f"{float(row['paid_amount'] or 0):,.2f}",
                f"{float(row['outstanding'] or 0):,.2f}", age_text))
        table.set_rows(rows)

    @staticmethod
    def _days_overdue(due_date_str):
        if not due_date_str:
            return None
        try:
            due = datetime.date.fromisoformat(str(due_date_str)[:10])
        except ValueError:
            return None
        return (datetime.date.today() - due).days

    # ---------- PO Management (verbatim, + page location) ----------
    def show_po_management(self):
        self.clear_main_area()
        self._set_page_location("PO Management", "Transaction")
        header = ctk.CTkFrame(self.main_area, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(18, 8))
        tb = ctk.CTkFrame(header, fg_color="transparent")
        tb.pack(side="left")
        ctk.CTkLabel(tb, text="📋 " + self.tr("Manajemen Purchase Order",
                                              "Purchase Order Management"),
                     font=ui_font(24, "bold"),
                     text_color=TEXT_PRIMARY).pack(anchor="w")
        ctk.CTkLabel(tb, text=self.tr(
            "Buka / tutup PO untuk mengontrol penerimaan barang",
            "Open / close POs to control goods receipt"),
            font=ui_font(11), text_color=TEXT_MUTED).pack(anchor="w")
        ctk.CTkButton(header, text="＋ " + self.tr("PO Baru", "New PO"),
                      width=140, height=36, fg_color="#2563eb",
                      hover_color="#1d4ed8", font=ui_font(12, "bold"),
                      command=lambda: self.open_form("Purchase Order")
                      ).pack(side="right")
        toolbar = ctk.CTkFrame(self.main_area, fg_color=CARD_BG,
                               border_width=1, border_color=CARD_BORDER,
                               corner_radius=10)
        toolbar.pack(fill="x", padx=24, pady=(0, 10))
        inner = ctk.CTkFrame(toolbar, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=10)
        ctk.CTkLabel(inner, text=self.tr("Filter Status:", "Status Filter:"),
                     text_color=TEXT_MUTED, font=ui_font(12)
                     ).pack(side="left")
        self._po_filter_var = ctk.StringVar(value="All")
        ctk.CTkOptionMenu(inner, values=["All", "draft", "posted", "closed"],
                          width=140, variable=self._po_filter_var,
                          command=lambda _v: self._po_refresh_list()
                          ).pack(side="left", padx=(8, 16))
        ctk.CTkButton(inner, text="🔓 " + self.tr("Open PO", "Open PO"),
                      width=130, fg_color="#059669", hover_color="#047857",
                      font=ui_font(12, "bold"),
                      command=self._po_open_selected
                      ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(inner, text="🔒 " + self.tr("Close PO", "Close PO"),
                      width=130, fg_color="#dc2626", hover_color="#b91c1c",
                      font=ui_font(12, "bold"),
                      command=self._po_close_selected
                      ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(inner, text="🔄 " + self.tr("Refresh", "Refresh"),
                      width=110, fg_color="transparent", border_width=1,
                      border_color="#cbd5e1", text_color=TEXT_MUTED,
                      command=self._po_refresh_list).pack(side="right")
        card = ctk.CTkFrame(self.main_area, fg_color=CARD_BG, border_width=1,
                            border_color=CARD_BORDER, corner_radius=12)
        card.pack(fill="both", expand=True, padx=24, pady=(0, 24))
        style_tree()
        tw = ctk.CTkFrame(card, fg_color="transparent")
        tw.pack(fill="both", expand=True, padx=16, pady=16)
        columns = ("number", "date", "partner", "total", "status")
        self.po_tree = ttk.Treeview(tw, columns=columns, show="headings",
                                    style="Modern.Treeview", height=18,
                                    selectmode="extended")
        hd = {"number": self.tr("Nomor PO", "PO Number"),
              "date": self.tr("Tanggal", "Date"),
              "partner": self.tr("Supplier", "Supplier"),
              "total": self.tr("Total", "Total"),
              "status": self.tr("Status", "Status")}
        wd = {"number": 170, "date": 120, "partner": 240, "total": 160,
              "status": 130}
        for col in columns:
            self.po_tree.heading(col, text=hd[col])
            self.po_tree.column(col, width=wd[col],
                                anchor="e" if col == "total" else "w")
        self.po_tree.tag_configure("odd", background=zebra_color())
        vsc = ctk.CTkScrollbar(tw, command=self.po_tree.yview)
        self.po_tree.configure(yscrollcommand=vsc.set)
        self.po_tree.pack(side="left", fill="both", expand=True)
        vsc.pack(side="right", fill="y")
        self._po_status_label = ctk.CTkLabel(card, text="",
                                             text_color=TEXT_MUTED,
                                             font=ui_font(11))
        self._po_status_label.pack(anchor="w", padx=16, pady=(0, 12))
        self._po_refresh_list()

    def _po_refresh_list(self):
        if not hasattr(self, "po_tree"):
            return
        for iid in self.po_tree.get_children():
            self.po_tree.delete(iid)
        sf = (self._po_filter_var.get() if hasattr(self, "_po_filter_var")
              else "All")
        sql = ("SELECT id, document_number, document_date, partner_code, "
               "net_total, status FROM documents "
               "WHERE document_type = 'Purchase Order'")
        params = []
        if sf != "All":
            sql += " AND status = ?"
            params.append(sf)
        sql += " ORDER BY id DESC LIMIT 500"
        rows = self._safe_fetchall(sql, params)
        pc = sorted({r["partner_code"] for r in rows if r["partner_code"]})
        pn = {}
        if pc:
            ph = ",".join("?" * len(pc))
            for p in self._safe_fetchall(
                f"SELECT partner_code, partner_name FROM partners "
                f"WHERE partner_code IN ({ph})", pc):
                pn[p["partner_code"]] = p["partner_name"]
        for idx, r in enumerate(rows):
            st = str(r["status"] or "draft").lower()
            disp = ("🔒 CLOSED" if st == "closed"
                    else "🔓 OPEN" if st == "posted"
                    else "🚫 CANCELLED" if st == "cancelled"
                    else "📝 DRAFT")
            self.po_tree.insert(
                "", "end", iid=str(r["id"]),
                values=(r["document_number"], r["document_date"],
                        pn.get(r["partner_code"], r["partner_code"] or "-"),
                        f"{float(r['net_total'] or 0):,.2f}", disp),
                tags=("odd",) if idx % 2 else ())
        if hasattr(self, "_po_status_label"):
            self._po_status_label.configure(
                text=f"{len(rows)} " + self.tr("PO ditampilkan", "PO displayed"))

    def _po_open_selected(self):
        if not hasattr(self, "po_tree"):
            return
        sel = self.po_tree.selection()
        if not sel:
            Toast(self, self.tr("Pilih PO terlebih dahulu.",
                                "Select a PO first."), "info")
            return
        ro = sd = so = 0
        for iid in sel:
            try:
                row = self.database.fetchone(
                    "SELECT id, status FROM documents "
                    "WHERE id=? AND document_type='Purchase Order'",
                    (int(iid),))
            except Exception:
                continue
            if not row:
                continue
            st = str(row["status"] or "").lower()
            if st == "closed":
                try:
                    with self.database.connect() as c:
                        c.execute(
                            "UPDATE documents SET status='posted' WHERE id=?",
                            (int(iid),))
                    ro += 1
                except Exception as e:
                    Toast(self, f"❌ {e}", "error", 5000)
                    return
            elif st == "draft":
                sd += 1
            elif st == "posted":
                so += 1
        if ro:
            Toast(self, "✅ " + self.tr(f"{ro} PO dibuka kembali (OPEN).",
                                        f"{ro} PO(s) reopened (OPEN)."), "info")
        if sd:
            Toast(self, self.tr(
                f"{sd} PO dilewati (masih draft, posting dulu).",
                f"{sd} PO skipped (still draft, post first)."), "info")
        if so:
            Toast(self, self.tr(f"{so} PO sudah OPEN.",
                                f"{so} PO already OPEN."), "info")
        self._po_refresh_list()

    def _po_close_selected(self):
        if not hasattr(self, "po_tree"):
            return
        sel = self.po_tree.selection()
        if not sel:
            Toast(self, self.tr("Pilih PO terlebih dahulu.",
                                "Select a PO first."), "info")
            return
        if not messagebox.askyesno(
            self.tr("Konfirmasi", "Confirm"),
            self.tr(f"Tutup {len(sel)} PO terpilih?\n"
                    "PO yang ditutup tidak dapat menerima barang lagi\n"
                    "(dapat dibuka kembali via tombol Open).",
                    f"Close {len(sel)} selected PO(s)?\n"
                    "Closed POs cannot receive goods anymore\n"
                    "(can be reopened via the Open button)."),
            parent=self):
            return
        cl = sd = sc = 0
        for iid in sel:
            try:
                row = self.database.fetchone(
                    "SELECT id, status FROM documents "
                    "WHERE id=? AND document_type='Purchase Order'",
                    (int(iid),))
            except Exception:
                continue
            if not row:
                continue
            st = str(row["status"] or "").lower()
            if st == "posted":
                try:
                    with self.database.connect() as c:
                        c.execute(
                            "UPDATE documents SET status='closed' WHERE id=?",
                            (int(iid),))
                    cl += 1
                except Exception as e:
                    Toast(self, f"❌ {e}", "error", 5000)
                    return
            elif st == "draft":
                sd += 1
            elif st == "closed":
                sc += 1
        if cl:
            Toast(self, "🔒 " + self.tr(f"{cl} PO ditutup (CLOSED).",
                                        f"{cl} PO(s) closed."), "info")
        if sd:
            Toast(self, self.tr(
                f"{sd} PO dilewati (masih draft, posting dulu).",
                f"{sd} PO skipped (still draft, post first)."), "info")
        if sc:
            Toast(self, self.tr(f"{sc} PO sudah CLOSED.",
                                f"{sc} PO already CLOSED."), "info")
        self._po_refresh_list()

    # ---------- PROFILE / SETTINGS / HELP (verbatim, + _set_page_location) ----------
    def _current_user_id(self):
        u = getattr(self, "current_user", {}) or {}
        uid = u.get("id")
        if uid:
            return uid
        un = u.get("username")
        if not un:
            return None
        r = self.database.fetchone("SELECT id FROM users WHERE username=?",
                                   (un,))
        if r:
            self.current_user["id"] = r["id"]
            return r["id"]
        return None

    def show_profile(self):
        self.clear_main_area()
        self._set_page_location("Profile")
        uid = self._current_user_id()
        if uid:
            fresh = self.database.fetchone("SELECT * FROM users WHERE id=?",
                                           (uid,))
            if fresh:
                self.current_user = dict(fresh)
        u = getattr(self, "current_user", {}) or {}
        dn = (u.get("display_name") or u.get("username")
              or self.tr("Pengguna ERP", "ERP User"))
        un = u.get("username", "")
        role = u.get("role", "Viewer")
        email = u.get("email") or ""
        dept = u.get("department") or ""
        phone = u.get("phone") or ""
        ini = "".join(p[0] for p in dn.split()[:2]).upper() or "U"
        ctk.CTkLabel(self.main_area,
                     text=self.tr("Profil Pengguna", "User Profile"),
                     font=ui_font(24, "bold"),
                     text_color=TEXT_PRIMARY).pack(anchor="w", padx=24,
                                                    pady=(20, 14))
        scroll = ctk.CTkScrollableFrame(self.main_area, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=24, pady=(0, 24))
        pc = ctk.CTkFrame(scroll, fg_color=CARD_BG, border_width=1,
                          border_color=CARD_BORDER, corner_radius=12)
        pc.pack(fill="x", pady=(0, 16))
        ar = ctk.CTkFrame(pc, fg_color="transparent")
        ar.pack(fill="x", padx=24, pady=(20, 12))
        av = ctk.CTkFrame(ar, width=72, height=72, corner_radius=36,
                          fg_color="#0ea5e9")
        av.pack(side="left")
        av.pack_propagate(False)
        ctk.CTkLabel(av, text=ini, font=ui_font(22, "bold"),
                     text_color="#ffffff").pack(expand=True)
        info = ctk.CTkFrame(ar, fg_color="transparent")
        info.pack(side="left", padx=(18, 0))
        ctk.CTkLabel(info, text=dn, font=ui_font(18, "bold"),
                     text_color=TEXT_PRIMARY).pack(anchor="w")
        ctk.CTkLabel(info, text=f"{role}  •  @{un}",
                     text_color=TEXT_MUTED).pack(anchor="w", pady=(2, 0))
        form = ctk.CTkFrame(pc, fg_color="transparent")
        form.pack(fill="x", padx=24, pady=(0, 8))
        pi = {}
        for i, (k, label, v) in enumerate([
            ("display_name", self.tr("Nama Lengkap", "Display Name"), dn),
            ("username", "Username", un),
            ("role", self.tr("Peran", "Role"), role),
            ("department", self.tr("Departemen", "Department"), dept),
            ("email", "Email", email),
            ("phone", self.tr("Telepon", "Phone"), phone),
        ]):
            ctk.CTkLabel(form, text=f"{label}:", width=160, anchor="w",
                         text_color=TEXT_MUTED).grid(row=i, column=0,
                                                     pady=8, sticky="w")
            e = ctk.CTkEntry(form, width=420)
            e.grid(row=i, column=1, pady=8, sticky="w")
            e.insert(0, v)
            if k in {"username", "role"}:
                e.configure(state="readonly", fg_color=READONLY_BG)
            pi[k] = e
        act = ctk.CTkFrame(pc, fg_color="transparent")
        act.pack(fill="x", padx=24, pady=(0, 20))
        ctk.CTkButton(act, text=self.tr("Simpan Profil", "Save Profile"),
                      width=150, fg_color="#2563eb", hover_color="#1d4ed8",
                      command=lambda: self._save_profile(pi)
                      ).pack(side="left")
        ctk.CTkButton(act, text=self.tr("Reset", "Reset"), width=100,
                      fg_color="transparent", border_width=1,
                      border_color="#cbd5e1", text_color=TEXT_MUTED,
                      command=self.show_profile).pack(side="left", padx=(8, 0))
        pw = ctk.CTkFrame(scroll, fg_color=CARD_BG, border_width=1,
                          border_color=CARD_BORDER, corner_radius=12)
        pw.pack(fill="x")
        ctk.CTkLabel(pw, text=self.tr("🔒 Ubah Password", "🔒 Change Password"),
                     font=ui_font(16, "bold"),
                     text_color=TEXT_PRIMARY).pack(anchor="w", padx=24,
                                                    pady=(18, 10))
        pf = ctk.CTkFrame(pw, fg_color="transparent")
        pf.pack(fill="x", padx=24, pady=(0, 8))
        pi2 = {}
        for i, (k, label) in enumerate([
            ("old_password", self.tr("Password Lama", "Old Password")),
            ("new_password", self.tr("Password Baru", "New Password")),
            ("confirm_password", self.tr("Konfirmasi Password",
                                         "Confirm Password")),
        ]):
            ctk.CTkLabel(pf, text=f"{label}:", width=160, anchor="w",
                         text_color=TEXT_MUTED).grid(row=i, column=0,
                                                     pady=8, sticky="w")
            e = ctk.CTkEntry(pf, width=420, show="•")
            e.grid(row=i, column=1, pady=8, sticky="w")
            pi2[k] = e
        ctk.CTkLabel(pw,
                     text=self.tr("Password baru minimal 6 karakter.",
                                  "New password must be at least 6 characters."),
                     text_color=TEXT_MUTED, font=ui_font(11)
                     ).pack(anchor="w", padx=24)
        ctk.CTkButton(pw, text=self.tr("Ubah Password", "Change Password"),
                      width=150, fg_color="#059669", hover_color="#047857",
                      command=lambda: self._change_password(pi2)
                      ).pack(anchor="w", padx=24, pady=(12, 20))

    def _save_profile(self, inputs):
        uid = self._current_user_id()
        if not uid:
            Toast(self, "Sesi tidak valid. Silakan login ulang.",
                  "error", 4000)
            return
        dn = inputs["display_name"].get().strip()
        em = inputs["email"].get().strip()
        dp = inputs["department"].get().strip()
        ph = inputs["phone"].get().strip()
        if not dn:
            Toast(self, "Nama lengkap wajib diisi.", "error")
            return
        if em and "@" not in em:
            Toast(self, "Format email tidak valid.", "error")
            return
        try:
            with self.database.connect() as c:
                c.execute(
                    "UPDATE users SET display_name=?, email=?, "
                    "department=?, phone=? WHERE id=?",
                    (dn, em, dp, ph, uid))
        except sqlite3.Error as e:
            Toast(self, f"Gagal menyimpan: {e}", "error", 4000)
            return
        self.current_user.update({"display_name": dn, "email": em,
                                  "department": dp, "phone": ph})
        self.show_profile()
        Toast(self, self.tr("Profil berhasil diperbarui", "Profile updated"))

    def _change_password(self, inputs):
        uid = self._current_user_id()
        u = getattr(self, "current_user", {}) or {}
        un = u.get("username", "")
        if not uid or not un:
            Toast(self, "Sesi tidak valid. Silakan login ulang.",
                  "error", 4000)
            return
        old = inputs["old_password"].get()
        new = inputs["new_password"].get()
        cf = inputs["confirm_password"].get()
        if not old or not new or not cf:
            Toast(self, "Semua field password wajib diisi.", "error")
            return
        if new != cf:
            Toast(self, "Konfirmasi password tidak cocok.", "error")
            return
        if len(new) < 6:
            Toast(self, "Password baru minimal 6 karakter.", "error")
            return
        if old == new:
            Toast(self, "Password baru harus berbeda dari password lama.",
                  "error")
            return
        if not self.database.authenticate_user(un, old):
            Toast(self, "Password lama salah.", "error")
            return
        nh = hash_password(new)
        try:
            with self.database.connect() as c:
                c.execute("UPDATE users SET password_hash=? WHERE id=?",
                          (nh, uid))
        except sqlite3.Error as e:
            Toast(self, f"Gagal mengubah password: {e}", "error", 4000)
            return
        for e in inputs.values():
            e.delete(0, "end")
        Toast(self, self.tr("Password berhasil diubah", "Password changed"))
    
    def _segmented(self, parent, values, command=None, variable=None,
                   width=0, state="normal"):
        kwargs = dict(
            values=values,
            command=command,
            height=30,
            corner_radius=7,
            font=ui_font(11, "bold"),
            fg_color=("#e2e8f0", "#1e293b"),
            selected_color=("#bfdbfe", "#2563eb"),
            selected_hover_color=("#93c5fd", "#1d4ed8"),
            unselected_color=("#e2e8f0", "#1e293b"),
            unselected_hover_color=("#cbd5e1", "#334155"),
            text_color=("#1e293b", "#f1f5f9"),
            text_color_disabled=("#94a3b8", "#64748b"),
        )
        if variable is not None:
            kwargs["variable"] = variable
        if width:
            kwargs["width"] = width
        if state != "normal":
            kwargs["state"] = state
        return ctk.CTkSegmentedButton(parent, **kwargs)

    def _option_menu(self, parent, values, variable=None, command=None,
                     width=160, state="normal"):
        kwargs = dict(
            values=values,
            width=width,
            height=30,
            corner_radius=7,
            font=ui_font(11),
            fg_color=("#e2e8f0", "#334155"),
            button_color=("#cbd5e1", "#475569"),
            button_hover_color=("#94a3b8", "#64748b"),
            text_color=TEXT_PRIMARY,
            dropdown_fg_color=CARD_BG,
            dropdown_hover_color=("#f1f5f9", "#334155"),
            dropdown_text_color=TEXT_PRIMARY,
            command=command,
        )
        if variable is not None:
            kwargs["variable"] = variable
        if state != "normal":
            kwargs["state"] = state
        return ctk.CTkOptionMenu(parent, **kwargs)

    def _style_checkbox(self, cb):
        cb.configure(
            fg_color=("#2563eb", "#2563eb"),
            hover_color=("#1d4ed8", "#1d4ed8"),
            border_color=("#94a3b8", "#64748b"),
            text_color=TEXT_PRIMARY,
        )
        return cb
    
    def _settings_card(self, parent, title):
        card = ctk.CTkFrame(parent, fg_color=CARD_BG, border_width=1,
                            border_color=CARD_BORDER, corner_radius=12)
        card.pack(fill="x", pady=(0, 14), padx=2)
        header = ctk.CTkFrame(card, fg_color="transparent")
        header.pack(fill="x", padx=22, pady=(16, 10))
        ctk.CTkFrame(header, width=4, height=18, corner_radius=2,
                     fg_color=ACCENT).pack(side="left", padx=(0, 10))
        ctk.CTkLabel(header, text=title, font=ui_font(14, "bold"),
                     text_color=TEXT_PRIMARY).pack(side="left")
        ctk.CTkFrame(card, height=1, fg_color=CARD_BORDER).pack(
            fill="x", padx=22)
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=22, pady=(14, 18))
        return inner

    def _change_appearance(self, mode):
        ctk.set_appearance_mode(mode)
        self.settings["appearance"] = mode
        save_app_settings(self.settings)
        Toast(self, self.tr(
            "Mode tersimpan. Buka ulang form agar tabel memakai warna baru.",
            "Mode saved. Reopen forms so tables use the new colors."),
            "info", 3500)

    def _change_theme(self, theme):
        ctk.set_default_color_theme(theme)
        self.settings["theme"] = theme
        save_app_settings(self.settings)
        Toast(self, self.tr(
            "Tema disimpan. Jalankan ulang aplikasi agar seluruh widget "
            "memakai tema baru.",
            "Theme saved. Restart the application so all widgets use the "
            "new theme."), "info", 4000)

    def _reset_settings(self):
        if not messagebox.askyesno(
            "Reset", self.tr("Kembalikan semua pengaturan ke default?",
                             "Reset all settings to default?"), parent=self):
            return
        self.settings = {"appearance": APPEARANCE_MODE, "theme": COLOR_THEME,
                         "language": LANGUAGE}
        save_app_settings(self.settings)
        ctk.set_appearance_mode(APPEARANCE_MODE)
        ctk.set_default_color_theme(COLOR_THEME)
        self.language = LANGUAGE
        self._rebuild_sidebar()
        self.open_page("Settings")
        Toast(self, self.tr("Pengaturan telah direset",
                            "Settings have been reset"))
        
    def _db_settings(self):
        s = self.settings
        b = s.get("db_backend", DB_BACKEND)
        if b not in SUPPORTED_BACKENDS:
            b = DB_BACKEND
        sp = s.get("db_sqlite_path", SQLITE_PATH)

        ss = dict(SQL_SERVER)
        st = s.get("db_sql_server")
        if isinstance(st, dict):
            ss.update(st)

        auth = str(ss.get("authentication", "")).lower()
        if auth not in ("windows", "sql"):
            auth = "windows" if ss.get("trusted_connection") else "sql"
        ss["authentication"] = auth
        ss["trusted_connection"] = (auth == "windows")

        enc = str(ss.get("encrypt", "yes")).lower()
        if enc in ("mandatory", "true", "1", "yes"):
            enc = "yes"
        elif enc in ("optional", "false", "0", "no"):
            enc = "no"
        elif enc != "strict":
            enc = "yes"
        ss["encrypt"] = enc

        ss.setdefault("database", "")
        ss.setdefault("username", "")
        ss.setdefault("password", "")
        ss.setdefault("remember_password", False)
        ss.setdefault("host_name_in_certificate", "")
        ss.setdefault("additional_parameters", "")
        ss.setdefault("trust_server_certificate", "no")

        ms = dict(MYSQL_CONFIG)
        mt = s.get("db_mysql")
        if isinstance(mt, dict):
            ms.update(mt)
        ps = dict(POSTGRES_CONFIG)
        pt = s.get("db_postgres")
        if isinstance(pt, dict):
            ps.update(pt)
        return {"backend": b, "sqlite_path": sp, "sql_server": ss,
                "mysql": ms, "postgres": ps}
    
    def _db_field(self, parent, label, value, show=None, state="normal",
                  width=360, label_width=160):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=4)
        ctk.CTkLabel(row, text=label, width=label_width, anchor="w",
                     text_color=TEXT_MUTED).pack(side="left")
        e = ctk.CTkEntry(
            row, width=width, height=30, corner_radius=7,
            fg_color=("#ffffff", "#1e293b"),
            border_color=("#cbd5e1", "#334155"),
            text_color=TEXT_PRIMARY,
            placeholder_text_color=TEXT_MUTED,
        )
        if show:
            e.configure(show=show)
        if value not in (None, ""):
            e.insert(0, str(value))
        if state != "normal":
            e.configure(state=state)
        e.pack(side="left", padx=(10, 0))
        return e

    def _db_option_field(self, parent, label, values, value,
                         command=None, width=260, label_width=160,
                         state="normal"):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=4)
        ctk.CTkLabel(row, text=label, width=label_width, anchor="w",
                     text_color=TEXT_MUTED).pack(side="left")
        var = ctk.StringVar(
            value=value if value in values else (values[0] if values else ""))
        opt = self._option_menu(row, values=values, variable=var,
                                command=command, width=width, state=state)
        opt.pack(side="left", padx=(10, 0))
        return var, opt

    def _db_combo_field(self, parent, label, values, value,
                        width=360, label_width=160):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=4)
        ctk.CTkLabel(row, text=label, width=label_width, anchor="w",
                     text_color=TEXT_MUTED).pack(side="left")
        cb = ctk.CTkComboBox(
            row, values=values or [""], width=width, height=30,
            corner_radius=7, font=ui_font(11),
            fg_color=("#ffffff", "#1e293b"),
            border_color=("#cbd5e1", "#334155"),
            button_color=("#cbd5e1", "#475569"),
            button_hover_color=("#94a3b8", "#64748b"),
            text_color=TEXT_PRIMARY,
            dropdown_fg_color=CARD_BG,
            dropdown_hover_color=("#f1f5f9", "#334155"),
            dropdown_text_color=TEXT_PRIMARY,
        )
        if value:
            cb.set(str(value))
        cb.pack(side="left", padx=(10, 0))
        return cb

    
    def _on_backend_change(self, backend_label, fc=None, form_frames=None):
        if fc is None:
            fc = getattr(self, "_db_fc", None)
        if form_frames is None:
            form_frames = getattr(self, "_db_form_frames", None)
        if not fc or not form_frames:
            return
        backend = str(backend_label).split()[0] if backend_label else "sqlite"
        for name, frame in form_frames.items():
            try:
                if name == backend:
                    frame.pack(fill="x")
                else:
                    frame.pack_forget()
            except tk.TclError:
                pass
        opt_btn = getattr(self, "_db_sql_opt_btn", None)
        if opt_btn is not None:
            try:
                if backend == "sqlserver":
                    if not opt_btn.winfo_manager():
                        anchor = getattr(self, "_db_simpan_btn", None)
                        if anchor is not None and anchor.winfo_manager():
                            opt_btn.pack(side="left", padx=(0, 6), before=anchor)
                        else:
                            opt_btn.pack(side="left", padx=(0, 6))
                else:
                    if opt_btn.winfo_manager():
                        opt_btn.pack_forget()
            except tk.TclError:
                pass

    def _db_validate_cfg(self, cfg):
        backend = cfg.get("backend", "sqlite")
        if backend == "sqlite":
            if not str(cfg.get("sqlite_path", "")).strip():
                return False, self.tr(
                    "Path SQLite wajib diisi.",
                    "SQLite path is required.")
        elif backend == "sqlserver":
            srv = cfg.get("sql_server", {})
            for k in ("driver", "server", "database"):
                if not str(srv.get(k, "")).strip():
                    return False, self.tr(
                        f"{k.capitalize()} SQL Server wajib diisi oleh user.",
                        f"SQL Server {k} must be filled by user.")
            is_win = str(srv.get("authentication", "sql")).lower() == "windows"
            if not is_win and not str(srv.get("username", "")).strip():
                return False, self.tr(
                    "Username SQL Server wajib diisi untuk SQL Server Authentication.",
                    "SQL Server username is required for SQL Server Authentication.")
        elif backend == "mysql":
            my = cfg.get("mysql", {})
            if (not str(my.get("host", "")).strip()
                    or not str(my.get("database", "")).strip()):
                return False, self.tr(
                    "Host & database MySQL wajib diisi.",
                    "MySQL host & database are required.")
        elif backend == "postgres":
            pg = cfg.get("postgres", {})
            if (not str(pg.get("host", "")).strip()
                    or not str(pg.get("database", "")).strip()):
                return False, self.tr(
                    "Host & database PostgreSQL wajib diisi.",
                    "PostgreSQL host & database are required.")
        return True, ""

    def _db_save(self, cfg):
        ok, msg = self._db_validate_cfg(cfg)
        if not ok:
            Toast(self, msg, "error")
            return
        backend = cfg.get("backend", "sqlite")
        self.settings["db_backend"] = backend
        for key in ("sqlite_path", "sql_server", "mysql", "postgres"):
            if key in cfg:
                self.settings[f"db_{key}"] = cfg[key]
        save_app_settings(self.settings)
        Toast(self, self.tr(
            "Konfigurasi database disimpan.\nRestart aplikasi agar berlaku.",
            "Database configuration saved.\nRestart to apply."),
            "info", 4000)

    def _db_check_connection(self, cfg):
        """Uji koneksi tanpa Toast. Return (bool, pesan)."""
        b = cfg.get("backend", "sqlite")
        if b == "sqlite":
            p = cfg.get("sqlite_path", "")
            if not p:
                return False, self.tr("Path SQLite kosong.",
                                      "SQLite path is empty.")
            try:
                c = sqlite3.connect(p, timeout=5)
                try:
                    c.execute("SELECT 1").fetchone()
                finally:
                    c.close()
                return True, self.tr(f"Koneksi SQLite berhasil:\n{p}",
                                     f"SQLite connection OK:\n{p}")
            except Exception as e:
                return False, f"{type(e).__name__}: {e}"

        if b == "sqlserver":
            try:
                import pyodbc
            except ImportError:
                return False, self.tr(
                    "pyodbc belum terinstall.\nJalankan: pip install pyodbc",
                    "pyodbc is not installed.\nRun: pip install pyodbc")
            srv = cfg.get("sql_server", {})
            try:
                to = int(srv.get("timeout", 30) or 30)
            except (TypeError, ValueError):
                to = 30

            auth_label = str(srv.get("authentication", "windows")).lower()
            trusted = auth_label in ("windows", "win", "trusted") or bool(
                srv.get("trusted_connection"))

            if not str(srv.get("database", "")).strip():
                return False, self.tr(
                    "Database SQL Server wajib diisi oleh user.",
                    "SQL Server database must be filled by user.")

            parts = [f"Connection Timeout={to}"]
            if trusted:
                parts.append("Trusted_Connection=yes")
            else:
                parts.append(f"UID={srv.get('username', '')}")
                parts.append(f"PWD={srv.get('password', '')}")

            enc_raw = str(srv.get("encrypt", "yes")).lower()
            if enc_raw in ("mandatory", "true", "1", "yes"):
                enc_val = "yes"
            elif enc_raw in ("optional", "false", "0", "no"):
                enc_val = "no"
            elif enc_raw == "strict":
                enc_val = "strict"
            else:
                enc_val = "yes"
            parts.append(f"Encrypt={enc_val}")
            parts.append(
                f"TrustServerCertificate={srv.get('trust_server_certificate', 'no')}")

            host_cert = str(srv.get("host_name_in_certificate", "") or "").strip()
            if host_cert:
                parts.append(f"HostNameInCertificate={host_cert}")

            add_params = str(srv.get("additional_parameters", "") or "").strip()
            if add_params:
                parts.append(add_params.rstrip(";"))

            cs = (f"DRIVER={{{srv.get('driver', 'ODBC Driver 18 for SQL Server')}}};"
                  f"SERVER={srv.get('server', '')};"
                  f"DATABASE={srv.get('database', '')};" + ";".join(parts))
            try:
                c = pyodbc.connect(cs, timeout=to)
                try:
                    c.cursor().execute("SELECT 1").fetchone()
                finally:
                    c.close()
                return True, self.tr(
                    f"Koneksi SQL Server berhasil:\n"
                    f"{srv.get('server')} / {srv.get('database')}",
                    f"SQL Server connection OK:\n"
                    f"{srv.get('server')} / {srv.get('database')}")
            except Exception as e:
                return False, f"{type(e).__name__}: {e}"

        if b == "mysql":
            try:
                import pymysql
            except ImportError:
                return False, self.tr(
                    "pymysql belum terinstall.\nJalankan: pip install pymysql",
                    "pymysql is not installed.\nRun: pip install pymysql")
            my = cfg.get("mysql", {})
            try:
                conn = pymysql.connect(
                    host=my.get("host", "localhost"),
                    port=int(my.get("port", 3306)),
                    user=my.get("username", ""),
                    password=my.get("password", ""),
                    database=my.get("database", ""),
                    connect_timeout=int(my.get("timeout", 30)),
                )
                try:
                    with conn.cursor() as cur:
                        cur.execute("SELECT 1")
                finally:
                    conn.close()
                return True, self.tr("Koneksi MySQL berhasil.",
                                     "MySQL connection OK.")
            except Exception as e:
                return False, f"{type(e).__name__}: {e}"

        if b == "postgres":
            try:
                import psycopg2
            except ImportError:
                return False, self.tr(
                    "psycopg2 belum terinstall.\nJalankan: pip install psycopg2-binary",
                    "psycopg2 is not installed.\nRun: pip install psycopg2-binary")
            pg = cfg.get("postgres", {})
            try:
                conn = psycopg2.connect(
                    host=pg.get("host", "localhost"),
                    port=int(pg.get("port", 5432)),
                    user=pg.get("username", ""),
                    password=pg.get("password", ""),
                    dbname=pg.get("database", ""),
                    connect_timeout=int(pg.get("timeout", 30)),
                )
                try:
                    with conn.cursor() as cur:
                        cur.execute("SELECT 1")
                finally:
                    conn.close()
                return True, self.tr("Koneksi PostgreSQL berhasil.",
                                     "PostgreSQL connection OK.")
            except Exception as e:
                return False, f"{type(e).__name__}: {e}"

        return False, f"Backend tidak dikenal: {b}"

    def _db_test_connection(self, cfg):
        ok, msg = self._db_check_connection(cfg)
        if ok:
            Toast(self, "✅ " + msg, "info", 4500)
        else:
            Toast(self, "❌ " + msg, "error", 7000)
        return ok

    def _db_connect(self, cfg):
        """Validasi, uji koneksi, terapkan ke self.database secara runtime,
        dan simpan konfigurasi (password dihormati sesuai Remember password).
        """
        ok, msg = self._db_validate_cfg(cfg)
        if not ok:
            Toast(self, msg, "error")
            return
        ok_conn, conn_msg = self._db_check_connection(cfg)
        if not ok_conn:
            Toast(self, "❌ " + conn_msg, "error", 7000)
            return

        backend = cfg.get("backend", "sqlite")
        runtime_settings = dict(self.settings)
        runtime_settings["db_backend"] = backend
        for key in ("sqlite_path", "sql_server", "mysql", "postgres"):
            if key in cfg:
                runtime_settings[f"db_{key}"] = cfg[key]

        disk_cfg = json.loads(json.dumps(cfg))
        if backend == "sqlserver":
            srv = disk_cfg.get("sql_server", {})
            if (not srv.get("trusted_connection")
                    and not srv.get("remember_password")):
                srv["password"] = ""
        disk_settings = dict(self.settings)
        disk_settings["db_backend"] = backend
        for key in ("sqlite_path", "sql_server", "mysql", "postgres"):
            if key in disk_cfg:
                disk_settings[f"db_{key}"] = disk_cfg[key]

        try:
            backend_cfg = get_backend_config(backend, runtime_settings)
            new_db = Database(backend=backend, config=backend_cfg)
            new_db.initialize()
        except Exception as e:
            Toast(self, f"❌ {type(e).__name__}: {e}", "error", 7000)
            return

        old_db = getattr(self, "database", None)
        self.database = new_db
        if old_db is not None and old_db is not new_db:
            try:
                old_db.close()
            except Exception:
                pass

        self.settings = disk_settings
        save_app_settings(self.settings)
        Toast(self, "✅ " + self.tr(
            f"Koneksi {backend} berhasil diterapkan.",
            f"{backend} connection applied successfully."),
            "info", 4500)

    def _scan_sql_servers(self, server_combo, base_values, button=None):
        """Pindai PC server SQL Server di jaringan LAN/WiFi yang sama
        memakai SQL Server Resolution Protocol (sql_server_discovery.py)
        dan isi dropdown 'Server name' dengan hasilnya. Pemindaian
        dijalankan di background thread supaya UI tidak freeze; hasil
        diterapkan ke widget lewat self.after() (wajib dari main thread
        Tkinter).
        """
        try:
            button_text_scanning = self.tr("Memindai...", "Scanning...")
            if button is not None:
                button.configure(state="disabled", text=button_text_scanning)
            server_combo.configure(state="disabled")
        except Exception:
            pass
        Toast(self, self.tr(
            "Memindai jaringan (LAN/WiFi) untuk SQL Server...",
            "Scanning network (LAN/WiFi) for SQL Server..."), "info", 2500)

        def worker():
            err = None
            try:
                found = sql_server_discovery.discover_sql_servers()
            except Exception as e:
                found = []
                err = f"{type(e).__name__}: {e}"
            self.after(0, lambda: self._apply_sql_scan_result(
                server_combo, base_values, button, found, err))

        threading.Thread(target=worker, daemon=True).start()

    def _apply_sql_scan_result(self, server_combo, base_values, button,
                                found, err):
        try:
            if button is not None:
                button.configure(state="normal", text=self.tr(
                    "🔍 Pindai Jaringan (LAN/WiFi)",
                    "🔍 Scan Network (LAN/WiFi)"))
            server_combo.configure(state="normal")
        except Exception:
            pass

        if err:
            Toast(self, self.tr(
                f"Pemindaian gagal: {err}", f"Scan failed: {err}"),
                "error", 6000)
            return

        if not found:
            Toast(self, self.tr(
                "Tidak ada SQL Server ditemukan di jaringan ini. Pastikan "
                "service 'SQL Server Browser' aktif dan firewall "
                "mengizinkan UDP 1434 masuk pada PC server (lihat "
                "komentar di sql_server_discovery.py).",
                "No SQL Server found on this network. Make sure the "
                "'SQL Server Browser' service is running and the firewall "
                "allows inbound UDP 1434 on the server PC (see the notes "
                "in sql_server_discovery.py)."), "error", 8000)
            return

        targets = [inst.connect_target for inst in found]
        merged = list(dict.fromkeys(targets + list(base_values)))
        try:
            server_combo.configure(values=merged)
            server_combo.set(targets[0])
        except Exception:
            pass

        names = ", ".join(inst.display_name for inst in found)
        Toast(self, self.tr(
            f"Ditemukan {len(found)} SQL Server: {names}",
            f"Found {len(found)} SQL Server(s): {names}"), "info", 6000)

    def _db_settings_card(self, parent):
        """Card konfigurasi database multi-backend.
        Warna & komponen diseragamkan dengan tema Settings.
        """
        card = ctk.CTkFrame(parent, fg_color=CARD_BG, border_width=1,
                            border_color=CARD_BORDER, corner_radius=12)
        card.pack(fill="x", pady=(0, 14), padx=2)

        # Header dengan accent bar (tanpa emoji acak)
        header = ctk.CTkFrame(card, fg_color="transparent")
        header.pack(fill="x", padx=22, pady=(16, 10))
        ctk.CTkFrame(header, width=4, height=18, corner_radius=2,
                     fg_color=("#2563eb", "#38bdf8")).pack(
            side="left", padx=(0, 10))
        ctk.CTkLabel(
            header,
            text=self.tr("Koneksi Database", "Database Connection"),
            font=ui_font(14, "bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left")
        ctk.CTkFrame(card, height=1, fg_color=CARD_BORDER).pack(
            fill="x", padx=22)

        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(fill="x", padx=22, pady=(14, 18))

        dbc = self._db_settings()

        # Palet seragam
        entry_bg = ("#ffffff", "#1e293b")
        entry_border = ("#cbd5e1", "#334155")
        ctrl_bg = ("#e2e8f0", "#334155")
        ctrl_btn = ("#cbd5e1", "#475569")
        ctrl_hover = ("#94a3b8", "#64748b")
        seg_bg = ("#e2e8f0", "#1e293b")
        seg_sel = ("#bfdbfe", "#2563eb")
        seg_sel_hover = ("#93c5fd", "#1d4ed8")

        # --- Local helpers agar self-contained ---
        def _entry(parent_, label, value, show=None, state="normal",
                   width=260, label_width=150):
            row = ctk.CTkFrame(parent_, fg_color="transparent")
            row.pack(fill="x", pady=4)
            ctk.CTkLabel(row, text=label, width=label_width, anchor="w",
                         text_color=TEXT_MUTED).pack(side="left")
            e = ctk.CTkEntry(
                row, width=width, height=30, corner_radius=7,
                fg_color=entry_bg, border_color=entry_border,
                text_color=TEXT_PRIMARY,
            )
            if show:
                e.configure(show=show)
            if value not in (None, ""):
                e.insert(0, str(value))
            if state != "normal":
                e.configure(state=state)
            e.pack(side="left", padx=(10, 0))
            return e

        def _option(parent_, label, values, value, command=None,
                    width=260, label_width=150, state="normal"):
            row = ctk.CTkFrame(parent_, fg_color="transparent")
            row.pack(fill="x", pady=4)
            ctk.CTkLabel(row, text=label, width=label_width, anchor="w",
                         text_color=TEXT_MUTED).pack(side="left")
            var = ctk.StringVar(
                value=value if value in values else (
                    values[0] if values else ""))
            kw = dict(
                values=values, variable=var, width=width, height=30,
                corner_radius=7, font=ui_font(11),
                fg_color=ctrl_bg, button_color=ctrl_btn,
                button_hover_color=ctrl_hover,
                text_color=TEXT_PRIMARY,
                dropdown_fg_color=CARD_BG,
                dropdown_hover_color=("#f1f5f9", "#334155"),
                dropdown_text_color=TEXT_PRIMARY,
            )
            if command is not None:
                kw["command"] = command
            if state != "normal":
                kw["state"] = state
            opt = ctk.CTkOptionMenu(row, **kw)
            opt.pack(side="left", padx=(10, 0))
            return var, opt

        def _combo(parent_, label, values, value,
                   width=260, label_width=150):
            row = ctk.CTkFrame(parent_, fg_color="transparent")
            row.pack(fill="x", pady=4)
            ctk.CTkLabel(row, text=label, width=label_width, anchor="w",
                         text_color=TEXT_MUTED).pack(side="left")
            cb = ctk.CTkComboBox(
                row, values=values or [""], width=width, height=30,
                corner_radius=7, font=ui_font(11),
                fg_color=entry_bg, border_color=entry_border,
                button_color=ctrl_btn, button_hover_color=ctrl_hover,
                text_color=TEXT_PRIMARY,
                dropdown_fg_color=CARD_BG,
                dropdown_hover_color=("#f1f5f9", "#334155"),
                dropdown_text_color=TEXT_PRIMARY,
            )
            if value:
                cb.set(str(value))
            cb.pack(side="left", padx=(10, 0))
            return cb

        def _check(parent_, text, var, state="normal"):
            cb = ctk.CTkCheckBox(
                parent_, text=text, variable=var, state=state,
                font=ui_font(11), text_color=TEXT_PRIMARY,
                fg_color=("#2563eb", "#2563eb"),
                hover_color=("#1d4ed8", "#1d4ed8"),
                border_color=("#94a3b8", "#64748b"),
            )
            cb.pack(side="left", padx=(10, 0))
            return cb

        # Backend selector
        br = ctk.CTkFrame(body, fg_color="transparent")
        br.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(br, text=self.tr("Backend:", "Backend:"), width=150,
                     anchor="w", text_color=TEXT_MUTED).pack(side="left")

        backend_labels = []
        for b in SUPPORTED_BACKENDS:
            available, _msg = is_backend_available(b)
            status = "✓" if available else "✗"
            backend_labels.append(f"{b} {status}")

        initial_label = next(
            (lbl for lbl in backend_labels
             if lbl.startswith(dbc["backend"] + " ")),
            backend_labels[0] if backend_labels else "sqlite ✗",
        )
        bv = ctk.StringVar(value=initial_label)

        backend_menu = ctk.CTkOptionMenu(
            br, values=backend_labels, variable=bv, width=200,
            height=30, corner_radius=7, font=ui_font(11),
            fg_color=ctrl_bg, button_color=ctrl_btn,
            button_hover_color=ctrl_hover,
            text_color=TEXT_PRIMARY,
            dropdown_fg_color=CARD_BG,
            dropdown_hover_color=("#f1f5f9", "#334155"),
            dropdown_text_color=TEXT_PRIMARY,
            command=self._on_backend_change,
        )
        backend_menu.pack(side="left", padx=(10, 0))

        fc = ctk.CTkFrame(body, fg_color="transparent")
        fc.pack(fill="x")
        form_frames = {}

        # ---------------- SQLite ----------------
        sf = ctk.CTkFrame(fc, fg_color="transparent")
        se = _entry(sf, self.tr("Path File SQLite:", "SQLite File Path:"),
                    dbc["sqlite_path"], width=360, label_width=160)
        form_frames["sqlite"] = sf

        # ---------------- SQL Server ----------------
        svf = ctk.CTkFrame(fc, fg_color="transparent")
        sc = dbc["sql_server"]

        sql_tab_names = [
            "Login",
            "Connection Properties",
            "Always Encrypted",
            "Additional Connection Parameters",
        ]
        sql_tab_bar = ctk.CTkSegmentedButton(
            svf, values=sql_tab_names,
            height=30, corner_radius=7, font=ui_font(11, "bold"),
            fg_color=seg_bg,
            selected_color=seg_sel,
            selected_hover_color=seg_sel_hover,
            unselected_color=seg_bg,
            unselected_hover_color=ctrl_btn,
            text_color=TEXT_PRIMARY,
        )
        sql_tab_bar.set("Login")
        sql_tab_bar.pack(anchor="w", pady=(4, 8))

        sql_box = ctk.CTkFrame(
            svf, fg_color=("#f8fafc", "#1e293b"),
            border_width=1, border_color=CARD_BORDER,
            corner_radius=10, width=600, height=410,
        )
        sql_box.pack(anchor="w", fill="none")
        sql_box.pack_propagate(False)

        tab_login = ctk.CTkFrame(sql_box, fg_color="transparent")
        tab_conn = ctk.CTkFrame(sql_box, fg_color="transparent")
        tab_enc = ctk.CTkFrame(sql_box, fg_color="transparent")
        tab_add = ctk.CTkFrame(sql_box, fg_color="transparent")

        sql_tabs_map = {
            "Login": tab_login,
            "Connection Properties": tab_conn,
            "Always Encrypted": tab_enc,
            "Additional Connection Parameters": tab_add,
        }

        def show_sql_tab(name):
            for tab_name, frame in sql_tabs_map.items():
                try:
                    if tab_name == name:
                        frame.pack(fill="both", expand=True, padx=14, pady=12)
                    else:
                        frame.pack_forget()
                except tk.TclError:
                    pass

        sql_tab_bar.configure(command=show_sql_tab)

        # --- Tab Login ---
        ctk.CTkLabel(tab_login, text=self.tr("Server", "Server"),
                     font=ui_font(12, "bold"),
                     text_color=TEXT_PRIMARY).pack(anchor="w", pady=(0, 2))

        st_row = ctk.CTkFrame(tab_login, fg_color="transparent")
        st_row.pack(fill="x", pady=3)
        ctk.CTkLabel(st_row, text=self.tr("Server type:", "Server type:"),
                     width=150, anchor="w",
                     text_color=TEXT_MUTED).pack(side="left")
        st_type = ctk.CTkOptionMenu(
            st_row, values=["Database Engine"], width=260, height=30,
            corner_radius=7, font=ui_font(11),
            fg_color=ctrl_bg, button_color=ctrl_btn,
            button_hover_color=ctrl_hover, text_color=TEXT_PRIMARY,
            state="disabled",
        )
        st_type.set("Database Engine")
        st_type.pack(side="left", padx=(10, 0))

        server_values_base = [sc.get("server", "SQLCONNECT"),
                               "localhost", "127.0.0.1"]
        server_cb = _combo(
            tab_login, self.tr("Server name:", "Server name:"),
            server_values_base,
            sc.get("server", "SQLCONNECT"), width=260, label_width=150,
        )

        # --- Driver tambahan (poin A.3): pindai SQL Server di jaringan ---
        # Memakai SQL Server Resolution Protocol ([MS-SQLR], UDP port
        # 1434) untuk menemukan PC server yang menjalankan SQL Server +
        # service SQL Server Browser, baik via LAN (kabel) maupun Wi-Fi
        # yang sama. Lihat sql_server_discovery.py untuk detail & syarat.
        scan_row = ctk.CTkFrame(tab_login, fg_color="transparent")
        scan_row.pack(fill="x", pady=(0, 6))
        ctk.CTkLabel(scan_row, text="", width=150).pack(side="left")
        scan_btn = ctk.CTkButton(
            scan_row, text=self.tr("🔍 Pindai Jaringan (LAN/WiFi)",
                                   "🔍 Scan Network (LAN/WiFi)"),
            width=220, height=28, corner_radius=7, font=ui_font(11),
            fg_color=ctrl_btn, hover_color=ctrl_hover,
            text_color=TEXT_PRIMARY,
        )
        scan_btn.configure(command=lambda: self._scan_sql_servers(
            server_cb, server_values_base, scan_btn))
        scan_btn.pack(side="left", padx=(10, 0))

        auth_values = ["Windows Authentication", "SQL Server Authentication"]
        init_auth = ("Windows Authentication"
                     if str(sc.get("authentication", "windows")).lower()
                     in ("windows", "win", "trusted")
                     or sc.get("trusted_connection")
                     else "SQL Server Authentication")
        auth_var, auth_menu = _option(
            tab_login, self.tr("Authentication:", "Authentication:"),
            auth_values, init_auth, width=260, label_width=150,
        )

        user_entry = _entry(
            tab_login, self.tr("User name:", "User name:"),
            sc.get("username", ""),
            state=("disabled" if init_auth == "Windows Authentication"
                   else "normal"),
            width=260, label_width=150,
        )
        pass_entry = _entry(
            tab_login, self.tr("Password:", "Password:"),
            sc.get("password", ""), show="•",
            state=("disabled" if init_auth == "Windows Authentication"
                   else "normal"),
            width=260, label_width=150,
        )

        rem_row = ctk.CTkFrame(tab_login, fg_color="transparent")
        rem_row.pack(fill="x", pady=(2, 6))
        ctk.CTkLabel(rem_row, text="", width=150).pack(side="left")
        remember_var = ctk.BooleanVar(
            value=bool(sc.get("remember_password", False)))
        remember_cb = _check(
            rem_row, self.tr("Remember password", "Remember password"),
            remember_var,
            state=("disabled" if init_auth == "Windows Authentication"
                   else "normal"),
        )

        ctk.CTkLabel(tab_login, text=self.tr("Connection Security",
                                             "Connection Security"),
                     font=ui_font(12, "bold"),
                     text_color=TEXT_PRIMARY).pack(anchor="w", pady=(8, 2))

        enc_labels = ["Optional", "Mandatory", "Strict"]
        enc_map = {"no": "Optional", "yes": "Mandatory", "strict": "Strict"}
        init_enc = enc_map.get(
            str(sc.get("encrypt", "yes")).lower(), "Mandatory")
        enc_var, enc_menu = _option(
            tab_login, self.tr("Encryption:", "Encryption:"),
            enc_labels, init_enc, width=260, label_width=150,
        )

        cert_row = ctk.CTkFrame(tab_login, fg_color="transparent")
        cert_row.pack(fill="x", pady=2)
        ctk.CTkLabel(cert_row, text="", width=150).pack(side="left")
        cert_var = ctk.BooleanVar(
            value=str(sc.get("trust_server_certificate", "no")).lower()
            in ("yes", "1", "true"))
        _check(cert_row, self.tr("Trust server certificate",
                                 "Trust server certificate"), cert_var)

        host_cert_entry = _entry(
            tab_login, self.tr("Host name in certificate:",
                               "Host name in certificate:"),
            sc.get("host_name_in_certificate", ""),
            width=260, label_width=150,
        )

        # --- Tab Connection Properties ---
        db_entry = _entry(
            tab_conn, self.tr("Database:", "Database:"),
            sc.get("database", ""), width=360, label_width=150,
        )
        # Dropdown (bukan isian bebas) berisi versi ODBC Driver for SQL
        # Server yang sah: 10, 11, 13, 17, 18 (lihat config.SQL_SERVER_
        # DRIVER_OPTIONS). Jika driver yang tersimpan di luar daftar itu
        # (konfigurasi lama/kustom), nilainya tetap ditambahkan di awal
        # dropdown agar tidak hilang, dan tetap bisa diketik ulang karena
        # _combo memakai CTkComboBox (editable).
        current_driver = sc.get("driver", SQL_SERVER_DRIVER_OPTIONS[-1])
        driver_options = list(SQL_SERVER_DRIVER_OPTIONS)
        if current_driver not in driver_options:
            driver_options.insert(0, current_driver)
        driver_entry = _combo(
            tab_conn, self.tr("Driver:", "Driver:"),
            driver_options, current_driver,
            width=360, label_width=150,
        )
        timeout_entry = _entry(
            tab_conn, self.tr("Timeout (detik):", "Timeout (s):"),
            sc.get("timeout", 30), width=120, label_width=150,
        )

        # --- Tab Always Encrypted ---
        ctk.CTkLabel(
            tab_enc,
            text=self.tr(
                "Pengaturan Always Encrypted belum tersedia pada konfigurasi "
                "backend saat ini (tidak ada key/column encryption di config.py).",
                "Always Encrypted settings are not available in the current "
                "backend configuration (no key/column encryption in config.py)."),
            text_color=TEXT_MUTED, wraplength=520, justify="left",
        ).pack(anchor="w", padx=6, pady=10)

        # --- Tab Additional Connection Parameters ---
        additional_entry = _entry(
            tab_add, self.tr("Additional parameters:", "Additional parameters:"),
            sc.get("additional_parameters", ""), width=380, label_width=150,
        )

        show_sql_tab("Login")

        srve = {
            "server": server_cb,
            "driver": driver_entry,
            "database": db_entry,
            "username": user_entry,
            "password": pass_entry,
            "timeout": timeout_entry,
            "host_cert": host_cert_entry,
            "additional": additional_entry,
        }

        def on_auth_change(choice):
            is_win = (choice == "Windows Authentication")
            st = "disabled" if is_win else "normal"
            try:
                user_entry.configure(state=st)
                pass_entry.configure(state=st)
                remember_cb.configure(state=st)
            except Exception:
                pass

        auth_menu.configure(command=on_auth_change)
        on_auth_change(init_auth)

        ov = {
            "auth": auth_var,
            "encrypt": enc_var,
            "cert": cert_var,
            "remember": remember_var,
            "on_auth_change": on_auth_change,
        }
        form_frames["sqlserver"] = svf

        # ---------------- MySQL ----------------
        mf = ctk.CTkFrame(fc, fg_color="transparent")
        mc = dbc.get("mysql", MYSQL_CONFIG)
        mrve = {
            "host": _entry(mf, "Host:", mc.get("host", "localhost"),
                           width=360, label_width=160),
            "port": _entry(mf, "Port:", mc.get("port", 3306),
                           width=360, label_width=160),
            "database": _entry(mf, "Database:", mc.get("database", ""),
                               width=360, label_width=160),
            "username": _entry(mf, "Username:", mc.get("username", ""),
                               width=360, label_width=160),
            "password": _entry(mf, "Password:", mc.get("password", ""),
                               show="•", width=360, label_width=160),
            "timeout": _entry(mf, "Timeout (detik):", mc.get("timeout", 30),
                              width=360, label_width=160),
        }
        form_frames["mysql"] = mf

        # ---------------- PostgreSQL ----------------
        pf = ctk.CTkFrame(fc, fg_color="transparent")
        pc = dbc.get("postgres", POSTGRES_CONFIG)
        prve = {
            "host": _entry(pf, "Host:", pc.get("host", "localhost"),
                           width=360, label_width=160),
            "port": _entry(pf, "Port:", pc.get("port", 5432),
                           width=360, label_width=160),
            "database": _entry(pf, "Database:", pc.get("database", ""),
                               width=360, label_width=160),
            "username": _entry(pf, "Username:", pc.get("username", ""),
                               width=360, label_width=160),
            "password": _entry(pf, "Password:", pc.get("password", ""),
                               show="•", width=360, label_width=160),
            "timeout": _entry(pf, "Timeout (detik):", pc.get("timeout", 30),
                              width=360, label_width=160),
        }
        form_frames["postgres"] = pf

        self._db_fc = fc
        self._db_form_frames = form_frames

        ctk.CTkLabel(body, text="⚠ " + self.tr(
            "Klik Connect untuk menguji & menerapkan koneksi sekarang, "
            "atau Simpan Database untuk menyimpan konfigurasi (berlaku setelah restart).",
            "Click Connect to test & apply now, "
            "or Save Database to persist config (takes effect after restart)."),
            text_color="#ea580c", font=ui_font(11),
            justify="left").pack(anchor="w", pady=(12, 6))

        def collect(for_save=False):
            backend = bv.get().split()[0]
            result = {"backend": backend}
            if backend == "sqlite":
                result["sqlite_path"] = se.get().strip()
            elif backend == "sqlserver":
                try:
                    tv = int(srve["timeout"].get().strip() or "30")
                except ValueError:
                    tv = 30
                auth_label = ov["auth"].get()
                is_win = (auth_label == "Windows Authentication")
                enc_label = ov["encrypt"].get()
                enc_value = {"Mandatory": "yes",
                             "Optional": "no",
                             "Strict": "strict"}.get(enc_label, "yes")
                pwd = srve["password"].get()
                remember = bool(ov["remember"].get()) if not is_win else False
                if for_save and not is_win and not remember:
                    pwd = ""
                result["sql_server"] = {
                    "driver": srve["driver"].get().strip(),
                    "server": srve["server"].get().strip(),
                    "database": srve["database"].get().strip(),
                    "authentication": "windows" if is_win else "sql",
                    "trusted_connection": is_win,
                    "username": ("" if is_win else srve["username"].get().strip()),
                    "password": ("" if is_win else pwd),
                    "remember_password": remember,
                    "encrypt": enc_value,
                    "trust_server_certificate": "yes" if ov["cert"].get() else "no",
                    "host_name_in_certificate": srve["host_cert"].get().strip(),
                    "additional_parameters": srve["additional"].get().strip(),
                    "timeout": tv,
                }
            elif backend == "mysql":
                try:
                    tv = int(mrve["timeout"].get().strip() or "30")
                    port = int(mrve["port"].get().strip() or "3306")
                except ValueError:
                    tv, port = 30, 3306
                result["mysql"] = {
                    "host": mrve["host"].get().strip(),
                    "port": port,
                    "database": mrve["database"].get().strip(),
                    "username": mrve["username"].get().strip(),
                    "password": mrve["password"].get(),
                    "timeout": tv,
                }
            elif backend == "postgres":
                try:
                    tv = int(prve["timeout"].get().strip() or "30")
                    port = int(prve["port"].get().strip() or "5432")
                except ValueError:
                    tv, port = 30, 5432
                result["postgres"] = {
                    "host": prve["host"].get().strip(),
                    "port": port,
                    "database": prve["database"].get().strip(),
                    "username": prve["username"].get().strip(),
                    "password": prve["password"].get(),
                    "timeout": tv,
                }
            return result

        act = ctk.CTkFrame(body, fg_color="transparent")
        act.pack(fill="x", pady=(4, 0))

        ctk.CTkButton(
            act,
            text="🔗 " + self.tr("Connect", "Connect"),
            width=130, height=32, corner_radius=7,
            fg_color=("#2563eb", "#2563eb"),
            hover_color=("#1d4ed8", "#1d4ed8"),
            text_color="#ffffff", font=ui_font(11, "bold"),
            command=lambda: self._db_connect(collect(False)),
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            act,
            text="🔌 " + self.tr("Test Koneksi", "Test Connection"),
            width=170, height=32, corner_radius=7,
            fg_color=("#ffffff", "#1e293b"),
            border_width=1, border_color=entry_border,
            text_color=TEXT_PRIMARY,
            hover_color=("#f1f5f9", "#334155"),
            font=ui_font(11),
            command=lambda: self._db_test_connection(collect(False)),
        ).pack(side="left", padx=(0, 6))

        opt_state = {"open": False}

        def toggle_options():
            if opt_state["open"]:
                sql_tab_bar.set("Login")
                show_sql_tab("Login")
                opt_btn.configure(text="Options <<")
            else:
                sql_tab_bar.set("Additional Connection Parameters")
                show_sql_tab("Additional Connection Parameters")
                opt_btn.configure(text="Options >>")
            opt_state["open"] = not opt_state["open"]

        opt_btn = ctk.CTkButton(
            act, text="Options <<", width=110, height=32, corner_radius=7,
            fg_color=("#ffffff", "#1e293b"),
            border_width=1, border_color=entry_border,
            text_color=TEXT_PRIMARY,
            hover_color=("#f1f5f9", "#334155"),
            font=ui_font(11),
            command=toggle_options,
        )
        self._db_sql_opt_btn = opt_btn

        simpan_btn = ctk.CTkButton(
            act,
            text="💾 " + self.tr("Simpan Database", "Save Database"),
            width=180, height=32, corner_radius=7,
            fg_color=("#059669", "#059669"),
            hover_color=("#047857", "#047857"),
            text_color="#ffffff", font=ui_font(11, "bold"),
            command=lambda: self._db_save(collect(True)),
        )
        simpan_btn.pack(side="left", padx=(0, 6))
        self._db_simpan_btn = simpan_btn

        ctx = {"bv": bv, "se": se, "srve": srve, "ov": ov,
               "sf": sf, "svf": svf, "mrve": mrve, "mf": mf,
               "prve": prve, "pf": pf, "fc": fc, "form_frames": form_frames}
        ctk.CTkButton(
            act, text=self.tr("Reset", "Reset"), width=100, height=32,
            corner_radius=7,
            fg_color="transparent", border_width=1,
            border_color=("#fca5a5", "#7f1d1d"),
            text_color=("#dc2626", "#f87171"),
            hover_color=("#fef2f2", "#450a0a"),
            font=ui_font(11),
            command=lambda: self._db_reset(ctx),
        ).pack(side="right")

        self._on_backend_change(initial_label, fc, form_frames)

        return card
    
    def show_settings(self):
        self.clear_main_area()
        self._set_page_location("Settings")

        head = ctk.CTkFrame(self.main_area, fg_color="transparent")
        head.pack(fill="x", padx=24, pady=(18, 10))
        ctk.CTkLabel(
            head,
            text=self.tr("Pengaturan Aplikasi", "Application Settings"),
            font=ui_font(22, "bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w")
        ctk.CTkLabel(
            head,
            text=self.tr(
                "Kelola preferensi tampilan, keamanan, notifikasi, "
                "perangkat, dan integrasi.",
                "Manage display, security, notification, device, "
                "and integration preferences."),
            font=ui_font(11),
            text_color=TEXT_MUTED,
        ).pack(anchor="w", pady=(2, 0))

        tabs = {
            "display": self.tr("Tampilan", "Display"),
            "security": self.tr("Keamanan", "Security"),
            "notif": self.tr("Notifikasi", "Notifications"),
            "device": self.tr("Perangkat", "Device"),
            "integr": self.tr("Integrasi", "Integration"),
        }
        self._settings_tabs = tabs
        self._settings_active_tab = "display"

        self._settings_tab_bar = self._segmented(
            self.main_area,
            values=list(tabs.values()),
            command=self._on_settings_tab_change,
        )
        self._settings_tab_bar.set(tabs["display"])
        self._settings_tab_bar.pack(anchor="w", padx=24, pady=(0, 14))

        self._settings_tab_host = ctk.CTkFrame(
            self.main_area, fg_color="transparent",
        )
        self._settings_tab_host.pack(
            fill="both", expand=True, padx=24, pady=(0, 24),
        )
        self._render_settings_tab("display")

    def _on_settings_tab_change(self, selected_label):
        for key, label in getattr(self, "_settings_tabs", {}).items():
            if label == selected_label:
                self._settings_active_tab = key
                self._render_settings_tab(key)
                return

    def _render_settings_tab(self, key):
        host = getattr(self, "_settings_tab_host", None)
        if host is None:
            return
        for w in host.winfo_children():
            w.destroy()
        builder = {
            "display": self._build_tab_display,
            "security": self._build_tab_security,
            "notif": self._build_tab_notifications,
            "device": self._build_tab_device,
            "integr": self._build_tab_integration,
        }.get(key)
        if builder:
            builder(host)
    
    def _build_tab_display(self, parent):
        scroll = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        scroll.pack(fill="both", expand=True)

        card = self._settings_card(scroll, self.tr("Tampilan", "Appearance"))
        rows = [
            (self.tr("Mode Aplikasi", "App Mode"),
             ["Light", "Dark"], self._change_appearance,
             self.settings.get("appearance", APPEARANCE_MODE)),
            (self.tr("Tema Warna", "Color Theme"),
             ["blue", "green", "dark-blue"], self._change_theme,
             self.settings.get("theme", COLOR_THEME)),
            (self.tr("Bahasa", "Language"),
             ["Indonesia", "English"], self.change_language,
             self.language),
        ]
        for i, (label, values, cmd, current) in enumerate(rows):
            ctk.CTkLabel(card, text=label, width=180, anchor="w",
                         text_color=TEXT_PRIMARY).grid(
                row=i, column=0, sticky="w", pady=8)
            seg = self._segmented(card, values=values, command=cmd)
            seg.set(current)
            seg.grid(row=i, column=1, sticky="w", pady=8, padx=(10, 0))

        acc = self._settings_card(
            scroll, self.tr("Aksesibilitas", "Accessibility"))
        ctk.CTkLabel(acc, text=self.tr("Ukuran Teks", "Text Size"),
                     width=180, anchor="w", text_color=TEXT_PRIMARY).grid(
            row=0, column=0, sticky="w", pady=8)
        fs = ctk.CTkSlider(
            acc, from_=0.85, to=1.3, number_of_steps=9,
            button_color=ACCENT,
            progress_color=ACCENT,
            fg_color=("#e2e8f0", "#334155"),
            command=lambda v: self._set_font_scale(round(v, 2)),
        )
        fs.set(self.settings.get("font_scale", 1.0))
        fs.grid(row=0, column=1, sticky="w", pady=8, padx=(10, 0))

        hv = ctk.BooleanVar(value=self.settings.get("high_contrast", False))
        cb = self._style_checkbox(ctk.CTkCheckBox(
            acc, text=self.tr("Kontras Tinggi", "High Contrast"),
            variable=hv,
            command=lambda: self._set_setting("high_contrast", hv.get()),
        ))
        cb.grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 6))
        ctk.CTkLabel(
            acc,
            text=self.tr(
                "Perubahan teks/kontras berlaku setelah aplikasi dimuat ulang.",
                "Text/contrast changes apply after the app reloads."),
            text_color=TEXT_MUTED, font=ui_font(11),
        ).grid(row=2, column=0, columnspan=2, sticky="w")

        sc = self._settings_card(
            scroll, self.tr("Shortcut Keyboard", "Keyboard Shortcuts"))
        for i, (k, d) in enumerate([
            ("Ctrl + N", self.tr("Dokumen / record baru", "New document")),
            ("Ctrl + S", self.tr("Simpan", "Save")),
            ("F2", self.tr("Cari", "Find")),
            ("Esc", self.tr("Kembali ke Overview", "Back to Overview")),
        ]):
            ctk.CTkLabel(sc, text=k, width=180, anchor="w",
                         font=ui_font(12, "bold"),
                         text_color=TEXT_PRIMARY).grid(
                row=i, column=0, sticky="w", pady=4)
            ctk.CTkLabel(sc, text=d, text_color=TEXT_MUTED,
                         anchor="w").grid(row=i, column=1, sticky="w",
                                          pady=4, padx=(10, 0))

    def _set_setting(self, k, v):
        self.settings[k] = v
        save_app_settings(self.settings)

    def _set_font_scale(self, v):
        self._set_setting("font_scale", v)

    def _build_tab_security(self, parent):
        scroll = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        scroll.pack(fill="both", expand=True)
        card = self._settings_card(scroll,
                                   self.tr("🔐 Akun", "🔐 Account"))
        ctk.CTkButton(card,
                      text=self.tr("Ubah Password", "Change Password"),
                      command=lambda: self.open_page("Profile")
                      ).grid(row=0, column=0, sticky="w", pady=6)
        pv = ctk.BooleanVar(value=self.settings.get("pin_enabled", False))
        ctk.CTkCheckBox(card,
                        text=self.tr(
                            "Aktifkan PIN kedua saat login (2FA sederhana)",
                            "Require a second PIN at login (simple 2FA)"),
                        variable=pv,
                        command=lambda: self._toggle_pin(pv)
                        ).grid(row=1, column=0, sticky="w", pady=(10, 0))
        lc = self._settings_card(scroll,
                                 self.tr("🔒 Kunci Otomatis", "🔒 Auto-Lock"))
        ctk.CTkLabel(lc,
                     text=self.tr(
                         "Kunci setelah tidak aktif (menit, 0=nonaktif)",
                         "Lock after idle (minutes, 0=off)")
                     ).grid(row=0, column=0, sticky="w")
        le = ctk.CTkEntry(lc, width=80)
        le.insert(0, str(self.settings.get("auto_lock_minutes", 0)))
        le.grid(row=0, column=1, padx=(10, 0))
        ctk.CTkButton(lc, text=self.tr("Terapkan", "Apply"), width=90,
                      command=lambda: self._apply_auto_lock(le.get())
                      ).grid(row=0, column=2, padx=(10, 0))
    
    def _toggle_pin(self, var):
        if not var.get():
            self._set_setting("pin_enabled", False)
            return
        pin = simpledialog.askstring(
            "PIN", self.tr("Buat PIN 4-6 digit:", "Set a 4-6 digit PIN:"),
            show="•", parent=self)
        if not pin or not pin.isdigit() or not (4 <= len(pin) <= 6):
            var.set(False)
            Toast(self, self.tr("PIN tidak valid.", "Invalid PIN."), "error")
            return
        uid = self._current_user_id()
        if not uid:
            var.set(False)
            Toast(self, self.tr(
                "Sesi tidak valid. Silakan login ulang.",
                "Invalid session. Please log in again."),
                "error", 4000)
            return
        try:
            self.database.execute(
                "UPDATE users SET pin_hash=? WHERE id=?",
                (hash_password(pin), uid))
        except sqlite3.Error as exc:
            var.set(False)
            Toast(self, f"{self.tr('Gagal menyimpan PIN', 'Failed to save PIN')}: {exc}",
                  "error", 4000)
            return
        self._set_setting("pin_enabled", True)
        Toast(self, self.tr("PIN berhasil diaktifkan.", "PIN enabled."), "info")

    def _apply_auto_lock(self, ms):
        try:
            m = max(0, int(ms))
        except ValueError:
            Toast(self, self.tr("Angka tidak valid.", "Invalid number."),
                  "error")
            return
        self._set_setting("auto_lock_minutes", m)
        self._schedule_auto_lock()

    def _schedule_auto_lock(self):
        if getattr(self, "_lock_job", None):
            self.after_cancel(self._lock_job)
            self._lock_job = None
        m = self.settings.get("auto_lock_minutes", 0)
        if m:
            self._lock_job = self.after(m * 60_000, self._show_lock_screen)

    def _show_lock_screen(self):
        ov = ctk.CTkFrame(self, fg_color="#0f172a")
        ov.place(relx=0, rely=0, relwidth=1, relheight=1)
        ctk.CTkLabel(ov, text=self.tr("🔒 Terkunci", "🔒 Locked"),
                     font=ui_font(22, "bold"),
                     text_color="white").pack(pady=(220, 10))
        pw = ctk.CTkEntry(ov, show="•", width=260)
        pw.pack()

        def unlock():
            u = getattr(self, "current_user", {}) or {}
            if self.database.authenticate_user(u.get("username", ""),
                                               pw.get()):
                ov.destroy()
                self._schedule_auto_lock()
            else:
                pw.delete(0, "end")
        ctk.CTkButton(ov, text=self.tr("Buka", "Unlock"),
                      command=unlock).pack(pady=12)
        pw.bind("<Return>", lambda _e: unlock())

    def _build_tab_notifications(self, parent):
        card = self._settings_card(parent,
                                   self.tr("🔔 Notifikasi", "🔔 Notifications"))
        tv = ctk.BooleanVar(value=self.settings.get("notif_toast", True))
        ctk.CTkCheckBox(card,
                        text=self.tr("Tampilkan toast notifikasi",
                                     "Show toast notifications"),
                        variable=tv,
                        command=lambda: self._set_setting("notif_toast",
                                                          tv.get())
                        ).grid(row=0, column=0, sticky="w", pady=6)
        sv = ctk.BooleanVar(value=self.settings.get("notif_sound", False))
        ctk.CTkCheckBox(
            card,
            text=self.tr(
                "Bunyi notifikasi (butuh file suara, belum aktif)",
                "Notification sound (needs audio file, not wired yet)"),
            variable=sv,
            command=lambda: self._set_setting("notif_sound", sv.get())
        ).grid(row=1, column=0, sticky="w")
        ctk.CTkLabel(card, text=self.tr(
            "Alur persetujuan & jadwal otomatis (mis. reminder jatuh tempo) "
            "memerlukan tabel/approval flow baru — belum ada di skema saat ini.",
            "Approval workflows & scheduled automation (e.g. due-date reminders) "
            "need a new schema/approval table — not present yet."),
            text_color=TEXT_MUTED, wraplength=700, justify="left"
        ).grid(row=2, column=0, sticky="w", pady=(10, 0))

    def _build_tab_device(self, parent):
        scroll = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        scroll.pack(fill="both", expand=True)
        self._db_settings_card(scroll)
        card = self._settings_card(scroll,
                                   self.tr("💾 Penyimpanan", "💾 Storage"))

        try:
            db_path = getattr(self.database, "path", None)
            if db_path and Path(db_path).exists():
                sm = Path(db_path).stat().st_size / 1_048_576
            else:
                sm = 0
        except Exception:
            sm = 0
            
        ctk.CTkLabel(card, text=self.tr(f"Ukuran database: {sm:.2f} MB",
                                        f"Database size: {sm:.2f} MB")
                     ).pack(anchor="w")

    def _build_tab_integration(self, parent):
        card = self._settings_card(parent,
                                   self.tr("🧩 Pengembang", "🧩 Developer"))
        dv = ctk.BooleanVar(value=self.settings.get("dev_mode", False))
        ctk.CTkCheckBox(card,
                        text=self.tr("Mode Pengembang (tampilkan log mentah)",
                                     "Developer Mode (show raw logs)"),
                        variable=dv,
                        command=lambda: self._set_setting("dev_mode", dv.get())
                        ).grid(row=0, column=0, sticky="w")
        uc = self._settings_card(parent,
                                 self.tr("⬆️ Pembaruan", "⬆️ Updates"))
        ctk.CTkLabel(uc, text=f"{APP_TITLE} • v{APP_VERSION}"
                     ).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(uc, text=self.tr("Cek Pembaruan", "Check for Updates"),
                      command=lambda: Toast(
                          self, self.tr(
                              "Belum ada server update terkonfigurasi.",
                              "No update server configured yet."), "info")
                      ).grid(row=1, column=0, sticky="w", pady=(8, 0))
        ctk.CTkLabel(uc, text=self.tr(
            "Plugin/add-on & koneksi ke layanan lain belum ada mekanismenya di "
            "arsitektur ini (single-process desktop, tanpa plugin loader).",
            "Plugins/add-ons and external integrations have no loader in this "
            "architecture yet (single-process desktop app)."),
            text_color=TEXT_MUTED, wraplength=700, justify="left"
        ).grid(row=2, column=0, sticky="w", pady=(10, 0))

    def show_help(self):
        self.clear_main_area()
        self._set_page_location("Help")
        header = ctk.CTkFrame(self.main_area, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(20, 6))
        ctk.CTkLabel(header, text=self.tr("Panduan Penggunaan", "User Guide"),
                     font=ui_font(24, "bold"),
                     text_color=TEXT_PRIMARY).pack(side="left")
        ctk.CTkLabel(header, text=f"GSP ERP v{APP_VERSION}",
                     text_color=TEXT_MUTED).pack(side="right")
        intro = ctk.CTkFrame(self.main_area, fg_color=CARD_BG, border_width=1,
                             border_color=CARD_BORDER, corner_radius=12)
        intro.pack(fill="x", padx=24, pady=(0, 10))
        ctk.CTkLabel(intro, text=self.tr(
            "PT. Global Sejahtera Polymer — Enterprise Resource Planning\n"
            "Sistem terintegrasi untuk mengelola master data, transaksi, "
            "persediaan, produksi, laporan, dan akuntansi.\n"
            "Gunakan panduan ini sebagai referensi singkat setiap menu.",
            "PT. Global Sejahtera Polymer — Enterprise Resource Planning\n"
            "Integrated system to manage master data, transactions, "
            "inventory, production, reports, and accounting.\n"
            "Use this guide as a quick reference for each menu."),
            justify="left", text_color=TEXT_MUTED, wraplength=1000
        ).pack(anchor="w", padx=20, pady=14)
        scroll = ctk.CTkScrollableFrame(self.main_area, fg_color="transparent",
                                        scrollbar_button_color="#cbd5e1")
        scroll.pack(fill="both", expand=True, padx=24, pady=(0, 24))
        sections = [
            (self.tr("🚀 Memulai", "🚀 Getting Started"), [
                (self.tr("Login", "Login"), self.tr(
                    "Masukkan username dan password lalu klik Masuk. "
                    "Akun default: admin / admin123.",
                    "Enter your username and password, then click Login. "
                    "Default account: admin / admin123.")),
                (self.tr("Navigasi", "Navigation"), self.tr(
                    "Sidebar kiri berisi grup menu. Topnav menampilkan lokasi "
                    "halaman + quick actions.",
                    "The left sidebar contains menu groups. The topnav shows "
                    "page location + quick actions.")),
                (self.tr("Topnavbar", "Top Navbar"), self.tr(
                    "Fitur topnav: breadcrumb halaman, quick search menu, "
                    "language toggle (ID/EN), theme toggle (Light/Dark), "
                    "notification badge (overdue), user chip.",
                    "Topnav features: page breadcrumb, menu quick search, "
                    "language toggle (ID/EN), theme toggle (Light/Dark), "
                    "notification badge (overdue), user chip.")),
                (self.tr("Shortcut", "Shortcuts"), self.tr(
                    "Ctrl+N: baru | Ctrl+Shift+N: baru | Ctrl+S/F9: simpan | "
                    "Ctrl+F/F2: cari | Ctrl+P: cetak | F4: posting | "
                    "F5: refresh | Esc: Overview.",
                    "Ctrl+N: new | Ctrl+Shift+N: new | Ctrl+S/F9: save | "
                    "Ctrl+F/F2: find | Ctrl+P: print | F4: post | "
                    "F5: refresh | Esc: Overview.")),
            ]),
            (self.tr("🛒 Transaksi", "🛒 Transactions"), [
                (self.tr("Kelola PO", "PO Management"), self.tr(
                    "Menu PO Management menampilkan semua PO. Pilih lalu klik "
                    "Open/Close. Close mencegah PO menerima barang lanjutan.",
                    "PO Management shows all POs. Select then click Open/Close. "
                    "Close prevents further goods receipt.")),
                (self.tr("Alur", "Flow"), self.tr(
                    "PO → GRN → PI → Payment. SO → DO → SI → Receipt. "
                    "Atau pakai Direct Purchase/Direct Sales.",
                    "PO → GRN → PI → Payment. SO → DO → SI → Receipt. "
                    "Or use Direct Purchase/Direct Sales.")),
                (self.tr("Posting", "Posting"), self.tr(
                    "Draft bisa diedit & dihapus. Setelah Post, dokumen terkunci "
                    "dan jurnal otomatis terbentuk.",
                    "Drafts can be edited & deleted. After Post, documents are "
                    "locked and journals are posted.")),
            ]),
            (self.tr("🔐 Keamanan & Pengaturan", "🔐 Security & Settings"), [
                (self.tr("Koneksi Database", "Database Connection"), self.tr(
                    "Pengaturan → Perangkat → Koneksi Database. Pilih backend, "
                    "isi credential, klik Connect untuk menerapkan sekarang "
                    "atau Simpan Database untuk restart.",
                    "Settings → Device → Database Connection. Choose backend, "
                    "fill credentials, click Connect to apply now or Save "
                    "Database for restart.")),
                (self.tr("Ubah Password", "Change Password"), self.tr(
                    "Profile → Ubah Password. Password baru minimal 6 karakter.",
                    "Profile → Change Password. New password min 6 chars.")),
                (self.tr("Logout", "Logout"), self.tr(
                    "Tombol Logout di sidebar menghapus sesi dan kembali ke login.",
                    "Logout button clears session and returns to login.")),
            ]),
        ]
        for title, items in sections:
            self._help_section(scroll, title, items)
        ctk.CTkLabel(scroll, text=self.tr(
            "Untuk bantuan lebih lanjut, hubungi tim IT internal.",
            "For further assistance, contact the internal IT team."),
            font=ui_font(11), text_color=TEXT_MUTED
        ).pack(anchor="w", pady=(8, 20), padx=6)

    def _help_section(self, parent, title, items):
        card = ctk.CTkFrame(parent, fg_color=CARD_BG, border_width=1,
                            border_color=CARD_BORDER, corner_radius=12)
        card.pack(fill="x", pady=(0, 10), padx=6)
        ctk.CTkLabel(card, text=title, font=ui_font(15, "bold"),
                     text_color=TEXT_PRIMARY).pack(anchor="w", padx=20,
                                                    pady=(16, 6))
        for label, desc in items:
            item_frame = ctk.CTkFrame(card, fg_color="transparent")
            item_frame.pack(fill="x", padx=20, pady=(0, 10))
            ctk.CTkLabel(item_frame, text=f"• {label}",
                         font=ui_font(12, "bold"),
                         text_color=TEXT_PRIMARY, anchor="w").pack(anchor="w")
            ctk.CTkLabel(item_frame, text=desc, text_color=TEXT_MUTED,
                         justify="left", wraplength=980,
                         anchor="w").pack(anchor="w", pady=(2, 0))

    def create_status_bar(self):
        bar = ctk.CTkFrame(self, height=26, corner_radius=0,
                           fg_color=STATUS_BG)
        bar.grid(row=2, column=0, columnspan=2, sticky="ew")
        bar.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(bar, text=STATUS_INFO, text_color=STATUS_TEXT,
                     font=ui_font(10), anchor="w").grid(
            row=0, column=0, sticky="w", padx=12, pady=2)
        self.clock_label = ctk.CTkLabel(bar, text="",
                                        text_color=STATUS_CLOCK_TEXT,
                                        font=ui_font(10, "bold"),
                                        anchor="e")
        self.clock_label.grid(row=0, column=2, sticky="e", padx=12, pady=2)

    def update_clock(self):
        try:
            if not self.winfo_exists():
                return
            now = datetime.datetime.now()
            ds = _format_date_locale(now, self.language)
            ts = now.strftime("%H:%M:%S")
            self.clock_label.configure(text=f"{ds}  •  {ts}")
            self.after(1000, self.update_clock)
        except Exception:
            pass
        
def main():
    try:
        while True:
            login = LoginWindow()
            login.mainloop()
            if not getattr(login, "authenticated", False) or not getattr(
                    login, "current_user", None):
                return
            app = ModernERPApp(current_user=dict(login.current_user))
            app.mainloop()
            if not getattr(app, "logout_requested", False):
                return
    except DatabaseConfigurationError as exc:
        print(f"[ERROR] Konfigurasi database tidak valid: {exc}")
        raise SystemExit(1)

if __name__ == "__main__":
    main()