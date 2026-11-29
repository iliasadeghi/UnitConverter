"""All unit definitions live here, as plain data with no UI code.

How conversion works
--------------------
Every category picks one **base unit** (metre for Length, kilogram for Mass...).
Each unit then only needs to know how it relates to that base unit:

    1 unit  =  factor  x  base unit

So to convert 5 feet to inches:

    5 ft -> base:  5 x 0.3048  = 1.524 m
    base -> in:    1.524 / 0.0254 = 60 in

This means we need N factors per category instead of N x N conversion pairs.

A few units are not a simple multiplication (temperature has an offset, and
L/100km is *inversely* proportional to km/L). Those units give two small
functions, ``to_base`` and ``from_base``, instead of a factor.

Adding a unit
-------------
Add one ``Unit(...)`` line to the right category below. That's it: the UI,
the "all units" table and the tests pick it up automatically.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable

# A function that turns one number into another, e.g. Celsius -> Kelvin.
Transform = Callable[[float], float]


@dataclass(frozen=True)
class Unit:
    """One unit of measurement.

    Attributes:
        name: Human-friendly name, e.g. ``"Foot"``.
        symbol: Short symbol, e.g. ``"ft"``.
        factor: How many base units one of this unit equals (linear units only).
        to_base: Optional custom function value -> base value (non-linear units).
        from_base: Optional custom function base value -> value (non-linear units).
        min_value: Smallest allowed input in *this* unit (overrides the category's).
    """

    name: str
    symbol: str
    factor: float = 1.0
    to_base: Transform | None = None
    from_base: Transform | None = None
    min_value: float | None = None

    @property
    def label(self) -> str:
        """Text shown in dropdowns, e.g. ``"Foot (ft)"``. Also used as the unit's ID."""
        if self.name == self.symbol:
            return self.name
        return f"{self.name} ({self.symbol})"

    def value_to_base(self, value: float) -> float:
        """Convert a value in this unit into the category's base unit."""
        if self.to_base is not None:
            return self.to_base(value)
        return value * self.factor

    def value_from_base(self, base_value: float) -> float:
        """Convert a value in the category's base unit into this unit."""
        if self.from_base is not None:
            return self.from_base(base_value)
        return base_value / self.factor


@dataclass
class Category:
    """A group of units that can be converted into each other.

    Attributes:
        name: Category name shown in the UI.
        icon: An emoji used as the category's icon.
        units: The units, in the order they appear in dropdowns.
        min_value: Smallest allowed input for every unit (``None`` = no limit).
        min_exclusive: If True the minimum itself is not allowed (``value > min``).
        default_from / default_to: Unit labels pre-selected in the UI.
    """

    name: str
    icon: str
    units: list[Unit]
    min_value: float | None = 0.0
    min_exclusive: bool = False
    default_from: str = ""
    default_to: str = ""
    # Quick lookup table label -> Unit, filled in automatically after __init__.
    _by_label: dict[str, Unit] = field(default_factory=dict, init=False, repr=False)

    def __post_init__(self) -> None:
        self._by_label = {unit.label: unit for unit in self.units}
        # Fall back to the first two units if no defaults were given.
        if not self.default_from and self.units:
            self.default_from = self.units[0].label
        if not self.default_to and self.units:
            self.default_to = self.units[min(1, len(self.units) - 1)].label

    @property
    def labels(self) -> list[str]:
        """All unit labels, in display order."""
        return [unit.label for unit in self.units]

    def get(self, label: str) -> Unit:
        """Return the unit with this label. Raises ``KeyError`` if it doesn't exist."""
        return self._by_label[label]

    def has(self, label: str) -> bool:
        """Return True if a unit with this label exists in the category."""
        return label in self._by_label


# ---------------------------------------------------------------------------
# Temperature: base unit is Kelvin. These need formulas because of the offset
# (0 °C is not 0 K). Absolute zero is the lowest possible temperature, so each
# unit gets a minimum equal to absolute zero written in that unit.
# ---------------------------------------------------------------------------
ABSOLUTE_ZERO_C = -273.15
ABSOLUTE_ZERO_F = -459.67

TEMPERATURE_UNITS = [
    Unit("Celsius", "°C",
         to_base=lambda c: c + 273.15,
         from_base=lambda k: k - 273.15,
         min_value=ABSOLUTE_ZERO_C),
    Unit("Fahrenheit", "°F",
         # °F -> K: shift so absolute zero is 0, then scale 9 °F steps to 5 K steps.
         to_base=lambda f: (f + 459.67) * 5 / 9,
         from_base=lambda k: k * 9 / 5 - 459.67,
         min_value=ABSOLUTE_ZERO_F),
    Unit("Kelvin", "K", min_value=0.0),
    Unit("Rankine", "°R",
         to_base=lambda r: r * 5 / 9,
         from_base=lambda k: k * 9 / 5,
         min_value=0.0),
]


# ---------------------------------------------------------------------------
# Fuel economy: base unit is km/L. "Litres per 100 km" goes the other way
# (a *smaller* number means a *better* car), so it uses 100 / x both ways.
# ---------------------------------------------------------------------------
_KM_PER_MILE = 1.609344
_L_PER_US_GALLON = 3.785411784
_L_PER_UK_GALLON = 4.54609


def _l_per_100km_to_km_per_l(value: float) -> float:
    """L/100km -> km/L. Example: 5 L/100km means 100 km / 5 L = 20 km/L."""
    return 100.0 / value


FUEL_UNITS = [
    Unit("Kilometres per litre", "km/L"),
    Unit("Litres per 100 km", "L/100km",
         to_base=_l_per_100km_to_km_per_l,
         from_base=_l_per_100km_to_km_per_l),  # the same formula works both ways
    Unit("Miles per US gallon", "mpg US", factor=_KM_PER_MILE / _L_PER_US_GALLON),
    Unit("Miles per UK gallon", "mpg UK", factor=_KM_PER_MILE / _L_PER_UK_GALLON),
    Unit("Miles per litre", "mi/L", factor=_KM_PER_MILE),
]


CATEGORIES: dict[str, Category] = {}


def _add(category: Category) -> None:
    """Register a category (keeps definition order for the UI)."""
    CATEGORIES[category.name] = category


_add(Category("Length", "📏", [
    Unit("Nanometre", "nm", 1e-9),
    Unit("Micrometre", "µm", 1e-6),
    Unit("Millimetre", "mm", 1e-3),
    Unit("Centimetre", "cm", 1e-2),
    Unit("Metre", "m", 1.0),                    # base unit
    Unit("Kilometre", "km", 1e3),
    Unit("Inch", "in", 0.0254),                 # exact by definition
    Unit("Foot", "ft", 0.3048),
    Unit("Yard", "yd", 0.9144),
    Unit("Mile", "mi", 1609.344),
    Unit("Nautical mile", "nmi", 1852.0),
    Unit("Light-year", "ly", 9.4607304725808e15),
], default_from="Metre (m)", default_to="Foot (ft)"))

_add(Category("Mass", "⚖️", [
    Unit("Milligram", "mg", 1e-6),
    Unit("Gram", "g", 1e-3),
    Unit("Kilogram", "kg", 1.0),                # base unit
    Unit("Metric tonne", "t", 1e3),
    Unit("Carat", "ct", 2e-4),
    Unit("Ounce", "oz", 0.028349523125),
    Unit("Pound", "lb", 0.45359237),            # exact by definition
    Unit("Stone", "st", 6.35029318),
    Unit("US short ton", "ton US", 907.18474),
    Unit("UK long ton", "ton UK", 1016.0469088),
], default_from="Kilogram (kg)", default_to="Pound (lb)"))

_add(Category("Temperature", "🌡️", TEMPERATURE_UNITS,
              min_value=None,  # each unit has its own minimum (absolute zero)
              default_from="Celsius (°C)", default_to="Fahrenheit (°F)"))

_add(Category("Volume", "🧪", [
    Unit("Millilitre", "mL", 1e-3),
    Unit("Cubic centimetre", "cm³", 1e-3),
    Unit("Litre", "L", 1.0),                    # base unit
    Unit("Cubic metre", "m³", 1e3),
    Unit("US teaspoon", "tsp", 0.00492892159375),
    Unit("US tablespoon", "tbsp", 0.01478676478125),
    Unit("US fluid ounce", "fl oz", 0.0295735295625),
    Unit("US cup", "cup", 0.2365882365),
    Unit("US pint", "pt US", 0.473176473),
    Unit("US quart", "qt", 0.946352946),
    Unit("US gallon", "gal US", _L_PER_US_GALLON),
    Unit("UK pint", "pt UK", 0.56826125),
    Unit("UK gallon", "gal UK", _L_PER_UK_GALLON),
    Unit("Cubic inch", "in³", 0.016387064),
    Unit("Cubic foot", "ft³", 28.316846592),
], default_from="Litre (L)", default_to="US gallon (gal US)"))

_add(Category("Area", "🗺️", [
    Unit("Square millimetre", "mm²", 1e-6),
    Unit("Square centimetre", "cm²", 1e-4),
    Unit("Square metre", "m²", 1.0),            # base unit
    Unit("Hectare", "ha", 1e4),
    Unit("Square kilometre", "km²", 1e6),
    Unit("Square inch", "in²", 0.00064516),
    Unit("Square foot", "ft²", 0.09290304),
    Unit("Square yard", "yd²", 0.83612736),
    Unit("Acre", "ac", 4046.8564224),
    Unit("Square mile", "mi²", 2589988.110336),
], default_from="Square metre (m²)", default_to="Square foot (ft²)"))

_add(Category("Speed", "🏎️", [
    Unit("Metres per second", "m/s", 1.0),      # base unit
    Unit("Kilometres per hour", "km/h", 1 / 3.6),
    Unit("Miles per hour", "mph", 0.44704),
    Unit("Feet per second", "ft/s", 0.3048),
    Unit("Knot", "kn", 1852 / 3600),            # 1 nautical mile per hour
    Unit("Speed of light", "c", 299792458.0),
], default_from="Kilometres per hour (km/h)", default_to="Miles per hour (mph)"))

_add(Category("Time", "⏱️", [
    Unit("Nanosecond", "ns", 1e-9),
    Unit("Microsecond", "µs", 1e-6),
    Unit("Millisecond", "ms", 1e-3),
    Unit("Second", "s", 1.0),                   # base unit
    Unit("Minute", "min", 60.0),
    Unit("Hour", "h", 3600.0),
    Unit("Day", "d", 86400.0),
    Unit("Week", "wk", 604800.0),
    # Average Gregorian month/year (365.2425 days per year).
    Unit("Average month", "mo", 2629746.0),
    Unit("Average year", "yr", 31556952.0),
    Unit("Decade", "dec", 315569520.0),
    Unit("Century", "c", 3155695200.0),
], default_from="Hour (h)", default_to="Minute (min)"))

_add(Category("Digital Storage", "💾", [
    # Base unit is the byte. 1 byte = 8 bits.
    Unit("Bit", "b", 1 / 8),
    Unit("Byte", "B", 1.0),
    # Decimal (SI) prefixes: powers of 1000. Used by drive makers and networks.
    Unit("Kilobit", "kb", 1e3 / 8),
    Unit("Megabit", "Mb", 1e6 / 8),
    Unit("Gigabit", "Gb", 1e9 / 8),
    Unit("Kilobyte", "kB", 1e3),
    Unit("Megabyte", "MB", 1e6),
    Unit("Gigabyte", "GB", 1e9),
    Unit("Terabyte", "TB", 1e12),
    # Binary (IEC) prefixes: powers of 1024. Used by Windows and RAM.
    Unit("Kibibyte", "KiB", 1024.0),
    Unit("Mebibyte", "MiB", 1024.0 ** 2),
    Unit("Gibibyte", "GiB", 1024.0 ** 3),
    Unit("Tebibyte", "TiB", 1024.0 ** 4),
], default_from="Gigabyte (GB)", default_to="Gibibyte (GiB)"))

_add(Category("Energy", "⚡", [
    Unit("Joule", "J", 1.0),                    # base unit
    Unit("Kilojoule", "kJ", 1e3),
    Unit("Megajoule", "MJ", 1e6),
    Unit("Calorie", "cal", 4.184),              # thermochemical calorie
    Unit("Kilocalorie", "kcal", 4184.0),        # the "Calorie" on food labels
    Unit("Watt-hour", "Wh", 3600.0),
    Unit("Kilowatt-hour", "kWh", 3.6e6),
    Unit("Electronvolt", "eV", 1.602176634e-19),
    Unit("British thermal unit", "BTU", 1055.05585262),
    Unit("Foot-pound", "ft·lbf", 1.3558179483314004),
], default_from="Kilocalorie (kcal)", default_to="Kilojoule (kJ)"))

_add(Category("Pressure", "🎈", [
    Unit("Pascal", "Pa", 1.0),                  # base unit
    Unit("Hectopascal", "hPa", 100.0),
    Unit("Kilopascal", "kPa", 1e3),
    Unit("Megapascal", "MPa", 1e6),
    Unit("Bar", "bar", 1e5),
    Unit("Millibar", "mbar", 100.0),
    Unit("Atmosphere", "atm", 101325.0),
    Unit("Pound per square inch", "psi", 6894.757293168361),
    Unit("Millimetre of mercury", "mmHg", 133.322387415),
    Unit("Inch of mercury", "inHg", 3386.389),
    Unit("Torr", "Torr", 101325.0 / 760.0),
], default_from="Bar (bar)", default_to="Pound per square inch (psi)"))

_add(Category("Angle", "📐", [
    Unit("Degree", "°", 1.0),                   # base unit
    Unit("Radian", "rad", 180.0 / math.pi),
    Unit("Gradian", "gon", 0.9),
    Unit("Arcminute", "′", 1 / 60),
    Unit("Arcsecond", "″", 1 / 3600),
    Unit("Milliradian", "mrad", 0.18 / math.pi),
    Unit("Turn", "tr", 360.0),
], min_value=None,  # negative angles are perfectly valid
   default_from="Degree (°)", default_to="Radian (rad)"))

_add(Category("Fuel Economy", "⛽", FUEL_UNITS,
              min_value=0.0, min_exclusive=True,  # 0 would mean dividing by zero
              default_from="Miles per US gallon (mpg US)",
              default_to="Litres per 100 km (L/100km)"))


# ---------------------------------------------------------------------------
# Currency: the units are created at run time from downloaded exchange rates.
# ---------------------------------------------------------------------------
CURRENCY = "Currency"
CURRENCY_ICON = "💱"

# Friendly names for common currencies. Codes not listed are shown as-is.
CURRENCY_NAMES: dict[str, str] = {
    "USD": "US Dollar", "EUR": "Euro", "GBP": "British Pound", "JPY": "Japanese Yen",
    "CAD": "Canadian Dollar", "AUD": "Australian Dollar", "CHF": "Swiss Franc",
    "CNY": "Chinese Yuan", "INR": "Indian Rupee", "IRR": "Iranian Rial",
    "MXN": "Mexican Peso", "BRL": "Brazilian Real", "KRW": "South Korean Won",
    "SEK": "Swedish Krona", "NOK": "Norwegian Krone", "DKK": "Danish Krone",
    "NZD": "New Zealand Dollar", "SGD": "Singapore Dollar", "HKD": "Hong Kong Dollar",
    "TRY": "Turkish Lira", "RUB": "Russian Ruble", "ZAR": "South African Rand",
    "AED": "UAE Dirham", "SAR": "Saudi Riyal", "PLN": "Polish Zloty",
    "THB": "Thai Baht", "IDR": "Indonesian Rupiah", "PHP": "Philippine Peso",
    "EGP": "Egyptian Pound", "PKR": "Pakistani Rupee", "NGN": "Nigerian Naira",
    "ILS": "Israeli New Shekel", "CZK": "Czech Koruna", "HUF": "Hungarian Forint",
}

# Shown first in the currency dropdown; the rest follow alphabetically.
POPULAR_CURRENCIES = ["USD", "EUR", "GBP", "CAD", "JPY", "CNY", "INR", "AUD", "CHF", "MXN"]


def currency_label(code: str) -> str:
    """Return the dropdown label for a currency code, e.g. ``"Euro (EUR)"``."""
    name = CURRENCY_NAMES.get(code)
    return f"{name} ({code})" if name else code


def make_currency_category(rates: dict[str, float], base_currency: str = "USD") -> Category:
    """Build the Currency category from exchange rates.

    Args:
        rates: How much of each currency equals ONE US dollar,
            e.g. ``{"USD": 1, "EUR": 0.92}``. This is exactly the format
            returned by https://open.er-api.com/v6/latest/USD.
        base_currency: The user's preferred currency, pre-selected as "from".

    Our base unit is the US dollar. If 1 USD = 0.92 EUR, then
    1 EUR = 1 / 0.92 USD, so the EUR factor is ``1 / rate``.
    """
    clean = {code: rate for code, rate in rates.items() if isinstance(rate, (int, float)) and rate > 0}
    clean.setdefault("USD", 1.0)

    popular = [code for code in POPULAR_CURRENCIES if code in clean]
    others = sorted(code for code in clean if code not in popular)
    units = [Unit(CURRENCY_NAMES.get(code, code), code, factor=1.0 / clean[code])
             for code in popular + others]

    from_code = base_currency if base_currency in clean else "USD"
    to_code = "EUR" if from_code != "EUR" and "EUR" in clean else "USD"
    return Category(CURRENCY, CURRENCY_ICON, units,
                    min_value=0.0,
                    default_from=currency_label(from_code),
                    default_to=currency_label(to_code))


def all_categories(currency_rates: dict[str, float] | None = None,
                   base_currency: str = "USD") -> dict[str, Category]:
    """Return every category including Currency, in display order."""
    result = dict(CATEGORIES)
    result[CURRENCY] = make_currency_category(currency_rates or {"USD": 1.0}, base_currency)
    return result
