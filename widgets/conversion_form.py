"""The "value + from unit -> result + to unit" form.

Both the Dashboard's *Quick Convert* card and the Converter page use this
widget, so the logic (live updates, validation, swapping, history) is
written only once. ``compact=True`` just uses smaller fonts.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Callable

import customtkinter as ctk

from core.converter import ConversionError, convert_text
from core.storage import HistoryEntry
from core.units import Category
from widgets import style

if TYPE_CHECKING:  # only imported for type hints; avoids a circular import at run time
    from app import App


class ConversionForm(ctk.CTkFrame):
    """A self-contained converter: category, input, units, swap and result."""

    def __init__(self, master, app: App, compact: bool = False,
                 on_update: Callable[[ConversionForm], None] | None = None) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.compact = compact
        self.on_update = on_update

        # Current state, read by the pages that embed this form.
        self.value: float | None = None
        self.result: float | None = None
        self.error: str | None = None

        start = app.settings.get("default_category")
        self.category_name: str = start if start in app.categories else next(iter(app.categories))

        # StringVar is a Tk variable: widgets bound to it update automatically,
        # and trace_add lets us run code whenever the user types.
        self.input_var = ctk.StringVar(value="1")
        self._suspend_updates = False  # True while we change several things at once

        self._build()
        self.set_category(self.category_name)
        self.input_var.trace_add("write", lambda *_args: self._on_input_changed())
        self.apply_live_mode()

    # ------------------------------------------------------------------ layout
    def _build(self) -> None:
        big = 15 if self.compact else 26
        field_height = 44 if self.compact else 60
        menu_width = 190 if self.compact else 250

        self.grid_columnconfigure(0, weight=1, uniform="side")
        self.grid_columnconfigure(2, weight=1, uniform="side")

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        style.muted_label(top, "Category", size=12).pack(side="left", padx=(0, 8))
        self.category_menu = ctk.CTkOptionMenu(top, values=list(self.app.categories), width=190,
                                               dynamic_resizing=False, command=self._on_category_picked,
                                               font=style.font(13))
        self.category_menu.pack(side="left")

        style.muted_label(self, "From").grid(row=1, column=0, sticky="w")
        style.muted_label(self, "To").grid(row=1, column=2, sticky="w")

        self.entry = ctk.CTkEntry(self, textvariable=self.input_var, height=field_height,
                                  font=style.font(big, "bold"), corner_radius=10, border_width=2,
                                  fg_color=style.FIELD_BG, placeholder_text="Enter a value")
        self.entry.grid(row=2, column=0, sticky="ew", pady=(2, 8))
        self.entry.bind("<Return>", lambda _e: self.convert_now())

        self.swap_button = ctk.CTkButton(self, text="⇄", width=field_height, height=field_height - 4,
                                         corner_radius=12, font=style.font(22, "bold"), command=self.swap)
        self.swap_button.grid(row=2, column=1, padx=12, pady=(2, 8))

        result_box = ctk.CTkFrame(self, height=field_height, corner_radius=10, border_width=2,
                                  border_color=style.CARD_BORDER, fg_color=style.FIELD_BG)
        result_box.grid(row=2, column=2, sticky="ew", pady=(2, 8))
        result_box.grid_propagate(False)  # keep the box the same height as the entry
        result_box.grid_columnconfigure(0, weight=1)
        result_box.grid_rowconfigure(0, weight=1)
        self.result_label = ctk.CTkLabel(result_box, text="—", anchor="w", font=style.font(big, "bold"),
                                         text_color=style.accent())
        self.result_label.grid(row=0, column=0, sticky="ew", padx=12)

        self.from_menu = ctk.CTkOptionMenu(self, values=["—"], width=menu_width, dynamic_resizing=False,
                                           command=lambda _v: self._on_units_changed(), font=style.font(13))
        self.from_menu.grid(row=3, column=0, sticky="ew")
        self.to_menu = ctk.CTkOptionMenu(self, values=["—"], width=menu_width, dynamic_resizing=False,
                                         command=lambda _v: self._on_units_changed(), font=style.font(13))
        self.to_menu.grid(row=3, column=2, sticky="ew")

        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(8, 0))
        bottom.grid_columnconfigure(0, weight=1)
        self.status_label = ctk.CTkLabel(bottom, text="", anchor="w", font=style.font(12),
                                         text_color=style.MUTED, wraplength=520, justify="left")
        self.status_label.grid(row=0, column=0, sticky="ew")
        self.convert_button = ctk.CTkButton(bottom, text="Convert", width=110, height=34,
                                            font=style.font(13, "bold"), command=self.convert_now)
        self.convert_button.grid(row=0, column=1, sticky="e")

    # --------------------------------------------------------------- accessors
    @property
    def category(self) -> Category:
        """The currently selected category object."""
        return self.app.categories[self.category_name]

    @property
    def from_label(self) -> str:
        return self.from_menu.get()

    @property
    def to_label(self) -> str:
        return self.to_menu.get()

    @property
    def live(self) -> bool:
        return bool(self.app.settings.get("live_conversion"))

    # ----------------------------------------------------------------- actions
    def set_category(self, name: str, from_unit: str | None = None, to_unit: str | None = None,
                     value: str | None = None) -> None:
        """Switch category and optionally pre-select units and a value."""
        if name not in self.app.categories:
            return
        self._suspend_updates = True  # avoid recalculating 3 times while we change things
        try:
            self.category_name = name
            category = self.category
            self.category_menu.set(name)
            self.from_menu.configure(values=category.labels)
            self.to_menu.configure(values=category.labels)
            self.from_menu.set(from_unit if from_unit and category.has(from_unit) else category.default_from)
            self.to_menu.set(to_unit if to_unit and category.has(to_unit) else category.default_to)
            if value is not None:
                self.input_var.set(value)
        finally:
            self._suspend_updates = False
        self.recalculate(record=False)

    def reload_category(self) -> None:
        """Re-read the category (e.g. new currency rates) while keeping the selection."""
        self.category_menu.configure(values=list(self.app.categories))
        self.set_category(self.category_name, self.from_label, self.to_label)

    def swap(self) -> None:
        """Exchange the "from" and "to" units."""
        from_label, to_label = self.from_label, self.to_label
        self.set_category(self.category_name, to_label, from_label)
        if not self.live:
            self.convert_now()

    def convert_now(self) -> None:
        """Convert immediately and save to history right away (Enter key / Convert button)."""
        self.recalculate(record=True, immediate=True, force=True)

    def apply_live_mode(self) -> None:
        """Show or hide the Convert button depending on the live-conversion setting."""
        if self.live:
            self.convert_button.grid_remove()  # grid_remove hides but remembers the position
        else:
            self.convert_button.grid()
        self.recalculate(record=False, force=True)

    def refresh_format(self) -> None:
        """Redisplay the result after a number-format setting changed."""
        self.recalculate(record=False)

    # -------------------------------------------------------------- internals
    def _on_category_picked(self, name: str) -> None:
        self.set_category(name)

    def _on_units_changed(self) -> None:
        self.recalculate(record=True)

    def _on_input_changed(self) -> None:
        if self._suspend_updates:
            return
        if self.live:
            self.recalculate(record=True)
        else:
            # In manual mode we wait for the button. Show a hint instead of a stale result.
            self._show_result(None)
            self._set_status("Press Convert (or Enter) to see the result.", error=False)
            self._notify()

    def recalculate(self, record: bool, immediate: bool = False, force: bool = False) -> None:
        """Convert the current input and update the display.

        Args:
            record: Save the conversion to history (after a short pause, see HistoryRecorder).
            immediate: Save to history now instead of after the pause.
            force: Convert even when live conversion is off.
        """
        if self._suspend_updates:
            return
        if not self.live and not force:
            # Units changed in manual mode: just convert, don't record yet.
            record = False
        text = self.input_var.get()
        if not text.strip():
            self.value = self.result = None
            self.error = None
            self._show_result(None)
            self._set_status("Enter a value to convert.", error=False)
            self._notify()
            return
        try:
            value, result = convert_text(text, self.category, self.from_label, self.to_label)
        except ConversionError as exc:
            self.value = self.result = None
            self.error = str(exc)
            self._show_result(None)
            self._set_status(self.error, error=True)
        else:
            self.value, self.result, self.error = value, result, None
            self._show_result(result)
            self._set_status("", error=False)
            if record:
                entry = HistoryEntry(self.category_name, value, self.from_label, self.to_label, result)
                self.app.history_recorder.schedule(entry, immediate=immediate)
        self._notify()

    def _show_result(self, result: float | None) -> None:
        self.result_label.configure(text="—" if result is None else self.app.fmt(result))

    def _set_status(self, message: str, error: bool) -> None:
        self.status_label.configure(text=message, text_color=style.ERROR if error else style.MUTED)
        # A red border on the entry makes the problem obvious at a glance.
        self.entry.configure(border_color=style.ERROR if error else style.entry_border())

    def _notify(self) -> None:
        if self.on_update is not None:
            self.on_update(self)
