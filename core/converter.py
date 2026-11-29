"""Conversion logic: parsing input, validating it, converting and formatting.

Nothing here knows about the UI, so it is easy to test with pytest and could
be reused by a command-line or web version of the app.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from core.units import Category, Unit


class ConversionError(ValueError):
    """Raised for any problem the user should see as a friendly message.

    The UI catches this one exception type and shows ``str(error)`` inline,
    so the app never crashes on bad input.
    """


@dataclass(frozen=True)
class FormatOptions:
    """How numbers are displayed (these values come from the Settings page)."""

    decimals: int = 4
    scientific: bool = True
    thousands_separator: bool = True


def parse_value(text: str) -> float:
    """Turn the text typed by the user into a float.

    Accepts things like ``"42"``, ``" -3.5 "``, ``"1,234.5"``, ``"1 000"``
    and ``"6.02e23"``. Commas, spaces and underscores are treated as
    thousands separators and removed.

    Raises:
        ConversionError: if the text is empty or isn't a number.
    """
    cleaned = text.strip()
    if not cleaned:
        raise ConversionError("Please enter a number.")

    cleaned = cleaned.replace(",", "").replace(" ", "").replace("_", "").replace(" ", "")
    # A friendly touch: people often type the Unicode minus sign "−" when copying from the web.
    cleaned = cleaned.replace("−", "-")
    try:
        value = float(cleaned)
    except ValueError:
        raise ConversionError(f"“{text.strip()}” isn't a valid number.") from None

    # float() happily accepts "nan" and "inf", but they aren't useful here.
    if math.isnan(value) or math.isinf(value):
        raise ConversionError("Please enter a finite number.")
    return value


def validate(value: float, unit: Unit, category: Category) -> None:
    """Check that ``value`` makes physical sense for ``unit``.

    A unit's own ``min_value`` (e.g. absolute zero for Kelvin) wins over the
    category's general ``min_value`` (e.g. 0 for lengths).

    Raises:
        ConversionError: with a message explaining what's wrong.
    """
    if unit.min_value is not None:
        if value < unit.min_value:
            raise ConversionError(
                f"{value:g} {unit.symbol} is below absolute zero "
                f"(the minimum is {unit.min_value:g} {unit.symbol})."
                if category.name == "Temperature"
                else f"The minimum for {unit.name} is {unit.min_value:g} {unit.symbol}."
            )
        return

    minimum = category.min_value
    if minimum is None:
        return
    if category.min_exclusive and value <= minimum:
        raise ConversionError(f"{category.name} values must be greater than {minimum:g}.")
    if value < minimum:
        raise ConversionError(f"{category.name} can't be negative.")


def convert(value: float, from_unit: Unit, to_unit: Unit) -> float:
    """Convert ``value`` from one unit to another via the category's base unit.

    Raises:
        ConversionError: if the maths fails (e.g. division by zero, overflow).
    """
    try:
        result = to_unit.value_from_base(from_unit.value_to_base(value))
    except ZeroDivisionError:
        raise ConversionError("That value can't be converted (division by zero).") from None
    except OverflowError:
        raise ConversionError("That number is too large to convert.") from None
    if math.isinf(result) or math.isnan(result):
        raise ConversionError("The result is too large to display.")
    return result


def convert_all(value: float, from_unit: Unit, category: Category) -> list[tuple[Unit, float | None]]:
    """Convert ``value`` into every unit of ``category``.

    Returns a list of ``(unit, result)`` pairs. If one particular conversion
    fails, its result is ``None`` instead of stopping the whole table.
    """
    rows: list[tuple[Unit, float | None]] = []
    for unit in category.units:
        try:
            rows.append((unit, convert(value, from_unit, unit)))
        except ConversionError:
            rows.append((unit, None))
    return rows


def convert_text(text: str, category: Category, from_label: str, to_label: str) -> tuple[float, float]:
    """Parse, validate and convert in one go. Convenient for the UI.

    Returns:
        ``(input_value, result)``.

    Raises:
        ConversionError: for any problem (bad input, unknown unit, invalid value).
    """
    if not category.has(from_label) or not category.has(to_label):
        raise ConversionError("Please pick both units.")
    value = parse_value(text)
    from_unit = category.get(from_label)
    validate(value, from_unit, category)
    return value, convert(value, from_unit, category.get(to_label))


def format_number(value: float, options: FormatOptions = FormatOptions()) -> str:
    """Format a number for display according to the user's settings.

    * ``decimals`` is the *maximum* number of digits after the point.
      Trailing zeros are removed, so 2.5 shows as ``2.5`` and not ``2.5000``.
    * With ``scientific`` on, very large (>= 1e12) or very small (< 1e-6)
      numbers use scientific notation, e.g. ``1.5e+15``.
    * ``thousands_separator`` adds commas: ``1,234,567``.
    """
    if math.isnan(value):
        return "—"
    if math.isinf(value):
        return "∞" if value > 0 else "-∞"

    decimals = max(0, min(10, int(options.decimals)))
    magnitude = abs(value)

    if options.scientific and value != 0 and (magnitude >= 1e12 or magnitude < 1e-6):
        text = f"{value:.{decimals}e}"            # e.g. "1.5000e+15"
        mantissa, exponent = text.split("e")
        mantissa = _strip_zeros(mantissa)
        sign = exponent[0]
        digits = exponent[1:].lstrip("0") or "0"  # "+05" -> "+5"
        return f"{mantissa}e{sign}{digits}"

    # "," in the format spec asks Python to insert thousands separators.
    spec = f",.{decimals}f" if options.thousands_separator else f".{decimals}f"
    text = _strip_zeros(format(value, spec))
    # Rounding can produce "-0" from e.g. -0.00001; that looks odd, so fix it.
    if text in ("-0", "-0.0"):
        text = "0"
    return text


def _strip_zeros(text: str) -> str:
    """Remove trailing zeros after a decimal point: ``"2.500"`` -> ``"2.5"``, ``"3.0"`` -> ``"3"``."""
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text
