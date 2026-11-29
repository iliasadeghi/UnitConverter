"""Entry point: ``python main.py`` starts the Unit Converter."""

from __future__ import annotations

import os
import sys
import traceback


def _prepare_streams() -> None:
    """In a windowed .exe there is no console, so ``sys.stdout``/``sys.stderr`` are None.

    Some libraries call ``print`` or write warnings, which would crash with
    "'NoneType' object has no attribute 'write'". Pointing the streams at
    ``os.devnull`` (a "black hole" file) makes those writes harmless.
    """
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")


def _set_windows_app_id() -> None:
    """Give the process its own taskbar identity.

    Without this, Windows groups the window under "python.exe" when running
    from source and shows Python's icon in the taskbar instead of ours.
    """
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("UnitConverter.Desktop.App")
        except (AttributeError, OSError):
            pass


def main() -> None:
    """Create the main window and run the Tk event loop until it closes."""
    _prepare_streams()
    _set_windows_app_id()
    try:
        from app import App  # imported here so start-up errors are caught below
        app = App()
    except Exception:
        # Log the error and show a message box instead of silently disappearing.
        details = traceback.format_exc()
        try:
            from paths import data_dir
            (data_dir() / "error.log").write_text(details, encoding="utf-8")
        except OSError:
            pass
        try:
            from tkinter import messagebox
            messagebox.showerror("Unit Converter", f"The app couldn't start:\n\n{details[-1500:]}")
        except Exception:
            pass
        raise SystemExit(1)
    app.mainloop()


if __name__ == "__main__":
    main()
