"""The main window: sidebar navigation, shared services and app-wide events.

Every page receives a reference to this ``App`` object, which gives it access
to the shared services (settings, history, favorites, currency rates) and to
helpers such as :meth:`App.fmt`, :meth:`App.show_page` and :meth:`App.toast`.

Pages talk to each other indirectly through :meth:`App.broadcast`: for
example, after a conversion is saved the app broadcasts ``"history"`` and
every page that shows history refreshes itself.
"""

from __future__ import annotations

import queue
import threading
import time
import tkinter
import traceback
from datetime import datetime
from typing import Any, Callable

import customtkinter as ctk

from core.converter import FormatOptions, format_number
from core.currency import CurrencyService, RatesSnapshot
from core.settings import SettingsManager
from core.storage import FavoritesStore, HistoryEntry, HistoryStore
from core.units import CURRENCY, Category, all_categories, make_currency_category
from pages.base import BasePage
from pages.converter import ConverterPage
from pages.dashboard import DashboardPage
from pages.favorites import FavoritesPage
from pages.history import HistoryPage
from pages.settings import SettingsPage
from paths import APP_DISPLAY_NAME, data_dir, resource_path
from widgets import style
from widgets.sidebar import Sidebar

# (key, label, emoji) for each page, in sidebar order.
PAGES: list[tuple[str, str, str]] = [
    ("dashboard", "Dashboard", "🏠"),
    ("converter", "Converter", "🔁"),
    ("history", "History", "🕘"),
    ("favorites", "Favorites", "⭐"),
    ("settings", "Settings", "⚙️"),
]
PAGE_CLASSES: dict[str, type[BasePage]] = {
    "dashboard": DashboardPage,
    "converter": ConverterPage,
    "history": HistoryPage,
    "favorites": FavoritesPage,
    "settings": SettingsPage,
}

HISTORY_DELAY_MS = 1500  # wait this long after the last keystroke before saving to history


class HistoryRecorder:
    """Saves conversions to history without flooding it while the user types.

    With live conversion, typing "125" produces results for "1", "12" and
    "125". We only want the last one, so each new result *replaces* the
    pending one and restarts a short timer (this technique is called
    "debouncing"). When the timer fires, the latest conversion is saved.
    """

    def __init__(self, app: App) -> None:
        self.app = app
        self._pending: HistoryEntry | None = None
        self._job: str | None = None
        self._last_key: tuple | None = None

    def schedule(self, entry: HistoryEntry, immediate: bool = False) -> None:
        """Remember ``entry`` and save it after a pause (or now if ``immediate``)."""
        if self._job is not None:
            self.app.after_cancel(self._job)
            self._job = None
        self._pending = entry
        if immediate:
            self.flush()
        else:
            self._job = self.app.after(HISTORY_DELAY_MS, self.flush)

    def flush(self) -> None:
        """Save the pending conversion now (skipping exact repeats)."""
        self._job = None
        entry, self._pending = self._pending, None
        if entry is None:
            return
        key = (entry.category, entry.value, entry.from_unit, entry.to_unit)
        if key == self._last_key:
            return
        self._last_key = key
        try:
            self.app.history.record(entry, keep_in_history=bool(self.app.settings.get("save_history")))
        except OSError:
            self.app.toast("Couldn't save history (disk error).", kind="error")
            return
        self.app.broadcast("history")


