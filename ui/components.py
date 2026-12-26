"""Reusable GSP ERP UI components.

Semua widget memakai `ui_font()` dan glyph monokrom dari `ICON` supaya
tipografi & ikon konsisten. Warna mengikuti mode Light/Dark dari config.
"""

import tkinter as tk
from tkinter import ttk

import customtkinter as ctk

from config import (
    CARD_BG,
    CARD_BORDER,
    FONT_SCALE_DEFAULT,
    TEXT_MUTED,
    TEXT_PRIMARY,
)

# ============================================================
# Tipografi — skala terpusat
# ============================================================
FONT_FAMILY = "Segoe UI"
_SCALE = {
    "display": 28,
    "h1": 24,
    "h2": 18,
    "h3": 15,
    "body": 13,
    "small": 12,
    "caption": 11,
    "micro": 10,
    "kpi": 26,
}
_FONT_SCALE = float(FONT_SCALE_DEFAULT)


def set_font_scale(scale):
    global _FONT_SCALE
    try:
        value = float(scale)
    except (TypeError, ValueError):
        raise ValueError("font_scale harus berupa angka positif.")
    if value <= 0:
        raise ValueError("font_scale harus berupa angka positif.")
    _FONT_SCALE = value


def ui_font(size="body", weight="normal"):
    """Font tuple. `size` boleh berupa kunci skala atau angka eksplisit."""
    px = _SCALE.get(size, _SCALE["body"]) if isinstance(size, str) else int(size)
    return (FONT_FAMILY, max(1, round(px * _FONT_SCALE)), weight)


# ============================================================
# Ikon — glyph BMP monokrom (bukan emoji)
# ============================================================
# U+FE0E = VS-15 (text presentation) memaksa render sebagai glyph teks
# agar Windows tidak substitusi ke emoji yang lebih besar/berwarna.
ICON = {
    # navigasi utama
    "home":        "\u2302",           # ⌂
    "master":      "\u25A4",           # ▤
    "transaction": "\u21C4",           # ⇄
    "report":      "\u25EB",           # ◫
    "ledger":      "\u25A3",           # ▣
    "profile":     "\u25CB",           # ○
    "settings":    "\u2699\uFE0E",     # ⚙︎
    "help":        "?",
    "logout":      "\u23FB",           # ⏻
    # KPI
    "package":     "\u25A3",           # ▣
    "people":      "\u25C9",           # ◉
    "document":    "\u25A4",           # ▤
    "warehouse":   "\u25A5",           # ▥
    "receivable":  "\u2295",           # ⊕
    "payable":     "\u2296",           # ⊖
    "overdue":     "\u25F7",           # ◷
    "total":       "\u2211",           # ∑
    # chrome
    "chevron_r":   "\u25B8",           # ▸
    "chevron_d":   "\u25BE",           # ▾
    "alert":       "\u26A0\uFE0E",     # ⚠︎
    "clock":       "\u25F7",           # ◷
    "chart":       "\u25EB",           # ◫
    "briefcase":   "\u25E7",           # ◧
    "diamond":     "\u25C8",           # ◈
    "dot":         "\u25CF",           # ●
    "arrow_r":     "\u2192",           # →
}


def is_dark() -> bool:
    return ctk.get_appearance_mode() == "Dark"


def zebra_color() -> str:
    return "#243247" if is_dark() else "#f8fafc"


def _tint(hex_color: str, amount: float = 0.15) -> str:
    """Campur `hex_color` dengan putih (light) atau bg kartu (dark).
    `amount` = fraksi warna aksen (0.15 = sangat lembut)."""
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    if is_dark():
        br, bg_, bb = 30, 41, 59   # ≈ #1e293b
        r = int(r * amount + br * (1 - amount))
        g = int(g * amount + bg_ * (1 - amount))
        b = int(b * amount + bb * (1 - amount))
    else:
        r = int(r * amount + 255 * (1 - amount))
        g = int(g * amount + 255 * (1 - amount))
        b = int(b * amount + 255 * (1 - amount))
    return f"#{r:02x}{g:02x}{b:02x}"


def style_tree() -> None:
    if is_dark():
        bg, fg, head = "#1e293b", "#e2e8f0", "#334155"
    else:
        bg, fg, head = "#ffffff", "#1e293b", "#f1f5f9"
    style = ttk.Style()
    style.theme_use("clam")
    style.configure(
        "Modern.Treeview",
        background=bg, fieldbackground=bg, foreground=fg,
        rowheight=34, borderwidth=0, font=ui_font("body"),
    )
    style.configure(
        "Modern.Treeview.Heading",
        background=head, foreground=fg,
        font=ui_font("body", "bold"), relief="flat", padding=(8, 6),
    )
    style.map(
        "Modern.Treeview",
        background=[("selected", "#2563eb")],
        foreground=[("selected", "#ffffff")],
    )


