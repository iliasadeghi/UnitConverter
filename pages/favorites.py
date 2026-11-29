"""Favorites page: saved unit pairs, open one in the Converter, or remove it."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import customtkinter as ctk

from core.converter import ConversionError, convert
from core.storage import Favorite
from pages.base import BasePage
from widgets import icons, style

if TYPE_CHECKING:
    from app import App


class FavoritesPage(BasePage):
    """List of saved unit pairs."""

    def __init__(self, master, app: App) -> None:
        super().__init__(master, app)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        style.title_label(header, "Favorites").pack(side="left")
        self.count_label = style.muted_label(header, "", size=13)
        self.count_label.pack(side="left", padx=14, pady=(8, 0))

        self.list_frame = ctk.CTkScrollableFrame(self, fg_color="transparent", corner_radius=0)
        self.list_frame.grid(row=1, column=0, sticky="nsew", pady=(0, 10))
        self.list_frame.grid_columnconfigure((0, 1), weight=1, uniform="fav")
        self.refresh()

    def refresh(self) -> None:
        for child in self.list_frame.winfo_children():
            child.destroy()
        items = self.app.favorites.items
        self.count_label.configure(text=f"{len(items)} saved pair{'s' if len(items) != 1 else ''}")

        if not items:
            empty = style.card(self.list_frame)
            empty.grid(row=0, column=0, columnspan=2, sticky="ew")
            image = icons.emoji_image("⭐", 48)
            ctk.CTkLabel(empty, text="" if image else "⭐", image=image).pack(pady=(30, 10))
            ctk.CTkLabel(empty, text="No favorites yet", font=style.font(18, "bold"),
                         text_color=style.TEXT).pack()
            style.muted_label(empty, "On the Converter page, press “☆ Add to favorites” to save a unit pair\n"
                                     "you use often. It will show up here and on the Dashboard.",
                              size=13, justify="center", anchor="center").pack(pady=(6, 14))
            ctk.CTkButton(empty, text="Go to Converter", height=36,
                          command=lambda: self.app.show_page("converter")).pack(pady=(0, 30))
            return

        # Two cards per row.
        for index, fav in enumerate(items):
            self._make_card(fav).grid(row=index // 2, column=index % 2, sticky="ew",
                                      padx=(0 if index % 2 == 0 else 6, 6 if index % 2 == 0 else 0), pady=6)

    def _make_card(self, fav: Favorite) -> ctk.CTkFrame:
        app = self.app
        card = style.card(self.list_frame)
        card.grid_columnconfigure(1, weight=1)
        image = icons.emoji_image(app.category_icon(fav.category), 34)
        icon = ctk.CTkLabel(card, text="" if image else app.category_icon(fav.category), image=image, width=44)
        icon.grid(row=0, column=0, rowspan=3, padx=(18, 12), pady=16)

        pair = f"{app.unit_symbol(fav.category, fav.from_unit)}  →  {app.unit_symbol(fav.category, fav.to_unit)}"
        title = ctk.CTkLabel(card, text=pair, font=style.font(17, "bold"), text_color=style.TEXT, anchor="w",
                             height=24)
        title.grid(row=0, column=1, sticky="ew", pady=(14, 0))
        names = style.muted_label(card, f"{fav.from_unit} → {fav.to_unit}", size=12, height=18)
        names.grid(row=1, column=1, sticky="ew")
        sample = style.muted_label(card, f"{fav.category}  ·  {self._sample(fav)}", size=12, height=18)
        sample.grid(row=2, column=1, sticky="ew", pady=(0, 14))

        buttons = ctk.CTkFrame(card, fg_color="transparent")
        buttons.grid(row=0, column=2, rowspan=3, padx=(8, 16))
        ctk.CTkButton(buttons, text="Open", width=70, height=30,
                      command=lambda: self._open(fav)).pack(pady=(0, 6))
        style.ghost_button(buttons, "Remove", lambda: self._remove(fav), width=70, height=30,
                           text_color=style.ERROR).pack()

        # Clicking anywhere on the card (except the buttons) opens it too.
        for widget in (card, icon, title, names, sample):
            widget.bind("<Button-1>", lambda _e: self._open(fav))
            widget.configure(cursor="hand2")
        return card

    def _sample(self, fav: Favorite) -> str:
        """A one-line example such as "1 m = 3.28084 ft"."""
        category = self.app.categories.get(fav.category)
        if category is None or not category.has(fav.from_unit) or not category.has(fav.to_unit):
            return "unit no longer available"
        a, b = category.get(fav.from_unit), category.get(fav.to_unit)
        try:
            return f"1 {a.symbol} = {self.app.fmt(convert(1.0, a, b))} {b.symbol}"
        except ConversionError:
            return ""

    def _open(self, fav: Favorite) -> None:
        self.app.open_in_converter(fav.category, fav.from_unit, fav.to_unit)

    def _remove(self, fav: Favorite) -> None:
        self.app.favorites.remove(fav)
        self.app.broadcast("favorites")
        self.app.toast("Favorite removed")

    def on_show(self, **kwargs: Any) -> None:
        self.refresh_if_dirty()

    def on_event(self, event: str) -> None:
        if event in ("favorites", "format", "rates"):
            if self.is_visible:
                self.refresh()
            else:
                self.mark_dirty()
