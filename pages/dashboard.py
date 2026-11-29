"""Dashboard: greeting, stats, Quick Convert, categories, recent conversions, favorites."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

import customtkinter as ctk

from core.storage import Favorite, HistoryEntry
from pages.base import BasePage
from widgets import icons, style
from widgets.conversion_form import ConversionForm

if TYPE_CHECKING:
    from app import App

CATEGORY_CARD_WIDTH = 150  # used to work out how many category cards fit per row
RECENT_COUNT = 5


def greeting(now: datetime) -> str:
    """'Good morning' / 'Good afternoon' / 'Good evening' depending on the hour."""
    if now.hour < 12:
        return "Good morning"
    if now.hour < 18:
        return "Good afternoon"
    return "Good evening"


def icon_label(master, emoji: str, size: int) -> ctk.CTkLabel:
    """A label showing a colour emoji image (or the plain emoji if images aren't available)."""
    image = icons.emoji_image(emoji, size)
    return ctk.CTkLabel(master, text="" if image else emoji, image=image, width=size)


class DashboardPage(BasePage):
    """The start page."""

    def __init__(self, master, app: App) -> None:
        super().__init__(master, app)
        # The whole dashboard scrolls, because it is taller than a small window.
        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent", corner_radius=0)
        self.scroll.pack(fill="both", expand=True)
        body = self.scroll
        body.grid_columnconfigure(0, weight=3, uniform="dash")
        body.grid_columnconfigure(1, weight=2, uniform="dash")

        self._build_header(body)
        self._build_stats(body)
        self._build_quick_convert(body)
        self._build_recent(body)
        self._build_categories(body)
        self._build_favorites(body)
        self.refresh()

    # ------------------------------------------------------------------ build
    def _build_header(self, body: ctk.CTkScrollableFrame) -> None:
        header = ctk.CTkFrame(body, fg_color="transparent")
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 16), padx=(0, 8))
        header.grid_columnconfigure(0, weight=1)
        self.greeting_label = style.title_label(header, "", size=28)
        self.greeting_label.grid(row=0, column=0, sticky="w")
        self.date_label = style.muted_label(header, "", size=14)
        self.date_label.grid(row=1, column=0, sticky="w")
        ctk.CTkButton(header, text="Open Converter  →", height=36, font=style.font(13, "bold"),
                      command=lambda: self.app.show_page("converter")).grid(row=0, column=1, rowspan=2, sticky="e")

    def _build_stats(self, body: ctk.CTkScrollableFrame) -> None:
        row = ctk.CTkFrame(body, fg_color="transparent")
        row.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 16), padx=(0, 8))
        row.grid_columnconfigure((0, 1, 2), weight=1, uniform="stat")
        self.stat_values: dict[str, ctk.CTkLabel] = {}
        tiles = [("total", "🔢", "Total conversions"), ("top", "🏆", "Most used category"),
                 ("favs", "⭐", "Saved favorites")]
        for column, (key, emoji, caption) in enumerate(tiles):
            tile = style.card(row)
            tile.grid(row=0, column=column, sticky="ew", padx=(0 if column == 0 else 8, 0))
            icon_label(tile, emoji, 30).pack(side="left", padx=(18, 12), pady=16)
            text = ctk.CTkFrame(tile, fg_color="transparent")
            text.pack(side="left", fill="x", expand=True, pady=12)
            value = ctk.CTkLabel(text, text="0", font=style.font(22, "bold"), text_color=style.TEXT,
                                 anchor="w", height=28)
            value.pack(anchor="w")
            style.muted_label(text, caption, size=12, height=18).pack(anchor="w")
            self.stat_values[key] = value

    def _build_quick_convert(self, body: ctk.CTkScrollableFrame) -> None:
        card = style.card(body)
        card.grid(row=2, column=0, sticky="nsew", pady=(0, 16), padx=(0, 8))
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=20, pady=(16, 10))
        icon_label(head, "⚡", 20).pack(side="left", padx=(0, 8))
        style.section_label(head, "Quick Convert").pack(side="left")
        style.ghost_button(head, "Open in Converter", self._open_quick_in_converter, width=140,
                           height=28).pack(side="right")
        self.quick = ConversionForm(card, self.app, compact=True)
        self.quick.pack(fill="x", padx=20, pady=(0, 18))

    def _build_recent(self, body: ctk.CTkScrollableFrame) -> None:
        card = style.card(body)
        card.grid(row=2, column=1, sticky="nsew", pady=(0, 16), padx=(8, 8))
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=20, pady=(16, 6))
        icon_label(head, "🕘", 20).pack(side="left", padx=(0, 8))
        style.section_label(head, "Recent conversions").pack(side="left")
        ctk.CTkButton(head, text="View all", width=70, height=28, fg_color="transparent",
                      text_color=style.accent(), hover_color=style.HOVER_BG,
                      command=lambda: self.app.show_page("history")).pack(side="right")
        self.recent_box = ctk.CTkFrame(card, fg_color="transparent")
        self.recent_box.pack(fill="both", expand=True, padx=12, pady=(0, 14))

    def _build_categories(self, body: ctk.CTkScrollableFrame) -> None:
        card = style.card(body)
        card.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(0, 16), padx=(0, 8))
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=20, pady=(16, 8))
        style.section_label(head, "Categories").pack(side="left")
        style.muted_label(head, "Click a category to open it in the Converter").pack(side="left", padx=12)

        self.category_grid = ctk.CTkFrame(card, fg_color="transparent")
        self.category_grid.pack(fill="x", padx=14, pady=(0, 16))
        self.category_buttons: list[ctk.CTkButton] = []
        for name, category in self.app.categories.items():
            image = icons.emoji_image(category.icon, 34)
            button = ctk.CTkButton(
                self.category_grid, text=name, image=image, compound="top", height=92,
                corner_radius=12, font=style.font(13, "bold"), fg_color=style.FIELD_BG,
                text_color=style.TEXT, hover_color=style.HOVER_BG, border_width=1,
                border_color=style.CARD_BORDER,
                command=lambda name=name: self.app.open_in_converter(name),
            )
            self.category_buttons.append(button)
        self._grid_columns = 0
        # <Configure> fires whenever the frame is resized: we re-flow the cards
        # so the grid always fills the available width.
        self.category_grid.bind("<Configure>", self._reflow_categories)
        self._reflow_categories()

    def _build_favorites(self, body: ctk.CTkScrollableFrame) -> None:
        card = style.card(body)
        card.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(0, 20), padx=(0, 8))
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=20, pady=(16, 8))
        icon_label(head, "⭐", 20).pack(side="left", padx=(0, 8))
        style.section_label(head, "Favorites").pack(side="left")
        ctk.CTkButton(head, text="Manage", width=70, height=28, fg_color="transparent",
                      text_color=style.accent(), hover_color=style.HOVER_BG,
                      command=lambda: self.app.show_page("favorites")).pack(side="right")
        self.favorites_box = ctk.CTkFrame(card, fg_color="transparent")
        self.favorites_box.pack(fill="x", padx=14, pady=(0, 16))

    # ---------------------------------------------------------------- refresh
    def refresh(self) -> None:
        """Update everything that depends on saved data."""
        now = datetime.now()
        self.greeting_label.configure(text=greeting(now))
        # %d would give "05"; using now.day gives "5" on every platform.
        self.date_label.configure(text=f"{now:%A}, {now.day} {now:%B %Y}")
        self._refresh_stats()
        self._refresh_recent()
        self._refresh_favorites()

    def _refresh_stats(self) -> None:
        history = self.app.history
        self.stat_values["total"].configure(text=f"{history.total_conversions:,}")
        self.stat_values["top"].configure(text=history.most_used_category() or "—")
        self.stat_values["favs"].configure(text=str(len(self.app.favorites.items)))

    def _refresh_recent(self) -> None:
        for child in self.recent_box.winfo_children():
            child.destroy()
        entries = self.app.history.entries[:RECENT_COUNT]
        if not entries:
            style.muted_label(self.recent_box, "No conversions yet. Try the Quick Convert box!",
                              size=13, wraplength=280).pack(anchor="w", padx=8, pady=8)
            return
        for entry in entries:
            self._recent_row(entry)

    def _recent_row(self, entry: HistoryEntry) -> None:
        app = self.app
        row = ctk.CTkFrame(self.recent_box, fg_color="transparent", corner_radius=8)
        row.pack(fill="x", pady=1)
        icon = icon_label(row, app.category_icon(entry.category), 20)
        icon.pack(side="left", padx=(8, 10), pady=6)
        text = (f"{app.fmt(entry.value)} {app.unit_symbol(entry.category, entry.from_unit)}  →  "
                f"{app.fmt(entry.result)} {app.unit_symbol(entry.category, entry.to_unit)}")
        main = ctk.CTkLabel(row, text=text, font=style.font(13), text_color=style.TEXT, anchor="w")
        main.pack(side="left", fill="x", expand=True)
        when = style.muted_label(row, entry.time_text[11:], size=11)  # just HH:MM
        when.pack(side="right", padx=8)

        def open_entry(_event: Any = None, e: HistoryEntry = entry) -> None:
            app.open_in_converter(e.category, e.from_unit, e.to_unit, e.value)

        # Make the whole row clickable, with a hover highlight.
        for widget in (row, icon, main, when):
            widget.bind("<Button-1>", open_entry)
            widget.bind("<Enter>", lambda _e, r=row: r.configure(fg_color=style.HOVER_BG))
            widget.bind("<Leave>", lambda _e, r=row: r.configure(fg_color="transparent"))
            widget.configure(cursor="hand2")

    def _refresh_favorites(self) -> None:
        for child in self.favorites_box.winfo_children():
            child.destroy()
        favorites = self.app.favorites.items
        if not favorites:
            style.muted_label(self.favorites_box,
                              "No favorites yet. Press ☆ on the Converter page to save a unit pair.",
                              size=13).pack(anchor="w", padx=8, pady=4)
            return
        columns = 4
        for column in range(columns):
            self.favorites_box.grid_columnconfigure(column, weight=1, uniform="fav")
        for index, fav in enumerate(favorites):
            self._favorite_chip(fav).grid(row=index // columns, column=index % columns, sticky="ew", padx=6, pady=4)

    def _favorite_chip(self, fav: Favorite) -> ctk.CTkButton:
        app = self.app
        text = f"  {app.unit_symbol(fav.category, fav.from_unit)}  →  {app.unit_symbol(fav.category, fav.to_unit)}"
        return ctk.CTkButton(
            self.favorites_box, text=text, image=icons.emoji_image(app.category_icon(fav.category), 18),
            compound="left", anchor="w", height=40, corner_radius=10, font=style.font(13, "bold"),
            fg_color=style.FIELD_BG, text_color=style.TEXT, hover_color=style.HOVER_BG,
            border_width=1, border_color=style.CARD_BORDER,
            command=lambda f=fav: app.open_in_converter(f.category, f.from_unit, f.to_unit),
        )

    def _reflow_categories(self, _event: Any = None) -> None:
        """Arrange the category cards in as many columns as fit."""
        scaling = ctk.ScalingTracker.get_widget_scaling(self)
        width = self.category_grid.winfo_width()
        if width <= 1:  # not drawn yet
            width = 900
        columns = max(3, min(len(self.category_buttons), int(width // (CATEGORY_CARD_WIDTH * scaling))))
        if columns == self._grid_columns:
            return
        self._grid_columns = columns
        for column in range(len(self.category_buttons)):
            # Columns beyond the current count get weight 0 so they take no space.
            self.category_grid.grid_columnconfigure(column, weight=1 if column < columns else 0,
                                                    uniform="cat" if column < columns else "")
        for index, button in enumerate(self.category_buttons):
            button.grid(row=index // columns, column=index % columns, sticky="ew", padx=6, pady=6)

    # ---------------------------------------------------------------- events
    def _open_quick_in_converter(self) -> None:
        quick = self.quick
        self.app.open_in_converter(quick.category_name, quick.from_label, quick.to_label, quick.input_var.get())

    def on_show(self, **kwargs: Any) -> None:
        self.refresh()

    def on_event(self, event: str) -> None:
        if event in ("history", "favorites"):
            if self.is_visible:
                self.refresh()
            else:
                self.mark_dirty()
        elif event == "format":
            self.quick.refresh_format()
            if self.is_visible:
                self.refresh()
            else:
                self.mark_dirty()
        elif event == "live":
            self.quick.apply_live_mode()
        elif event == "rates":
            self.quick.reload_category()