class App(ctk.CTk):
    """The application window."""

    def __init__(self) -> None:
        folder = data_dir()
        self.settings = SettingsManager(folder / "settings.json")

        # Appearance, theme and scaling must be set BEFORE widgets are created.
        ctk.set_appearance_mode(self.settings.get("appearance"))
        self._load_theme()
        ctk.set_widget_scaling(self.settings.get("ui_scaling") / 100)

        super().__init__(fg_color=style.WINDOW_BG)
        self.title(APP_DISPLAY_NAME)
        self._set_icon()
        self._center_window(1220, 780)
        self.minsize(1000, 650)

        # Shared services.
        self.history = HistoryStore(folder / "history.json", max_entries=self.settings.get("max_history"))
        self.favorites = FavoritesStore(folder / "favorites.json")
        self.currency = CurrencyService(folder / "currency_cache.json")
        self.rates: RatesSnapshot | None = self.currency.load_cache()
        self.rates_error: str | None = None
        self.rates_loading = False
        self._last_rates_attempt = 0.0
        self.categories: dict[str, Category] = all_categories(
            self.rates.rates if self.rates else None, self.settings.get("base_currency"))
        self.history_recorder = HistoryRecorder(self)

        # Results from background threads arrive through this queue (see run_in_background).
        self._tasks: queue.Queue[tuple[Callable[[Any, BaseException | None], None], Any, BaseException | None]] = queue.Queue()
        self._toast_label: ctk.CTkLabel | None = None
        self._toast_job: str | None = None
        self.pages: dict[str, BasePage] = {}
        self.current_page: str | None = None

        self.settings.subscribe(self._on_setting_changed)
        self._build_ui("dashboard")

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(100, self._process_tasks)
        self.after(400, self._startup_rates)
        self.after(60_000, self._auto_refresh_tick)

    # ------------------------------------------------------------ window setup
    def _set_icon(self) -> None:
        icon = resource_path("assets/icon.ico")
        if icon.exists():
            try:
                self.iconbitmap(str(icon))
            except Exception:  # an icon problem should never stop the app
                pass

    def _center_window(self, width: int, height: int) -> None:
        # Shrink the starting size on small screens, then centre the window.
        width = min(width, self.winfo_screenwidth() - 80)
        height = min(height, self.winfo_screenheight() - 120)
        x = (self.winfo_screenwidth() - width) // 2
        y = max((self.winfo_screenheight() - height) // 2 - 30, 0)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _load_theme(self) -> None:
        """Load the accent colour theme chosen in settings."""
        name = self.settings.get("theme")
        if name == "sunset":
            path = resource_path("assets/themes/sunset.json")
            ctk.set_default_color_theme(str(path) if path.exists() else "blue")
        else:
            ctk.set_default_color_theme(name)

    def _build_ui(self, page: str) -> None:
        """Create (or re-create) the sidebar and all pages.

        CustomTkinter applies a colour theme only to widgets created *after*
        the theme is loaded, so changing the accent colour means rebuilding
        the widgets. Destroying and re-creating them takes a fraction of a
        second and avoids asking the user to restart the app.
        """
        self.focus_set()  # move keyboard focus off widgets we're about to destroy
        for child in self.winfo_children():
            child.destroy()
        self._toast_label = None
        self.pages = {}
        self.current_page = None

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.sidebar = Sidebar(self, self, PAGES)
        self.sidebar.grid(row=0, column=0, sticky="nsw")

        self.content = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)

        for key, page_class in PAGE_CLASSES.items():
            self.pages[key] = page_class(self.content, self)
        self.show_page(page)

    # -------------------------------------------------------------- navigation
    def show_page(self, key: str, **kwargs: Any) -> None:
        """Show one page and hide the others. ``kwargs`` are passed to the page's ``on_show``."""
        if self.current_page and self.current_page != key:
            self.pages[self.current_page].grid_remove()
        page = self.pages[key]
        page.grid(row=0, column=0, sticky="nsew", padx=style.PAD + 8, pady=(style.PAD, 0))
        self.current_page = key
        self.sidebar.set_active(key)
        page.on_show(**kwargs)

    def open_in_converter(self, category: str, from_unit: str | None = None, to_unit: str | None = None,
                          value: float | str | None = None) -> None:
        """Jump to the Converter page with a category, unit pair and (optionally) a value."""
        if isinstance(value, float):
            value = format_number(value, FormatOptions(decimals=10, scientific=True, thousands_separator=False))
        self.show_page("converter", category=category, from_unit=from_unit, to_unit=to_unit, value=value)

    def broadcast(self, event: str) -> None:
        """Tell every page that something changed (``"history"``, ``"rates"``, ``"format"``...)."""
        for page in self.pages.values():
            page.on_event(event)
        if event == "rates":
            self.sidebar.update_rates()

    # ----------------------------------------------------------------- helpers
    def format_options(self) -> FormatOptions:
        """Number formatting options from the current settings."""
        return FormatOptions(decimals=self.settings.get("decimals"),
                             scientific=self.settings.get("scientific"),
                             thousands_separator=self.settings.get("thousands_separator"))

    def fmt(self, value: float) -> str:
        """Format a number according to the user's settings."""
        return format_number(value, self.format_options())

    def unit_symbol(self, category: str, label: str) -> str:
        """Short symbol for a unit label (falls back to the label if unknown)."""
        cat = self.categories.get(category)
        if cat is not None and cat.has(label):
            return cat.get(label).symbol
        return label

    def category_icon(self, category: str) -> str:
        """Emoji of a category (a ruler for Length, etc.)."""
        cat = self.categories.get(category)
        return cat.icon if cat else "❔"

    def toast(self, message: str, kind: str = "info", duration_ms: int = 2400) -> None:
        """Show a small temporary message at the bottom of the window."""
        colors = {"info": ("#1F2937", "#E5E7EB"), "success": style.SUCCESS, "error": style.ERROR}
        text_colors = {"info": ("#FFFFFF", "#111827")}
        if self._toast_label is None or not self._toast_label.winfo_exists():
            self._toast_label = ctk.CTkLabel(self, text="", corner_radius=10, height=38, font=style.font(13, "bold"))
        self._toast_label.configure(text=f"   {message}   ", fg_color=colors.get(kind, colors["info"]),
                                    text_color=text_colors.get(kind, ("#FFFFFF", "#111827")))
        # place() positions a widget on top of everything else, at relative coordinates.
        self._toast_label.place(relx=0.5, rely=1.0, y=-26, anchor="s", x=110)
        self._toast_label.lift()
        if self._toast_job is not None:
            self.after_cancel(self._toast_job)
        self._toast_job = self.after(duration_ms, self._hide_toast)

    def _hide_toast(self) -> None:
        self._toast_job = None
        if self._toast_label is not None and self._toast_label.winfo_exists():
            self._toast_label.place_forget()

    # ------------------------------------------------------ background threads
    def run_in_background(self, work: Callable[[], Any], on_done: Callable[[Any, BaseException | None], None]) -> None:
        """Run ``work()`` on a worker thread, then call ``on_done(result, error)`` on the UI thread.

        Tk is not thread-safe: only the main thread may touch widgets. So the
        worker never calls ``on_done`` itself. It puts the result in a queue,
        and :meth:`_process_tasks` (which runs on the main thread every 100 ms)
        takes it out and calls ``on_done`` safely.
        """
        def worker() -> None:
            try:
                result, error = work(), None
            except BaseException as exc:  # pass every error back to the UI thread
                result, error = None, exc
            self._tasks.put((on_done, result, error))

        threading.Thread(target=worker, daemon=True).start()

    def _process_tasks(self) -> None:
        try:
            while True:
                on_done, result, error = self._tasks.get_nowait()
                on_done(result, error)
        except queue.Empty:
            pass
        self.after(100, self._process_tasks)

    # --------------------------------------------------------- currency rates
    def refresh_rates(self, manual: bool = False) -> None:
        """Download fresh exchange rates in the background."""
        if self.rates_loading:
            return
        self.rates_loading = True
        self._last_rates_attempt = time.time()
        self.broadcast("rates")  # pages show "Updating…"
        self.run_in_background(self.currency.get_rates,
                               lambda snapshot, error: self._on_rates_done(snapshot, error, manual))

    def _on_rates_done(self, snapshot: RatesSnapshot | None, error: BaseException | None, manual: bool) -> None:
        self.rates_loading = False
        if error is not None or snapshot is None:
            self.rates_error = str(error) if error else "Unknown error"
            if manual:
                self.toast("Couldn't download rates. Check your internet connection.", kind="error", duration_ms=3500)
        else:
            self.rates = snapshot
            self.rates_error = snapshot.error
            self._rebuild_currency()
            if manual:
                if snapshot.error:
                    self.toast("You're offline: using the last saved rates.", kind="error", duration_ms=3500)
                else:
                    self.toast("Exchange rates updated", kind="success")
        self.broadcast("rates")

    def _rebuild_currency(self) -> None:
        rates = self.rates.rates if self.rates else {"USD": 1.0}
        self.categories[CURRENCY] = make_currency_category(rates, self.settings.get("base_currency"))

    def rates_status_text(self, short: bool = False) -> str:
        """Human-readable status of the exchange rates, for the UI."""
        if self.rates_loading:
            return "Updating exchange rates…"
        if self.rates is None:
            return "Exchange rates not downloaded yet" + (" (offline)" if self.rates_error else "")
        text = f"Rates last updated: {self.rates.updated_text}"
        if self.rates_error:
            text += "\n(offline, using saved rates)" if short else " (offline, using saved rates)"
        return text

    def _refresh_interval_seconds(self) -> int:
        return int(self.settings.get("currency_refresh_hours")) * 3600

    def _startup_rates(self) -> None:
        interval = self._refresh_interval_seconds()
        if self.rates is None or (interval and self.rates.age_seconds() >= interval):
            self.refresh_rates()

    def _auto_refresh_tick(self) -> None:
        """Runs every minute and refreshes the rates when they are older than the chosen interval."""
        interval = self._refresh_interval_seconds()
        if not self.rates_loading:
            if self.rates is None and time.time() - self._last_rates_attempt > 300:
                self.refresh_rates()        # no rates at all: retry every 5 minutes
            elif self.rates is not None and interval and self.rates.age_seconds() >= interval:
                self.refresh_rates()
        self.after(60_000, self._auto_refresh_tick)

    # --------------------------------------------------------------- settings
    def _on_setting_changed(self, name: str, value: Any) -> None:
        """Apply a changed setting immediately."""
        if name == "appearance":
            ctk.set_appearance_mode(value)
            if value == "System":
                # For "System", CustomTkinter only switches on its next 30 ms poll.
                # Applying it now keeps it from racing with a theme rebuild (e.g. on "Reset").
                ctk.AppearanceModeTracker.init_appearance_mode()
        elif name == "theme":
            self._load_theme()
            # Rebuild a moment later: we are inside the callback of a widget that is about to be destroyed.
            self.after(60, lambda: self._build_ui(self.current_page or "settings"))
        elif name == "ui_scaling":
            ctk.set_widget_scaling(value / 100)
        elif name in ("decimals", "scientific", "thousands_separator"):
            self.broadcast("format")
        elif name == "live_conversion":
            self.broadcast("live")
        elif name == "max_history":
            self.history.set_max_entries(value)
            self.broadcast("history")
        elif name == "base_currency":
            self._rebuild_currency()
            self.broadcast("rates")
        self.broadcast("settings")

    # ------------------------------------------------------- errors / closing
    def report_callback_exception(self, exc: type[BaseException], val: BaseException, tb: Any) -> None:
        """Called by Tk when a button/callback raises an error.

        The default prints to the console, which doesn't exist in a windowed
        .exe. We log it to a file and show a friendly message instead, so
        the app keeps running.
        """
        try:
            with open(data_dir() / "error.log", "a", encoding="utf-8") as log:
                log.write(f"\n--- {datetime.now().isoformat(timespec='seconds')} ---\n")
                log.write("".join(traceback.format_exception(exc, val, tb)))
        except OSError:
            pass
        # A delayed callback aimed at a widget destroyed by a theme rebuild is harmless: don't alarm the user.
        if isinstance(val, tkinter.TclError) and "bad window path name" in str(val):
            return
        try:
            self.toast("Something went wrong. Details were saved to error.log.", kind="error", duration_ms=4000)
        except Exception:
            pass

    def _on_close(self) -> None:
        self.history_recorder.flush()  # don't lose a conversion that was waiting to be saved
        self.destroy()
