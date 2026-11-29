"""Colourful emoji icons rendered as images.

Tk 8.6 draws emoji in text as small black-and-white glyphs (or empty boxes).
To get proper colour icons we draw each emoji ourselves with Pillow, using
Windows' "Segoe UI Emoji" font, and wrap the picture in a ``CTkImage``.
Results are cached, so each emoji is only drawn once.

If the font isn't available (e.g. on Linux), ``emoji_image`` returns None
and callers fall back to plain text.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFont

from paths import resource_path

_RENDER_SIZE = 128  # draw big, then let CTkImage scale down: stays sharp on high-DPI screens


def _emoji_font_path() -> Path | None:
    windir = os.environ.get("WINDIR", r"C:\Windows")
    path = Path(windir) / "Fonts" / "seguiemj.ttf"
    return path if path.exists() else None


@lru_cache(maxsize=None)
def _emoji_font() -> ImageFont.FreeTypeFont | None:
    path = _emoji_font_path()
    if path is None:
        return None
    try:
        return ImageFont.truetype(str(path), 109)  # 109 px is a native size for this font
    except OSError:
        return None


@lru_cache(maxsize=None)
def _render(emoji: str) -> Image.Image | None:
    """Draw one emoji onto a transparent square image."""
    font = _emoji_font()
    if font is None:
        return None
    # U+FE0F ("variation selector 16") asks for the colour version of some
    # symbols. Without a text-shaping library Pillow would draw it as an empty
    # box, so we remove it; the colour font draws them in colour anyway.
    emoji = emoji.replace("\ufe0f", "")
    canvas = Image.new("RGBA", (180, 180), (0, 0, 0, 0))
    ImageDraw.Draw(canvas).text((10, 10), emoji, font=font, embedded_color=True)
    box = canvas.getbbox()  # the smallest rectangle containing non-transparent pixels
    if box is None:
        return None
    glyph = canvas.crop(box)
    # Centre the glyph on a square canvas so every icon has the same shape.
    side = max(glyph.size)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(glyph, ((side - glyph.width) // 2, (side - glyph.height) // 2))
    return square.resize((_RENDER_SIZE, _RENDER_SIZE), Image.LANCZOS)


@lru_cache(maxsize=None)
def emoji_image(emoji: str, size: int = 24) -> ctk.CTkImage | None:
    """Return a CTkImage of ``emoji`` displayed at ``size`` x ``size`` pixels, or None."""
    picture = _render(emoji)
    if picture is None:
        return None
    return ctk.CTkImage(light_image=picture, dark_image=picture, size=(size, size))


@lru_cache(maxsize=None)
def app_logo(size: int = 32) -> ctk.CTkImage | None:
    """The app icon (assets/icon.png) as a CTkImage, or None if it is missing."""
    path = resource_path("assets/icon.png")
    if not path.exists():
        return None
    picture = Image.open(path).convert("RGBA")
    return ctk.CTkImage(light_image=picture, dark_image=picture, size=(size, size))
