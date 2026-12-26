"""CTkComboBox with filtered, short-lived master-data suggestions."""

import time

import customtkinter as ctk

_VALUE_CACHE = {}
_CACHE_TTL_SECONDS = 300

class AutocompleteCombo(ctk.CTkComboBox):
    def __init__(self, master, values_provider, cache_key, **kwargs):
        self._values_provider = values_provider
        self._cache_key = cache_key
        self._all_values = self._load_values()
        super().__init__(master, values=self._all_values, **kwargs)
        self._entry.bind("<KeyRelease>", self._filter_values, add="+")

    def _load_values(self):
        cached = _VALUE_CACHE.get(self._cache_key)
        now = time.monotonic()
        if cached and now - cached[0] < _CACHE_TTL_SECONDS:
            return list(cached[1])
        values = list(self._values_provider())
        _VALUE_CACHE[self._cache_key] = (now, tuple(values))
        return values

    @staticmethod
    def invalidate_cache():
        _VALUE_CACHE.clear()

    def _filter_values(self, event=None):
        if event and event.keysym in {
            "Up", "Down", "Left", "Right", "Return", "Escape",
            "Shift_L", "Shift_R", "Control_L", "Control_R",
        }:
            return
        query = self.get().strip().casefold()
        matches = [
            value for value in self._all_values
            if query in value.casefold()
        ]
        self.configure(values=matches)
        if matches:
            self._open_dropdown_menu()

    def delete(self, first, last=None):
        self.set("")
        self.configure(values=self._all_values)

    def insert(self, index, value):
        self.set(value)
        self.configure(values=self._all_values)
