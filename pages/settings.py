"""Settings page. Every control saves and applies its setting immediately."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Any, Callable

import customtkinter as ctk

from core.converter import FormatOptions, format_number
from core.settings import APPEARANCES
from core.units import CURRENCY
from pages.base import BasePage
from paths import APP_DISPLAY_NAME, APP_VERSION, data_dir
from widgets import icons, style
from widgets.dialogs import ask_confirm

if TYPE_CHECKING:
    from app import App

# Text shown in the UI -> value stored in settings.
THEME_NAMES = {"Blue": "blue", "Green": "green", "Dark blue": "dark-blue", "Sunset (custom)": "sunset"}
REFRESH_NAMES = {"Off": 0, "Every hour": 1, "Every 6 hours": 6, "Every 12 hours": 12, "Every 24 hours": 24}
HISTORY_LIMITS = ["50", "100", "200", "500", "1000", "5000"]


def _key_for(mapping: dict[str, Any], value: Any) -> str:
    """Reverse lookup: find the UI text for a stored value."""
    for text, stored in mapping.items():
        if stored == value:
            return text
    return next(iter(mapping))


class SettingsPage(BasePage):
    """All user preferences, grouped in cards."""

    def __init__(self, master, app: App) -> None:
        super().__init__(master, app)
        self._scale_job: str | None = None
        self._decimals_job: str | None = None

        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent", corner_radius=0)
        self.scroll.pack(fill="both", expand=True)
        self.scroll.grid_columnconfigure(0, weight=1)
        style.title_label(self.scroll, "Settings").grid(row=0, column=0, sticky="w", pady=(0, 14))
        self._next_row = 1

        self._build_appearance()
        self._build_numbers()
        self._build_conversion()
        self._build_history()
        self._build_currency()
        self._build_data()
        self._build_about()
        self.sync_from_settings()

    # ------------------------------------------------------------ helpers
    def _section(self, title: str, emoji: str) -> ctk.CTkFrame:
        """Create a card with a heading and return it."""
        card = style.card(self.scroll)
        card.grid(row=self._next_row, column=0, sticky="ew", pady=(0, 14), padx=(0, 8))
        card.grid_columnconfigure(0, weight=1)
        self._next_row += 1
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.grid(row=0, column=0, columnspan=2, sticky="ew", padx=20, pady=(16, 6))
        image = icons.emoji_image(emoji, 20)
        ctk.CTkLabel(head, text="" if image else emoji, image=image).pack(side="left", padx=(0, 8))
        style.section_label(head, title).pack(side="left")
        card.rows = 1  # type: ignore[attr-defined]  # simple counter stored on the widget
        return card

    def _row(self, card: ctk.CTkFrame, title: str, description: str,
             make_control: Callable[[ctk.CTkFrame], ctk.CTkBaseClass]) -> Any:
        """Add "title + description on the left, control on the right" to a card."""
        row = card.rows  # type: ignore[attr-defined]
        card.rows += 1   # type: ignore[attr-defined]
        text = ctk.CTkFrame(card, fg_color="transparent")
        text.grid(row=row, column=0, sticky="ew", padx=20, pady=8)
        ctk.CTkLabel(text, text=title, font=style.font(14), text_color=style.TEXT, anchor="w",
                     height=20).pack(anchor="w")
        if description:
            style.muted_label(text, description, size=12, height=16).pack(anchor="w")
        holder = ctk.CTkFrame(card, fg_color="transparent")
        holder.grid(row=row, column=1, sticky="e", padx=20, pady=8)
        control = make_control(holder)
        control.pack(side="right")
        return control

    def _finish(self, card: ctk.CTkFrame) -> None:
        """Add bottom padding to a card (an empty grid row with a minimum height)."""
        card.grid_rowconfigure(card.rows, minsize=10)  # type: ignore[attr-defined]

    def _set(self, name: str) -> Callable[[Any], None]:
        """Return a callback that saves a widget's value into setting ``name``."""
        return lambda value: self.app.settings.set(name, value)

    # ------------------------------------------------------------- sections
    def _build_appearance(self) -> None:
        card = self._section("Appearance", "🎨")
        self.appearance = self._row(card, "Mode", "Light, dark, or follow Windows",
                                    lambda m: ctk.CTkSegmentedButton(m, values=APPEARANCES,
                                                                     command=self._set("appearance")))
        self.theme = self._row(card, "Accent colour", "Colour of buttons and highlights",
                               lambda m: ctk.CTkOptionMenu(m, values=list(THEME_NAMES), width=170,
                                                           command=lambda t: self.app.settings.set("theme", THEME_NAMES[t])))

        def scaling_control(master: ctk.CTkFrame) -> ctk.CTkFrame:
            frame = ctk.CTkFrame(master, fg_color="transparent")
            self.scaling_value = ctk.CTkLabel(frame, text="", width=48, font=style.font(13, "bold"))
            self.scaling_value.pack(side="right", padx=(10, 0))
            # 80..150 in steps of 5 -> 14 steps.
            self.scaling = ctk.CTkSlider(frame, from_=80, to=150, number_of_steps=14, width=200,
                                         command=self._on_scaling_moved)
            self.scaling.pack(side="right")
            return frame

        self._row(card, "UI scaling", "Make everything bigger or smaller (80–150%)", scaling_control)
        self._finish(card)

    def _build_numbers(self) -> None:
        card = self._section("Numbers", "🔢")

        def decimals_control(master: ctk.CTkFrame) -> ctk.CTkFrame:
            frame = ctk.CTkFrame(master, fg_color="transparent")
            self.decimals_value = ctk.CTkLabel(frame, text="", width=48, font=style.font(13, "bold"))
            self.decimals_value.pack(side="right", padx=(10, 0))
            self.decimals = ctk.CTkSlider(frame, from_=0, to=10, number_of_steps=10, width=200,
                                          command=self._on_decimals_moved)
            self.decimals.pack(side="right")
            return frame

        self._row(card, "Decimal places", "Maximum digits after the decimal point", decimals_control)
        self.scientific = self._row(card, "Scientific notation", "Use 1.5e+15 style for very large or tiny numbers",
                                    lambda m: ctk.CTkSwitch(m, text="", width=46,
                                                            command=lambda: self.app.settings.set(
                                                                "scientific", bool(self.scientific.get()))))
        self.thousands = self._row(card, "Thousands separator", "Show 1,234,567 instead of 1234567",
                                   lambda m: ctk.CTkSwitch(m, text="", width=46,
                                                           command=lambda: self.app.settings.set(
                                                               "thousands_separator", bool(self.thousands.get()))))
        self.preview = self._row(card, "Preview", "", lambda m: ctk.CTkLabel(m, text="", font=style.font(13, "bold"),
                                                                             text_color=style.accent()))
        self._finish(card)

    def _build_conversion(self) -> None:
        card = self._section("Conversion", "🔁")
        self.default_category = self._row(
            card, "Default category", "Category selected when the app starts",
            lambda m: ctk.CTkOptionMenu(m, values=list(self.app.categories), width=170, dynamic_resizing=False,
                                        command=self._set("default_category")))
        self.live = self._row(card, "Live conversion", "Update the result while you type (off = Convert button)",
                              lambda m: ctk.CTkSwitch(m, text="", width=46,
                                                      command=lambda: self.app.settings.set(
                                                          "live_conversion", bool(self.live.get()))))
        self._finish(card)

    def _build_history(self) -> None:
        card = self._section("History", "🕘")
        self.save_history = self._row(card, "Save history", "Keep a list of your conversions",
                                      lambda m: ctk.CTkSwitch(m, text="", width=46,
                                                              command=lambda: self.app.settings.set(
                                                                  "save_history", bool(self.save_history.get()))))
        self.max_history = self._row(card, "Maximum entries", "Older conversions are removed automatically",
                                     lambda m: ctk.CTkOptionMenu(m, values=HISTORY_LIMITS, width=110,
                                                                 command=lambda v: self.app.settings.set(
                                                                     "max_history", int(v))))
        self._finish(card)

    def _build_currency(self) -> None:
        card = self._section("Currency", "💱")
        self.base_currency = self._row(card, "Base currency", "Pre-selected “from” currency",
                                       lambda m: ctk.CTkOptionMenu(m, values=self._currency_codes(), width=110,
                                                                   command=self._set("base_currency")))
        self.refresh_interval = self._row(card, "Auto-refresh", "How often to download new exchange rates",
                                          lambda m: ctk.CTkOptionMenu(m, values=list(REFRESH_NAMES), width=150,
                                                                      command=lambda t: self.app.settings.set(
                                                                          "currency_refresh_hours", REFRESH_NAMES[t])))

        def refresh_control(master: ctk.CTkFrame) -> ctk.CTkFrame:
            frame = ctk.CTkFrame(master, fg_color="transparent")
            self.refresh_button = ctk.CTkButton(frame, text="↻  Refresh rates", width=140,
                                                command=lambda: self.app.refresh_rates(manual=True))
            self.refresh_button.pack(side="right")
            return frame

        self._row(card, "Exchange rates", "Source: open.er-api.com (free, updated daily)", refresh_control)
        self.rates_status = style.muted_label(card, "", size=12)
        self.rates_status.grid(row=card.rows, column=0, columnspan=2, sticky="w", padx=20, pady=(0, 14))  # type: ignore[attr-defined]
        card.rows += 1  # type: ignore[attr-defined]

    def _build_data(self) -> None:
        card = self._section("Data & reset", "🗂️")
        self._row(card, "Data folder", str(data_dir()),
                  lambda m: style.ghost_button(m, "Open folder", lambda: os.startfile(data_dir()), width=110))
        self._row(card, "Reset all settings", "Restore every setting to its default value",
                  lambda m: ctk.CTkButton(m, text="Reset to defaults", width=150, fg_color=style.DANGER_BTN,
                                          hover_color=style.DANGER_HOVER, command=self._reset))
        self._finish(card)

    def _build_about(self) -> None:
        card = self._section("About", "ℹ️")
        body = ctk.CTkFrame(card, fg_color="transparent")
        body.grid(row=card.rows, column=0, columnspan=2, sticky="ew", padx=20, pady=(4, 18))  # type: ignore[attr-defined]
        logo = icons.app_logo(56)
        ctk.CTkLabel(body, text="", image=logo).pack(side="left", padx=(0, 16))
        text = ctk.CTkFrame(body, fg_color="transparent")
        text.pack(side="left", fill="x")
        ctk.CTkLabel(text, text=f"{APP_DISPLAY_NAME}  ·  version {APP_VERSION}", font=style.font(15, "bold"),
                     text_color=style.TEXT, anchor="w").pack(anchor="w")
        style.muted_label(text, "A fast, friendly converter for 13 categories of units, with live currency "
                                "rates, history and favorites. Built with Python and CustomTkinter.",
                          size=12, wraplength=560, justify="left").pack(anchor="w")

    # ------------------------------------------------------------- behaviour
    def _currency_codes(self) -> list[str]:
        category = self.app.categories.get(CURRENCY)
        return [unit.symbol for unit in category.units] if category else ["USD"]

    def _on_scaling_moved(self, value: float) -> None:
        percent = int(round(value))
        self.scaling_value.configure(text=f"{percent}%")
        # Rescaling every widget is slow, so wait until the slider stops moving.
        if self._scale_job is not None:
            self.after_cancel(self._scale_job)
        self._scale_job = self.after(450, lambda: self.app.settings.set("ui_scaling", percent))

    def _on_decimals_moved(self, value: float) -> None:
        decimals = int(round(value))
        self.decimals_value.configure(text=str(decimals))
        if self._decimals_job is not None:
            self.after_cancel(self._decimals_job)
        self._decimals_job = self.after(120, lambda: self.app.settings.set("decimals", decimals))

    def _reset(self) -> None:
        if ask_confirm(self.app, "Reset all settings?",
                       "Every setting goes back to its default value. Your history and favorites are not affected.",
                       confirm_text="Reset"):
            self.app.settings.reset()
            self.app.toast("Settings restored to defaults", kind="success")

    def _update_preview(self) -> None:
        options = self.app.format_options()
        samples = [1234567.891234, 0.000000123456]
        self.preview.configure(text="     ".join(format_number(x, options) for x in samples))

    def sync_from_settings(self) -> None:
        """Make every control show the current settings (e.g. after a reset)."""
        s = self.app.settings
        self.appearance.set(s.get("appearance"))
        self.theme.set(_key_for(THEME_NAMES, s.get("theme")))
        self.scaling.set(s.get("ui_scaling"))
        self.scaling_value.configure(text=f"{s.get('ui_scaling')}%")
        self.decimals.set(s.get("decimals"))
        self.decimals_value.configure(text=str(s.get("decimals")))
        # select()/deselect() change a switch without running its command.
        for switch, name in ((self.scientific, "scientific"), (self.thousands, "thousands_separator"),
                             (self.live, "live_conversion"), (self.save_history, "save_history")):
            switch.select() if s.get(name) else switch.deselect()
        default = s.get("default_category")
        self.default_category.set(default if default in self.app.categories else "Length")
        max_history = str(s.get("max_history"))
        if max_history not in HISTORY_LIMITS:
            self.max_history.configure(values=sorted({*HISTORY_LIMITS, max_history}, key=int))
        self.max_history.set(max_history)
        self.base_currency.set(s.get("base_currency"))
        self.refresh_interval.set(_key_for(REFRESH_NAMES, s.get("currency_refresh_hours")))
        self._update_preview()
        self._update_rates()

    def _update_rates(self) -> None:
        self.rates_status.configure(text=self.app.rates_status_text())
        self.refresh_button.configure(state="disabled" if self.app.rates_loading else "normal")

    def on_event(self, event: str) -> None:
        if event == "settings":
            self.sync_from_settings()
        elif event == "rates":
            self.base_currency.configure(values=self._currency_codes())
            self._update_rates()
