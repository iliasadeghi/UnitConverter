"""Shared colours and fonts, so every page looks consistent.

CustomTkinter colours can be a *pair* ``(light_mode_colour, dark_mode_colour)``.
The library automatically picks the right one when the appearance mode
changes, so we never have to recolour widgets ourselves.
"""

from __future__ import annotations

from functools import lru_cache

import customtkinter as ctk

Color = str | tuple[str, str]

WINDOW_BG: Color = ("#F3F4F7", "#16181C")
SIDEBAR_BG: Color = ("#E7E9EE", "#1D2025")
CARD_BG: Color = ("#FFFFFF", "#22262C")
CARD_BORDER: Color = ("#E1E4EA", "#2D3239")
FIELD_BG: Color = ("#F4F5F8", "#2B3037")
HOVER_BG: Color = ("#EEF0F4", "#2A2F36")
TEXT: Color = ("#1F2328", "#E6E8EB")
MUTED: Color = ("#6B7280", "#9AA3AF")
ERROR: Color = ("#DC2626", "#F87171")
SUCCESS: Color = ("#15803D", "#4ADE80")
DANGER_BTN: Color = ("#DC2626", "#B91C1C")
DANGER_HOVER: Color = ("#B91C1C", "#991B1B")
STAR: Color = ("#D97706", "#FBBF24")

CARD_RADIUS = 14
PAD = 20  # standard outer padding in pixels


def accent() -> Color:
    """The current theme's accent colour (the colour of normal buttons)."""
    return ctk.ThemeManager.theme["CTkButton"]["fg_color"]


def accent_hover() -> Color:
    """The current theme's button hover colour."""
    return ctk.ThemeManager.theme["CTkButton"]["hover_color"]


def entry_border() -> Color:
    """Default entry border colour of the current theme."""
    return ctk.ThemeManager.theme["CTkEntry"]["border_color"]


@lru_cache(maxsize=None)
def font(size: int = 13, weight: str = "normal") -> ctk.CTkFont:
    """Return a (cached) font of the given size and weight.

    ``lru_cache`` remembers results, so asking for ``font(20, "bold")`` twice
    returns the same object instead of creating a new Tk font each time.
    Fonts can only be created after the main window exists.
    """
    return ctk.CTkFont(size=size, weight=weight)


def card(master, **kwargs) -> ctk.CTkFrame:
    """A white (or dark) rounded panel with a subtle border."""
    options = dict(fg_color=CARD_BG, corner_radius=CARD_RADIUS, border_width=1, border_color=CARD_BORDER)
    options.update(kwargs)
    return ctk.CTkFrame(master, **options)


def title_label(master, text: str, size: int = 26) -> ctk.CTkLabel:
    """A big bold heading."""
    return ctk.CTkLabel(master, text=text, font=font(size, "bold"), text_color=TEXT, anchor="w")


def section_label(master, text: str) -> ctk.CTkLabel:
    """A heading used at the top of a card."""
    return ctk.CTkLabel(master, text=text, font=font(16, "bold"), text_color=TEXT, anchor="w")


def muted_label(master, text: str = "", size: int = 12, **kwargs) -> ctk.CTkLabel:
    """Small grey helper text."""
    kwargs.setdefault("anchor", "w")
    return ctk.CTkLabel(master, text=text, font=font(size), text_color=MUTED, **kwargs)


def ghost_button(master, text: str, command, width: int = 100, **kwargs) -> ctk.CTkButton:
    """A low-emphasis button: transparent with a border."""
    options = dict(text=text, command=command, width=width, height=32, fg_color="transparent",
                   border_width=1, border_color=CARD_BORDER, text_color=TEXT, hover_color=HOVER_BG)
    options.update(kwargs)
    return ctk.CTkButton(master, **options)
