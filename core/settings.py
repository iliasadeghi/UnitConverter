"""User settings: defaults, validation, saving, and change notifications.

The UI never edits the JSON file directly. It calls ``settings.set(...)``,
which validates the value, saves the file and then tells every
*subscriber* (a callback function) what changed. This "observer pattern"
is how a change on the Settings page updates the Converter page instantly,
without the two pages knowing about each other.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any, Callable

from core.storage import atomic_write_json, read_json

APPEARANCES = ["Light", "Dark", "System"]
# Built-in CustomTkinter themes plus our own custom one (assets/themes/sunset.json).
THEMES = ["blue", "green", "dark-blue", "sunset"]
REFRESH_INTERVALS_HOURS = [0, 1, 6, 12, 24]   # 0 = never refresh automatically


@dataclass
class AppSettings:
    """Every setting with its default value."""

    appearance: str = "System"
    theme: str = "blue"
    ui_scaling: int = 100               # percent, 80..150
    decimals: int = 4                   # 0..10
    scientific: bool = True             # scientific notation for huge/tiny numbers
    thousands_separator: bool = True
    default_category: str = "Length"
    live_conversion: bool = True
    save_history: bool = True
    max_history: int = 200
    base_currency: str = "USD"
    currency_refresh_hours: int = 12


# Valid ranges for numeric settings: name -> (min, max).
_RANGES: dict[str, tuple[int, int]] = {
    "ui_scaling": (80, 150),
    "decimals": (0, 10),
    "max_history": (10, 5000),
}
# Valid choices for text settings: name -> allowed values.
_CHOICES: dict[str, list[Any]] = {
    "appearance": APPEARANCES,
    "theme": THEMES,
    "currency_refresh_hours": REFRESH_INTERVALS_HOURS,
}

# Signature of a subscriber: receives the setting name and its new value.
Listener = Callable[[str, Any], None]


def sanitize(name: str, value: Any, default: Any) -> Any:
    """Return ``value`` if it's valid for setting ``name``, otherwise ``default``.

    This protects the app from a hand-edited or corrupted settings file.
    """
    # Note: bool is a subclass of int in Python, so check bool first.
    if isinstance(default, bool):
        return value if isinstance(value, bool) else default
    if isinstance(default, int):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return default
        value = int(value)
        if name in _RANGES:
            low, high = _RANGES[name]
            value = max(low, min(high, value))
    elif isinstance(default, str):
        if not isinstance(value, str) or not value:
            return default
    if name in _CHOICES and value not in _CHOICES[name]:
        return default
    return value


class SettingsManager:
    """Loads, validates, saves and broadcasts settings."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.values = AppSettings()
        self._listeners: list[Listener] = []
        self.load()
        if not self.path.exists():
            # First run: write the defaults so the file exists and can be inspected.
            try:
                self.save()
            except OSError:
                pass  # read-only folder: the app still works with in-memory settings

    def load(self) -> None:
        """Read settings from disk, keeping defaults for anything missing or invalid."""
        data = read_json(self.path, default={})
        if not isinstance(data, dict):
            data = {}
        defaults = AppSettings()
        for f in fields(AppSettings):
            default = getattr(defaults, f.name)
            setattr(self.values, f.name, sanitize(f.name, data.get(f.name, default), default))

    def save(self) -> None:
        """Write the current settings to disk."""
        atomic_write_json(self.path, asdict(self.values))

    def get(self, name: str) -> Any:
        """Return the current value of a setting."""
        return getattr(self.values, name)

    def set(self, name: str, value: Any) -> None:
        """Change one setting, save, and notify subscribers (only if it changed)."""
        default = getattr(AppSettings(), name)  # raises AttributeError for unknown names
        value = sanitize(name, value, default)
        if getattr(self.values, name) == value:
            return
        setattr(self.values, name, value)
        self.save()
        self._notify(name, value)

    def reset(self) -> None:
        """Restore every setting to its default and notify subscribers of each change."""
        defaults = AppSettings()
        changed = [f.name for f in fields(AppSettings) if getattr(self.values, f.name) != getattr(defaults, f.name)]
        self.values = defaults
        self.save()
        for name in changed:
            self._notify(name, getattr(defaults, name))

    def subscribe(self, listener: Listener) -> None:
        """Register a function to be called as ``listener(name, value)`` on every change."""
        self._listeners.append(listener)

    def unsubscribe(self, listener: Listener) -> None:
        """Stop calling a previously registered function."""
        if listener in self._listeners:
            self._listeners.remove(listener)

    def _notify(self, name: str, value: Any) -> None:
        # Iterate over a copy: a listener might unsubscribe itself while we loop.
        for listener in list(self._listeners):
            listener(name, value)