# ============================================================
# Toast
# ============================================================
class Toast(ctk.CTkFrame):
    COLORS = {"success": "#059669", "error": "#dc2626",
              "info": "#2563eb", "warn": "#ea580c"}
    GLYPHS = {"success": ICON["diamond"], "error": ICON["alert"],
              "info": ICON["dot"], "warn": ICON["alert"]}

    def __init__(self, root, text, kind="success", ms=2500):
        super().__init__(root, fg_color=self.COLORS.get(kind, "#2563eb"),
                         corner_radius=8)
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(padx=14, pady=10)
        ctk.CTkLabel(
            row, text=self.GLYPHS.get(kind, ""),
            font=ui_font("body", "bold"), text_color="white",
        ).pack(side="left", padx=(0, 8))
        ctk.CTkLabel(
            row, text=text, text_color="white",
            font=ui_font("small", "bold"), wraplength=420, justify="left",
        ).pack(side="left")
        self.place(relx=1.0, rely=1.0, x=-20, y=-50, anchor="se")
        self.lift()
        self.after(ms, self._close)

    def _close(self):
        try:
            self.destroy()
        except tk.TclError:
            pass


# ============================================================
# IconTile — anchor visual untuk KPI
# ============================================================
class IconTile(ctk.CTkFrame):
    """Kotak rounded dengan latar tint; memuat satu glyph monokrom."""

    def __init__(self, master, glyph, color, size=40):
        super().__init__(master, width=size, height=size,
                         corner_radius=8, fg_color=_tint(color, 0.15))
        self.pack_propagate(False)
        self.grid_propagate(False)
        glyph_px = max(14, int(size * 0.42))
        ctk.CTkLabel(
            self, text=glyph,
                font=ui_font(glyph_px, "bold"),
            text_color=color,
        ).place(relx=0.5, rely=0.5, anchor="center")


# ============================================================
# StatCard — KPI card dengan icon tile
# ============================================================
class StatCard(ctk.CTkFrame):
    """KPI: [tile ikon] Judul / nilai besar / opsional tren."""

    def __init__(self, master, title, value, color, prefix="", glyph="", trend=None):
        super().__init__(master, fg_color=CARD_BG, border_width=1,
                         border_color=CARD_BORDER, corner_radius=12)
        self.prefix = prefix
        self.target = float(value or 0)

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(14, 6))

        if glyph:
            IconTile(head, glyph, color, size=36).pack(side="left", padx=(0, 10))

        ctk.CTkLabel(
            head, text=title,
            font=ui_font("small"), text_color=TEXT_MUTED, anchor="w",
        ).pack(side="left", fill="x", expand=True, anchor="w")

        self.value_label = ctk.CTkLabel(
            self, text=f"{prefix}0",
            font=ui_font("kpi", "bold"), text_color=TEXT_PRIMARY, anchor="w",
        )
        self.value_label.pack(anchor="w", padx=16, pady=(0, 14))

        if trend is not None:
            trend_color = "#059669" if trend >= 0 else "#dc2626"
            arrow = "▲" if trend >= 0 else "▼"
            ctk.CTkLabel(
                self, text=f"{arrow} {abs(trend):.1f}%",
                font=ui_font("caption"), text_color=trend_color, anchor="w",
            ).pack(anchor="w", padx=16, pady=(0, 10))

        if self.target == 0:
            self.value_label.configure(text=f"{prefix}0")
        else:
            self._animate(0)

    def _animate(self, step):
        steps = 18
        try:
            current = self.target * (step / steps)
            self.value_label.configure(text=f"{self.prefix}{current:,.0f}")
            if step < steps:
                self.after(18, self._animate, step + 1)
        except tk.TclError:
            pass


