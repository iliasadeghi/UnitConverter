"""Generate the app icon and the custom "sunset" colour theme.

Run from the project folder:  python tools/make_assets.py

* ``assets/icon.ico`` / ``assets/icon.png``: a rounded square with a gradient
  and two arrows (⇄), drawn with Pillow. We draw at 4x size and shrink the
  image at the end: that's a cheap way to get smooth (anti-aliased) edges.
* ``assets/themes/sunset.json``: a copy of CustomTkinter's built-in blue
  theme with the blue accent colours swapped for warm orange ones.
"""

from __future__ import annotations

import json
from pathlib import Path

import customtkinter
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

# Blue theme colour -> sunset replacement.
SUNSET_COLOURS = {
    "#3B8ED0": "#F26B3A",
    "#1F6AA5": "#E0592A",
    "#36719F": "#D9532A",
    "#144870": "#B23F18",
    "#27577D": "#9C3714",
    "#203A4F": "#6E2A12",
}


def make_icon(size: int = 256, supersample: int = 4) -> Image.Image:
    """Draw the icon and return it as an RGBA image of ``size`` x ``size``."""
    big = size * supersample
    s = big / 256  # scale factor so coordinates below can be written for a 256px icon

    # 1) Diagonal gradient from blue (top-left) to violet (bottom-right).
    start, end = (59, 130, 246), (139, 92, 246)
    gradient = Image.new("RGBA", (big, big))
    pixels = gradient.load()
    for y in range(big):
        for x in range(big):
            t = (x + y) / (2 * big - 2)
            pixels[x, y] = tuple(round(a + (b - a) * t) for a, b in zip(start, end)) + (255,)

    # 2) Cut it into a rounded square using a mask.
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).rounded_rectangle((8 * s, 8 * s, 248 * s, 248 * s), radius=56 * s, fill=255)
    icon = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    icon.paste(gradient, (0, 0), mask)

    # 3) Two white arrows: top one points right, bottom one points left.
    draw = ImageDraw.Draw(icon)
    white = (255, 255, 255, 255)
    width = round(22 * s)
    draw.line((64 * s, 98 * s, 168 * s, 98 * s), fill=white, width=width)
    draw.polygon([(160 * s, 62 * s), (204 * s, 98 * s), (160 * s, 134 * s)], fill=white)
    draw.line((88 * s, 158 * s, 192 * s, 158 * s), fill=white, width=width)
    draw.polygon([(96 * s, 122 * s), (52 * s, 158 * s), (96 * s, 194 * s)], fill=white)

    return icon.resize((size, size), Image.LANCZOS)


def make_sunset_theme() -> dict:
    """Return the sunset theme as a dict, based on the built-in blue theme."""
    blue = Path(customtkinter.__file__).parent / "assets" / "themes" / "blue.json"
    text = blue.read_text(encoding="utf-8")
    for old, new in SUNSET_COLOURS.items():
        text = text.replace(old, new)
    return json.loads(text)


def main() -> None:
    (ASSETS / "themes").mkdir(parents=True, exist_ok=True)

    icon = make_icon()
    icon.save(ASSETS / "icon.png")
    # One .ico file holds several sizes; Windows picks the best one for each place.
    icon.save(ASSETS / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

    theme_path = ASSETS / "themes" / "sunset.json"
    theme_path.write_text(json.dumps(make_sunset_theme(), indent=2), encoding="utf-8")
    print(f"Wrote {ASSETS / 'icon.ico'}, {ASSETS / 'icon.png'} and {theme_path}")


if __name__ == "__main__":
    main()
