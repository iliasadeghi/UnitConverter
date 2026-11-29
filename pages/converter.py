"""Converter page: the full converter, copy/favorite buttons and an "all units" table."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import customtkinter as ctk

from core.converter import ConversionError, convert, convert_all
from core.storage import Favorite
from core.units import CURRENCY
from pages.base import BasePage
from widgets import icons, style
from widgets.conversion_form import ConversionForm

if TYPE_CHECKING:
    from app import App

TABLE_NAME_COLUMN_PX = 300  # where the value column starts in the "all units" table


class ConverterPage(BasePage):
    """The main converter."""

    def __init__(self, master, app: App) -> None:
        super().__init__(master, app)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        self._copied_job: str | None = None

        # --- header -------------------------------------------------------
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        self.header_icon = ctk.CTkLabel(header, text="", width=44)
        self.header_icon.pack(side="left", padx=(0, 12))
        titles = ctk.CTkFrame(header, fg_color="transparent")
        titles.pack(side="left")
        self.title = style.title_label(titles, "Converter")
        self.title.pack(anchor="w")
        self.subtitle = style.muted_label(titles, "", size=13)
        self.subtitle.pack(anchor="w")

        # --- converter card -------------------------------------------------
        card = style.card(self)
        card.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        # The update callback is connected at the end of __init__, once every widget it touches exists.
        self.form = ConversionForm(card, app, compact=False)
        self.form.pack(fill="x", padx=22, pady=(18, 6))

        actions = ctk.CTkFrame(card, fg_color="transparent")
        actions.pack(fill="x", padx=22, pady=(4, 16))
        self.copy_button = style.ghost_button(actions, "  Copy result", self._copy_result, width=130,
                                              image=icons.emoji_image("📋", 16), compound="left")
        self.copy_button.pack(side="left")
        self.copied_label = ctk.CTkLabel(actions, text="", font=style.font(12, "bold"), text_color=style.SUCCESS)
        self.copied_label.pack(side="left", padx=10)
        self.star_button = style.ghost_button(actions, "☆  Add to favorites", self._toggle_favorite, width=170,
                                              font=style.font(13))
        self.star_button.pack(side="right")
        self.formula_label = style.muted_label(actions, "", size=12)
        self.formula_label.pack(side="right", padx=14)

        # Shown only for currencies: rates status and a refresh button.
        self.rates_row = ctk.CTkFrame(card, fg_color="transparent")
        self.rates_label = style.muted_label(self.rates_row, "", size=12)
        self.rates_label.pack(side="left")
        style.ghost_button(self.rates_row, "↻  Refresh rates", lambda: self.app.refresh_rates(manual=True),
                           width=130, height=28).pack(side="left", padx=12)

        # --- all units table ------------------------------------------------
        table_card = style.card(self)
        table_card.grid(row=2, column=0, sticky="nsew", pady=(0, style.PAD))
        head = ctk.CTkFrame(table_card, fg_color="transparent")
        head.pack(fill="x", padx=22, pady=(14, 4))
        style.section_label(head, "All units").pack(side="left")
        style.muted_label(head, "Click a row to convert to that unit").pack(side="left", padx=12)
        # A read-only text box is much faster than hundreds of label widgets
        # (the Currency category has more than 150 units).
        self.table = ctk.CTkTextbox(table_card, font=style.font(14), fg_color="transparent", wrap="none",
                                    activate_scrollbars=True, cursor="hand2", spacing1=4, spacing3=4)
        self.table.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.table.bind("<Button-1>", self._on_table_click)
        self._table_units: list[str] = []
        self._configure_table()

        self.form.on_update = self._on_form_update
        self._on_form_update(self.form)

    # ------------------------------------------------------------ table
    def _configure_table(self) -> None:
        """Set tab stops (scaled for the UI zoom) and highlight colours."""
        scaling = ctk.ScalingTracker.get_widget_scaling(self)
        self.table.configure(tabs=(int(TABLE_NAME_COLUMN_PX * scaling),))
        accent = style.accent()
        dark_accent = accent[1] if isinstance(accent, (tuple, list)) else accent
        self.table.tag_config("target", background=dark_accent, foreground="#FFFFFF")
        self.table.tag_config("source", foreground=style.MUTED[1])

    def _render_table(self) -> None:
        form = self.form
        category = form.category
        lines: list[str] = []
        self._table_units = []
        value = form.value
        if value is not None:
            rows = convert_all(value, category.get(form.from_label), category)
        else:
            rows = [(unit, None) for unit in category.units]
        for unit, result in rows:
            shown = "—" if result is None else f"{self.app.fmt(result)} {unit.symbol}"
            lines.append(f"  {unit.name}\t{shown}")
            self._table_units.append(unit.label)

        self.table.configure(state="normal")  # must be editable to change the text
        self.table.delete("1.0", "end")
        self.table.insert("1.0", "\n".join(lines))
        for index, label in enumerate(self._table_units, start=1):
            if label == form.to_label:
                self.table.tag_add("target", f"{index}.0", f"{index}.end+1c")
            elif label == form.from_label:
                self.table.tag_add("source", f"{index}.0", f"{index}.end")
        self.table.configure(state="disabled")  # read-only again

    def _on_table_click(self, event: Any) -> str:
        # "@x,y" asks Tk for the text position under the mouse, e.g. "7.12" = line 7, column 12.
        index = self.table.index(f"@{event.x},{event.y}")
        line = int(index.split(".")[0])
        if 1 <= line <= len(self._table_units):
            form = self.form
            form.set_category(form.category_name, form.from_label, self._table_units[line - 1])
        return "break"  # stop Tk from also placing a text cursor / starting a selection

    # ------------------------------------------------------------- updates
    def _on_form_update(self, form: ConversionForm) -> None:
        """Called by the form after every recalculation."""
        category = form.category
        image = icons.emoji_image(category.icon, 40)
        self.header_icon.configure(image=image, text="" if image else category.icon)
        self.title.configure(text=f"{category.name} Converter")
        self.subtitle.configure(text=f"{len(category.units)} units · convert between any two of them")

        # "1 m = 3.28084 ft" hint.
        formula = ""
        if category.has(form.from_label) and category.has(form.to_label):
            from_unit, to_unit = category.get(form.from_label), category.get(form.to_label)
            try:
                formula = f"1 {from_unit.symbol} = {self.app.fmt(convert(1.0, from_unit, to_unit))} {to_unit.symbol}"
            except ConversionError:
                formula = ""
        self.formula_label.configure(text=formula)

        self._update_star()
        self.copy_button.configure(state="normal" if form.result is not None else "disabled")
        if category.name == CURRENCY:
            self.rates_label.configure(text=self.app.rates_status_text())
            self.rates_row.pack(fill="x", padx=22, pady=(0, 14))
        else:
            self.rates_row.pack_forget()
        self._render_table()

    def _update_star(self) -> None:
        if self.app.favorites.contains(self._current_pair()):
            self.star_button.configure(text="★  In favorites", text_color=style.STAR)
        else:
            self.star_button.configure(text="☆  Add to favorites", text_color=style.TEXT)

    def _current_pair(self) -> Favorite:
        form = self.form
        return Favorite(form.category_name, form.from_label, form.to_label)

    # ------------------------------------------------------------- actions
    def _copy_result(self) -> None:
        form = self.form
        if form.result is None:
            return
        self.clipboard_clear()
        self.clipboard_append(self.app.fmt(form.result))
        self.copied_label.configure(text="✓ Copied!")
        if self._copied_job is not None:
            self.after_cancel(self._copied_job)
        self._copied_job = self.after(1600, lambda: self.copied_label.configure(text=""))

    def _toggle_favorite(self) -> None:
        pair = self._current_pair()
        added = self.app.favorites.toggle(pair)
        self.app.toast("Added to favorites" if added else "Removed from favorites",
                       kind="success" if added else "info")
        self._update_star()
        self.app.broadcast("favorites")

    # ------------------------------------------------------------- events
    def on_show(self, category: str | None = None, from_unit: str | None = None,
                to_unit: str | None = None, value: str | None = None, **_kwargs: Any) -> None:
        if category:
            self.form.set_category(category, from_unit, to_unit, value)
        self.form.entry.focus_set()
        self.refresh_if_dirty()

    def refresh(self) -> None:
        self._on_form_update(self.form)

    def on_event(self, event: str) -> None:
        if event == "format":
            self.form.refresh_format()
        elif event == "live":
            self.form.apply_live_mode()
        elif event == "rates":
            self.form.reload_category()
        elif event == "favorites":
            self._update_star()
        elif event == "settings":
            self._configure_table()
