"""The navigation sidebar on the left of the window."""

from __future__ import annotations

from typing import TYPE_CHECKING

import customtkinter as ctk

from paths import APP_DISPLAY_NAME, APP_VERSION
from widgets import icons, style

if TYPE_CHECKING:
    from app import App


class Sidebar(ctk.CTkFrame):
    """Logo, one button per page, and the currency-rates status at the bottom."""

    def __init__(self, master, app: App, pages: list[tuple[str, str, str]]) -> None:
        super().__init__(master, width=220, corner_radius=0, fg_color=style.SIDEBAR_BG)
        self.app = app
        self.pack_propagate(False)  # keep our fixed width instead of shrinking to the content
        self.buttons: dict[str, ctk.CTkButton] = {}

        logo = ctk.CTkFrame(self, fg_color="transparent")
        logo.pack(fill="x", padx=18, pady=(22, 26))
        ctk.CTkLabel(logo, text="", image=icons.app_logo(36)).pack(side="left")
        names = ctk.CTkFrame(logo, fg_color="transparent")
        names.pack(side="left", padx=(10, 0))
        ctk.CTkLabel(names, text=APP_DISPLAY_NAME, font=style.font(16, "bold"), text_color=style.TEXT,
                     anchor="w", height=20).pack(anchor="w")
        style.muted_label(names, f"Version {APP_VERSION}", size=11, height=16).pack(anchor="w")

        for key, label, emoji in pages:
            button = ctk.CTkButton(
                self, text=f"  {label}", image=icons.emoji_image(emoji, 20), compound="left", anchor="w",
                height=42, corner_radius=10, font=style.font(14), fg_color="transparent",
                text_color=style.TEXT, hover_color=style.HOVER_BG,
                # "key=key" freezes the current value; without it every button would open the last page.
                command=lambda key=key: app.show_page(key),
            )
            button.pack(fill="x", padx=12, pady=3)
            self.buttons[key] = button

        # Spacer pushes the status text to the bottom.
        ctk.CTkFrame(self, fg_color="transparent").pack(fill="both", expand=True)

        status = ctk.CTkFrame(self, fg_color="transparent")
        status.pack(fill="x", padx=18, pady=(0, 18))
        image = icons.emoji_image("💱", 16)
        ctk.CTkLabel(status, text="" if image else "💱", image=image).pack(side="left", anchor="n", padx=(0, 6))
        self.rates_label = style.muted_label(status, "", size=11, wraplength=160, justify="left")
        self.rates_label.pack(side="left", fill="x")
        self.update_rates()

    def set_active(self, key: str) -> None:
        """Highlight the button of the page being shown."""
        for name, button in self.buttons.items():
            if name == key:
                button.configure(fg_color=style.accent(), hover_color=style.accent_hover(),
                                 text_color=("#FFFFFF", "#FFFFFF"), font=style.font(14, "bold"))
            else:
                button.configure(fg_color="transparent", hover_color=style.HOVER_BG,
                                 text_color=style.TEXT, font=style.font(14))

    def update_rates(self) -> None:
        """Refresh the small currency status text."""
        self.rates_label.configure(text=self.app.rates_status_text(short=True))
