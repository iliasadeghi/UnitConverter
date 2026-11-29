"""A small modal "Are you sure?" dialog that matches the app's style."""

from __future__ import annotations

import customtkinter as ctk

from paths import resource_path
from widgets import style


class ConfirmDialog(ctk.CTkToplevel):
    """Modal yes/no dialog. Use the :func:`ask_confirm` helper instead of this class directly."""

    def __init__(self, parent: ctk.CTk, title: str, message: str, confirm_text: str, danger: bool) -> None:
        super().__init__(parent)
        self.result = False
        self.title(title)
        self.resizable(False, False)
        self.configure(fg_color=style.CARD_BG)
        self.transient(parent)  # stay on top of the main window, no own taskbar button

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24, pady=(22, 18))
        ctk.CTkLabel(body, text=title, font=style.font(17, "bold"), text_color=style.TEXT,
                     anchor="w").pack(fill="x")
        ctk.CTkLabel(body, text=message, font=style.font(13), text_color=style.MUTED, anchor="w",
                     justify="left", wraplength=340).pack(fill="x", pady=(8, 20))

        buttons = ctk.CTkFrame(body, fg_color="transparent")
        buttons.pack(fill="x")
        confirm_colors = dict(fg_color=style.DANGER_BTN, hover_color=style.DANGER_HOVER) if danger else {}
        ctk.CTkButton(buttons, text=confirm_text, width=110, height=34, command=self._confirm,
                      **confirm_colors).pack(side="right")
        style.ghost_button(buttons, "Cancel", self._cancel, width=90, height=34).pack(side="right", padx=(0, 10))

        self.bind("<Escape>", lambda _e: self._cancel())
        self.bind("<Return>", lambda _e: self._confirm())
        self.protocol("WM_DELETE_WINDOW", self._cancel)

        # Centre over the parent window.
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_width()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")

        # CTkToplevel sets its own icon ~200 ms after opening, so we set ours a bit later.
        icon = resource_path("assets/icon.ico")
        if icon.exists():
            self.after(250, lambda: self.iconbitmap(str(icon)))

        # grab_set makes the dialog "modal": clicks on the main window are ignored until it closes.
        self.after(10, self._grab)

    def _grab(self) -> None:
        try:
            self.grab_set()
            self.focus_force()
        except Exception:  # the window may already be gone if closed very quickly
            pass

    def _confirm(self) -> None:
        self.result = True
        self.destroy()

    def _cancel(self) -> None:
        self.result = False
        self.destroy()


def ask_confirm(parent: ctk.CTk, title: str, message: str, confirm_text: str = "Confirm",
                danger: bool = True) -> bool:
    """Show a modal confirmation dialog and return True if the user confirmed.

    ``wait_window`` runs a local event loop until the dialog is destroyed, so
    this function "blocks" like a normal function call while the rest of the
    UI keeps redrawing.
    """
    dialog = ConfirmDialog(parent, title, message, confirm_text, danger)
    parent.wait_window(dialog)
    return dialog.result
