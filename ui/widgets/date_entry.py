"""Entry tanggal dengan popup kalender custom (tanpa dependency eksternal).

Acceptance (FEAT-002):
- Format DD-MM-YYYY
- Tombol "📅" membuka popup kalender
- Validasi format saat FocusOut (auto-normalize ke DD-MM-YYYY)
- API kompatibel dengan CTkEntry: get(), set(), insert(), delete()
- Popup: navigasi bulan (◀ ▶), klik tanggal → pilih, tombol "Hari Ini"
"""
from __future__ import annotations

import calendar
import datetime
import tkinter as tk

import customtkinter as ctk

from ui.components import ui_font

_DATE_FORMAT = "%d-%m-%Y"
_ACCEPTED_FORMATS = ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%d-%m-%y")


class DateEntry(ctk.CTkFrame):
    """Entry tanggal + tombol pembuka kalender popup."""

    def __init__(self, master, width: int = 170, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self._var = tk.StringVar(value="")
        self.entry = ctk.CTkEntry(self, width=max(80, width - 36), textvariable=self._var)
        self.entry.pack(side="left")
        self.btn = ctk.CTkButton(
            self, text="📅", width=32,
            fg_color="transparent",
            text_color=("#334155", "#cbd5e1"),
            hover_color=("#f1f5f9", "#334155"),
            command=self._open_calendar,
        )
        self.btn.pack(side="left", padx=(4, 0))
        self.entry.bind("<FocusOut>", self._validate_format)

    # ---------------------------------------------------- CTkEntry-like API
    def get(self) -> str:
        return self._var.get().strip()

    def set(self, value: str) -> None:  # convenience
        self._var.set(value or "")

    def insert(self, _index, value) -> None:
        self._var.set(str(value) if value is not None else "")

    def delete(self, _first, _last=None) -> None:
        self._var.set("")

    def configure(self, **kwargs):  # delegasi state ke entry internal
        if "state" in kwargs:
            self.entry.configure(state=kwargs.pop("state"))
        if kwargs:
            super().configure(**kwargs)

    def cget(self, key: str):
        if key == "state":
            return self.entry.cget("state")
        return super().cget(key)

    # ---------------------------------------------------------- Validation
    def _validate_format(self, _event=None) -> None:
        text = self._var.get().strip()
        if not text:
            return
        for fmt in _ACCEPTED_FORMATS:
            try:
                dt = datetime.datetime.strptime(text, fmt)
                self._var.set(dt.strftime(_DATE_FORMAT))
                return
            except ValueError:
                continue
        # Format tidak dikenali — biarkan apa adanya, biar form yang handle error

    # ---------------------------------------------------------- Calendar UI
    def _open_calendar(self) -> None:
        popup = _CalendarPopup(self, self._var.get())
        self.wait_window(popup)
        if popup.result is not None:
            self._var.set(popup.result.strftime(_DATE_FORMAT))
            self._var.trace_add("write", lambda *_: None)  # no-op, keep ref


class _CalendarPopup(ctk.CTkToplevel):
    """Popup kalender custom — tanpa dependency eksternal."""

    _MONTH_NAMES = [
        "Januari", "Februari", "Maret", "April", "Mei", "Juni",
        "Juli", "Agustus", "September", "Oktober", "November", "Desember",
    ]
    _DAY_HEADERS = ["Sn", "Sl", "Rb", "Km", "Jm", "Sb", "Mg"]

    def __init__(self, parent, current_date_str: str):
        super().__init__(parent)
        self.title("Pilih Tanggal")
        self.geometry("300x340")
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self.result: datetime.date | None = None
        self._current = self._parse(current_date_str) or datetime.date.today()
        self._view_year = self._current.year
        self._view_month = self._current.month

        self._build_ui()
        self._render_month()

    @staticmethod
    def _parse(text: str) -> datetime.date | None:
        text = (text or "").strip()
        if not text:
            return None
        for fmt in _ACCEPTED_FORMATS:
            try:
                return datetime.datetime.strptime(text, fmt).date()
            except ValueError:
                continue
        return None

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=10, pady=(10, 4))
        ctk.CTkButton(
            header, text="◀", width=36,
            command=self._prev_month,
        ).pack(side="left")
        self.title_label = ctk.CTkLabel(
            header, text="", font=ui_font(13, "bold"),
        )
        self.title_label.pack(side="left", expand=True)
        ctk.CTkButton(
            header, text="▶", width=36,
            command=self._next_month,
        ).pack(side="right")

        days_header = ctk.CTkFrame(self, fg_color="transparent")
        days_header.pack(fill="x", padx=10)
        for i, d in enumerate(self._DAY_HEADERS):
            ctk.CTkLabel(
                days_header, text=d, width=36,
                font=ui_font(11, "bold"),
            ).grid(row=0, column=i, padx=1, pady=2)

        self.grid_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.grid_frame.pack(fill="both", expand=True, padx=10, pady=(0, 6))

        ctk.CTkButton(
            self, text="Hari Ini", width=110,
            command=self._pick_today,
        ).pack(pady=(0, 10))

    def _render_month(self) -> None:
        for w in self.grid_frame.winfo_children():
            w.destroy()
        self.title_label.configure(
            text=f"{self._MONTH_NAMES[self._view_month - 1]} {self._view_year}",
        )
        cal = calendar.Calendar(firstweekday=0)
        weeks = cal.monthdayscalendar(self._view_year, self._view_month)
        today = datetime.date.today()

        for r, week in enumerate(weeks):
            for c, day in enumerate(week):
                if day == 0:
                    ctk.CTkLabel(
                        self.grid_frame, text="", width=36, height=30,
                    ).grid(row=r, column=c, padx=1, pady=1)
                    continue
                date = datetime.date(self._view_year, self._view_month, day)
                is_today = date == today
                is_selected = date == self._current
                if is_selected:
                    bg, fg = "#2563eb", "white"
                elif is_today:
                    bg, fg = "#e0e7ff", "#1e293b"
                else:
                    bg, fg = "transparent", ("#334155", "#cbd5e1")
                ctk.CTkButton(
                    self.grid_frame, text=str(day), width=36, height=30,
                    fg_color=bg, hover_color="#3b82f6", text_color=fg,
                    font=ui_font(12, "bold" if (is_today or is_selected) else "normal"),
                    command=lambda d=date: self._pick(d),
                ).grid(row=r, column=c, padx=1, pady=1)

    def _prev_month(self) -> None:
        if self._view_month == 1:
            self._view_month = 12
            self._view_year -= 1
        else:
            self._view_month -= 1
        self._render_month()

    def _next_month(self) -> None:
        if self._view_month == 12:
            self._view_month = 1
            self._view_year += 1
        else:
            self._view_month += 1
        self._render_month()

    def _pick(self, date: datetime.date) -> None:
        self.result = date
        self.destroy()

    def _pick_today(self) -> None:
        self.result = datetime.date.today()
        self.destroy()