# ============================================================
# NavButton — sidebar item dengan ikon + hover + active
# ============================================================
class NavButton(ctk.CTkFrame):
    """Sidebar item. Mendukung ikon monokrom, chevron, hover, active."""

    def __init__(self, parent, icon_text, label, command,
                 *, height=38, indent=0, show_chevron=False,
                 font_size="body", is_section=False):
        super().__init__(parent, fg_color="transparent", corner_radius=6,
                         height=height)
        self._command = command
        self._active = False
        self._expanded = False

        self.icon_label = ctk.CTkLabel(
            self, text=icon_text, width=22,
            font=ui_font(font_size, "bold"),
            text_color="#94a3b8",
        )
        self.icon_label.pack(side="left", padx=(12 + indent, 6), pady=6)

        self.text_label = ctk.CTkLabel(
            self, text=label,
            font=ui_font(font_size, "bold" if is_section else "normal"),
            text_color="#cbd5e1", anchor="w",
        )
        self.text_label.pack(side="left", fill="x", expand=True, pady=6)

        self.chevron_label = None
        if show_chevron:
            self.chevron_label = ctk.CTkLabel(
                self, text=ICON["chevron_r"], width=16,
                font=ui_font("small"), text_color="#cbd5e1",
            )
            self.chevron_label.pack(side="right", padx=(0, 12), pady=6)

        targets = [self, self.icon_label, self.text_label]
        if self.chevron_label:
            targets.append(self.chevron_label)
        for w in targets:
            w.bind("<Button-1>", self._on_click)
            w.bind("<Enter>", self._on_enter)
            w.bind("<Leave>", self._on_leave)

    def _on_click(self, _e=None):
        if callable(self._command):
            self._command()

    def _on_enter(self, _e=None):
        if not self._active:
            self.configure(fg_color="#334155")

    def _on_leave(self, _e=None):
        if not self._active:
            self.configure(fg_color="transparent")

    def set_active(self, active: bool):
        self._active = active
        if active:
            self.configure(fg_color="#334155")
            self.icon_label.configure(text_color="#38bdf8")
            self.text_label.configure(text_color="#38bdf8")
            if self.chevron_label:
                self.chevron_label.configure(text_color="#38bdf8")
        else:
            self.configure(fg_color="transparent")
            self.icon_label.configure(text_color="#94a3b8")
            self.text_label.configure(text_color="#cbd5e1")
            if self.chevron_label:
                self.chevron_label.configure(text_color="#cbd5e1")

    def set_expanded(self, expanded: bool):
        self._expanded = expanded
        if self.chevron_label:
            self.chevron_label.configure(
                text=ICON["chevron_d"] if expanded else ICON["chevron_r"]
            )


# ============================================================
# ModernTable
# ============================================================
class ModernTable(ctk.CTkFrame):
    def __init__(self, master, columns, headings=None, widths=None, align=None):
        super().__init__(master, fg_color="transparent")
        style_tree()
        self.columns = tuple(columns)
        self._rows = []
        self._sort_desc = {}

        self.search = ctk.CTkEntry(
            self, placeholder_text="Cari...", height=34,
            font=ui_font("small"),
        )
        self.search.pack(fill="x", pady=(0, 8))
        self.search.bind("<KeyRelease>", lambda _e: self._render())

        wrap = ctk.CTkFrame(self, fg_color="transparent")
        wrap.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(
            wrap, columns=self.columns, show="headings",
            style="Modern.Treeview", height=6,
        )
        sb = ctk.CTkScrollbar(wrap, command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        aligns = align or {}
        for i, col in enumerate(self.columns):
            text = headings[i] if headings else col
            self.tree.heading(col, text=text, command=lambda c=col: self.sort_by(c))
            self.tree.column(
                col,
                width=(widths[i] if widths else 120),
                anchor=aligns.get(col, "w"),
            )
        self.tree.tag_configure("odd", background=zebra_color())

    def set_rows(self, rows, ids=None):
        self._rows = [(ids[i] if ids else None, tuple(r)) for i, r in enumerate(rows)]
        self._render()

    def visible_count(self) -> int:
        return len(self.tree.get_children())

    def _render(self):
        q = self.search.get().lower().strip()
        self.tree.delete(*self.tree.get_children())
        shown = 0
        for iid, row in self._rows:
            if q and not any(q in str(v).lower() for v in row):
                continue
            self.tree.insert("", "end", iid=iid, values=row,
                             tags=("odd",) if shown % 2 else ())
            shown += 1

    def sort_by(self, column):
        idx = self.columns.index(column)
        desc = self._sort_desc[column] = not self._sort_desc.get(column, True)

        def key(item):
            v = item[1][idx]
            try:
                return (0, float(str(v).replace(",", "").replace("Rp", "")))
            except ValueError:
                return (1, str(v).lower())

        self._rows.sort(key=key, reverse=desc)
        self._render()