"""Helpers for locating files, whether we run from source or as a frozen .exe.

Two kinds of files matter to the app:

* **Bundled resources** (icon, custom theme JSON). These ship *with* the app.
  When PyInstaller builds a ``--onefile`` exe, it packs them inside the exe
  and, at start-up, unpacks them into a temporary folder. PyInstaller stores
  that folder's path in ``sys._MEIPASS``. From source, they are simply next
  to this file.

* **User data** (settings, history, favorites, currency cache). These must
  survive app updates and must be writable, so they live in
  ``%APPDATA%\\UnitConverter`` and never next to the exe (Program Files is
  read-only for normal users, and the onefile temp folder is deleted on exit).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "UnitConverter"
APP_DISPLAY_NAME = "Unit Converter"
APP_VERSION = "1.0.0"


def is_frozen() -> bool:
    """Return True when running inside a PyInstaller-built executable."""
    return getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")


def resource_path(relative: str | os.PathLike[str]) -> Path:
    """Return the absolute path of a bundled resource such as ``assets/icon.ico``.

    ``sys._MEIPASS`` only exists in a frozen app, so ``getattr`` with a default
    lets the same line work in both situations.
    """
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative


def data_dir() -> Path:
    """Return (and create if needed) the folder where user data is stored.

    The environment variable ``UNITCONVERTER_DATA_DIR`` can override the
    location. Tests use it so they never touch your real settings.
    """
    override = os.environ.get("UNITCONVERTER_DATA_DIR")
    if override:
        folder = Path(override)
    else:
        appdata = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        folder = Path(appdata) / APP_NAME
    folder.mkdir(parents=True, exist_ok=True)
    return folder
