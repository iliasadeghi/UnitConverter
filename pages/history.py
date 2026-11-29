"""History page: list, search/filter, delete, clear all and CSV export."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from tkinter import filedialog
from typing import TYPE_CHECKING, Any

import customtkinter as ctk

from core.storage import HistoryEntry
from pages.base import BasePage
from widgets import icons, style
from widgets.dialogs import ask_confirm

if TYPE_CHECKING:
    from app import App

ALL = "All categories"
PAGE_SIZE = 40  # rows drawn at once; "Show more" adds another batch


class HistoryPage(BasePage):
    """Scrollable list of past conversions."""

    def __init__(self, master, app: App) -> None:
        super().__init__(master, app)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        self._search_job: str | None = None
        self._shown = PAGE_SIZE
        self._skip_refresh = False

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        style.title_label(header, "History").pack(side="left")
        self.count_label = style.muted_label(header, "", size=13)
        self.count_label.pack(side="left", padx=14, pady=(8, 0))

        # --- toolbar ---------------------------------------------------------
        toolbar = style.card(self)
        toolbar.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        # Note: CTkEntry only shows its placeholder text when no textvariable is used,
        # so we read the text with .get() and listen for key presses instead.
        self.search = ctk.CTkEntry(toolbar, placeholder_text="Search history…",
                                   height=34, width=260, fg_color=style.FIELD_BG, corner_radius=8)
        self.search.pack(side="left", padx=(16, 10), pady=14)
        self.search.bind("<KeyRelease>", lambda _e: self._on_search_typed())
        self.category_menu = ctk.CTkOptionMenu(toolbar, values=[ALL, *app.categories], width=180, height=34,
                                               dynamic_resizing=False, command=lambda _v: self._reset_and_refresh())
        self.category_menu.pack(side="left")
        ctk.CTkButton(toolbar, text="Clear all", width=96, height=34, fg_color=style.DANGER_BTN,
                      hover_color=style.DANGER_HOVER, command=self._clear_all).pack(side="right", padx=(8, 16))
        style.ghost_button(toolbar, "  Export CSV", self._export_csv, width=120, height=34,
                           image=icons.emoji_image("📤", 16), compound="left").pack(side="right")

        # --- list ------------------------------------------------------------
        self.list_frame = ctk.CTkScrollableFrame(self, fg_color="transparent", corner_radius=0)
        self.list_frame.grid(row=2, column=0, sticky="nsew", pady=(0, 10))
        self.list_frame.grid_columnconfigure(0, weight=1)
        self.refresh()

    # ------------------------------------------------------------- filtering
    def _current_entries(self) -> list[HistoryEntry]:
        category = self.category_menu.get()
        return self.app.history.filtered(None if category == ALL else category, self.search.get())

    def _on_search_typed(self) -> None:
        # Wait until the user stops typing for 300 ms before rebuilding the list (debounce).
        if self._search_job is not None:
            self.after_cancel(self._search_job)
        self._search_job = self.after(300, self._reset_and_refresh)

    def _reset_and_refresh(self) -> None:
        self._search_job = None
        self._shown = PAGE_SIZE
        self.refresh()

    # ---------------------------------------------------------------- drawing
    def refresh(self) -> None:
        for child in self.list_frame.winfo_children():
            child.destroy()
        entries = self._current_entries()
        total = len(self.app.history.entries)
        if len(entries) == total:
            self.count_label.configure(text=f"{total} saved conversion{'s' if total != 1 else ''}")
        else:
            self.count_label.configure(text=f"{len(entries)} of {total} shown")

        if not entries:
            message = ("No conversions yet. Conversions you make are saved here automatically."
                       if total == 0 else "Nothing matches your search.")
            if not self.app.settings.get("save_history"):
                message += "\nSaving history is turned off in Settings."
            empty = style.card(self.list_frame)
            empty.grid(row=0, column=0, sticky="ew")
            image = icons.emoji_image("🕘", 44)
            ctk.CTkLabel(empty, text="" if image else "🕘", image=image).pack(pady=(26, 8))
            style.muted_label(empty, message, size=14, justify="center", anchor="center").pack(pady=(0, 26))
            return

        for row_index, entry in enumerate(entries[: self._shown]):
            self._make_row(entry).grid(row=row_index, column=0, sticky="ew", pady=4)
        if len(entries) > self._shown:
            style.ghost_button(self.list_frame, f"Show more ({len(entries) - self._shown} left)",
                               self._show_more, width=200).grid(row=self._shown, column=0, pady=10)

    def _make_row(self, entry: HistoryEntry) -> ctk.CTkFrame:
        app = self.app
        row = style.card(self.list_frame, corner_radius=10)
        row.grid_columnconfigure(1, weight=1)

        image = icons.emoji_image(app.category_icon(entry.category), 26)
        ctk.CTkLabel(row, text="" if image else app.category_icon(entry.category), image=image,
                     width=36).grid(row=0, column=0, rowspan=2, padx=(16, 12), pady=10)

        main = (f"{app.fmt(entry.value)} {app.unit_symbol(entry.category, entry.from_unit)}   →   "
                f"{app.fmt(entry.result)} {app.unit_symbol(entry.category, entry.to_unit)}")
        ctk.CTkLabel(row, text=main, font=style.font(15, "bold"), text_color=style.TEXT, anchor="w",
                     height=22).grid(row=0, column=1, sticky="ew", pady=(10, 0))
        detail = f"{entry.category}  ·  {entry.from_unit} → {entry.to_unit}  ·  {entry.time_text}"
        style.muted_label(row, detail, size=12, height=18).grid(row=1, column=1, sticky="ew", pady=(0, 10))

        style.ghost_button(row, "Open", lambda e=entry: app.open_in_converter(e.category, e.from_unit, e.to_unit, e.value),
                           width=64, height=30).grid(row=0, column=2, rowspan=2, padx=6)
        ctk.CTkButton(row, text="✕", width=32, height=30, fg_color="transparent", text_color=style.MUTED,
                      hover_color=style.HOVER_BG, font=style.font(14, "bold"),
                      command=lambda e=entry, r=row: self._delete(e, r)).grid(row=0, column=3, rowspan=2, padx=(0, 12))
        return row

    def _show_more(self) -> None:
        self._shown += PAGE_SIZE
        self.refresh()

    # ---------------------------------------------------------------- actions
    def _delete(self, entry: HistoryEntry, row: ctk.CTkFrame) -> None:
        if self.app.history.delete(entry.id):
            # Remove just this row instead of redrawing the whole list: it feels instant.
            row.destroy()
            total = len(self.app.history.entries)
            self.count_label.configure(text=f"{total} saved conversion{'s' if total != 1 else ''}")
            self._skip_refresh = True
            self.app.broadcast("history")
            self._skip_refresh = False
            if total == 0 or not self._current_entries():
                self.refresh()

    def _clear_all(self) -> None:
        if not self.app.history.entries:
            self.app.toast("History is already empty.")
            return
        if ask_confirm(self.app, "Clear all history?",
                       f"This permanently deletes all {len(self.app.history.entries)} saved conversions. "
                       "Your statistics and favorites are kept.", confirm_text="Clear all"):
            self.app.history.clear()
            self.app.broadcast("history")
            self.app.toast("History cleared", kind="success")

    def _export_csv(self) -> None:
        entries = self._current_entries()
        if not entries:
            self.app.toast("There is nothing to export.")
            return
        filename = filedialog.asksaveasfilename(
            parent=self.app, title="Export history", defaultextension=".csv",
            initialfile=f"conversion-history-{datetime.now():%Y-%m-%d}.csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if not filename:  # the user pressed Cancel
            return
        try:
            count = self.app.history.export_csv(Path(filename), entries)
        except OSError as exc:
            self.app.toast(f"Export failed: {exc.strerror or exc}", kind="error", duration_ms=4000)
            return
        self.app.toast(f"Exported {count} conversion{'s' if count != 1 else ''} to {Path(filename).name}",
                       kind="success", duration_ms=3500)

    # ---------------------------------------------------------------- events
    def on_event(self, event: str) -> None:
        if event in ("history", "format") and not self._skip_refresh:
            if self.is_visible:
                self.refresh()
            else:
                self.mark_dirty()
        elif event == "rates":
            # Keep the category filter in sync with the category list.
            self.category_menu.configure(values=[ALL, *self.app.categories])
