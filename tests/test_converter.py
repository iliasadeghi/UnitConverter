"""Tests for the conversion logic in core/units.py and core/converter.py."""

import math

import pytest

from core.converter import (ConversionError, FormatOptions, convert, convert_all,
                            convert_text, format_number, parse_value, validate)
from core.units import CATEGORIES, all_categories, make_currency_category


def conv(category: str, value: float, from_label: str, to_label: str) -> float:
    """Small helper so tests read like sentences."""
    cat = CATEGORIES[category]
    return convert(value, cat.get(from_label), cat.get(to_label))


# ---------------------------------------------------------------- temperature
@pytest.mark.parametrize("celsius, fahrenheit, kelvin", [
    (0, 32, 273.15),
    (100, 212, 373.15),
    (-40, -40, 233.15),          # the one point where °C and °F agree
    (37, 98.6, 310.15),
    (-273.15, -459.67, 0),       # absolute zero
])
def test_temperature_known_points(celsius, fahrenheit, kelvin):
    assert conv("Temperature", celsius, "Celsius (°C)", "Fahrenheit (°F)") == pytest.approx(fahrenheit)
    assert conv("Temperature", celsius, "Celsius (°C)", "Kelvin (K)") == pytest.approx(kelvin)
    assert conv("Temperature", fahrenheit, "Fahrenheit (°F)", "Celsius (°C)") == pytest.approx(celsius, abs=1e-9)
    assert conv("Temperature", kelvin, "Kelvin (K)", "Fahrenheit (°F)") == pytest.approx(fahrenheit)


def test_rankine():
    assert conv("Temperature", 0, "Kelvin (K)", "Rankine (°R)") == pytest.approx(0)
    assert conv("Temperature", 491.67, "Rankine (°R)", "Celsius (°C)") == pytest.approx(0, abs=1e-9)


@pytest.mark.parametrize("value, unit", [
    (-1, "Kelvin (K)"),
    (-273.16, "Celsius (°C)"),
    (-460, "Fahrenheit (°F)"),
    (-0.001, "Rankine (°R)"),
])
def test_below_absolute_zero_rejected(value, unit):
    cat = CATEGORIES["Temperature"]
    with pytest.raises(ConversionError, match="absolute zero"):
        validate(value, cat.get(unit), cat)


@pytest.mark.parametrize("value, unit", [
    (0, "Kelvin (K)"), (-273.15, "Celsius (°C)"), (-459.67, "Fahrenheit (°F)"), (-10, "Celsius (°C)"),
])
def test_absolute_zero_and_negative_celsius_allowed(value, unit):
    cat = CATEGORIES["Temperature"]
    validate(value, cat.get(unit), cat)  # must not raise


# ------------------------------------------------------------- linear units
def test_length_basics():
    assert conv("Length", 1, "Inch (in)", "Centimetre (cm)") == pytest.approx(2.54)
    assert conv("Length", 1, "Mile (mi)", "Kilometre (km)") == pytest.approx(1.609344)
    assert conv("Length", 3, "Foot (ft)", "Yard (yd)") == pytest.approx(1)


def test_mass_basics():
    assert conv("Mass", 1, "Kilogram (kg)", "Pound (lb)") == pytest.approx(2.20462262185)
    assert conv("Mass", 16, "Ounce (oz)", "Pound (lb)") == pytest.approx(1)
    assert conv("Mass", 14, "Pound (lb)", "Stone (st)") == pytest.approx(1)


def test_volume_area_speed_time():
    assert conv("Volume", 1, "US gallon (gal US)", "Litre (L)") == pytest.approx(3.785411784)
    assert conv("Volume", 1, "Cubic metre (m³)", "Litre (L)") == pytest.approx(1000)
    assert conv("Area", 1, "Hectare (ha)", "Square metre (m²)") == pytest.approx(10_000)
    assert conv("Area", 640, "Acre (ac)", "Square mile (mi²)") == pytest.approx(1)
    assert conv("Speed", 100, "Kilometres per hour (km/h)", "Metres per second (m/s)") == pytest.approx(27.7777778)
    assert conv("Speed", 1, "Knot (kn)", "Kilometres per hour (km/h)") == pytest.approx(1.852)
    assert conv("Time", 1, "Day (d)", "Hour (h)") == pytest.approx(24)
    assert conv("Time", 1, "Average year (yr)", "Day (d)") == pytest.approx(365.2425)


def test_energy_pressure_angle():
    assert conv("Energy", 1, "Kilowatt-hour (kWh)", "Megajoule (MJ)") == pytest.approx(3.6)
    assert conv("Energy", 1, "Kilocalorie (kcal)", "Joule (J)") == pytest.approx(4184)
    assert conv("Pressure", 1, "Atmosphere (atm)", "Pascal (Pa)") == pytest.approx(101325)
    assert conv("Pressure", 1, "Atmosphere (atm)", "Torr") == pytest.approx(760)
    assert conv("Pressure", 1, "Bar (bar)", "Pound per square inch (psi)") == pytest.approx(14.5037738)
    assert conv("Angle", 180, "Degree (°)", "Radian (rad)") == pytest.approx(math.pi)
    assert conv("Angle", 1, "Turn (tr)", "Gradian (gon)") == pytest.approx(400)


def test_negative_angle_allowed():
    cat = CATEGORIES["Angle"]
    validate(-90, cat.get("Degree (°)"), cat)
    assert conv("Angle", -90, "Degree (°)", "Radian (rad)") == pytest.approx(-math.pi / 2)


# ---------------------------------------------------------- digital storage
def test_digital_storage_1000_vs_1024():
    assert conv("Digital Storage", 1, "Kilobyte (kB)", "Byte (B)") == pytest.approx(1000)
    assert conv("Digital Storage", 1, "Kibibyte (KiB)", "Byte (B)") == pytest.approx(1024)
    assert conv("Digital Storage", 1, "Byte (B)", "Bit (b)") == pytest.approx(8)
    assert conv("Digital Storage", 1, "Tebibyte (TiB)", "Gibibyte (GiB)") == pytest.approx(1024)
    # A "1 TB" drive shows up as about 931 GiB in Windows.
    assert conv("Digital Storage", 1, "Terabyte (TB)", "Gibibyte (GiB)") == pytest.approx(931.322574615)
    assert conv("Digital Storage", 1, "Gigabit (Gb)", "Megabyte (MB)") == pytest.approx(125)


# ------------------------------------------------------------- fuel economy
def test_fuel_economy():
    assert conv("Fuel Economy", 10, "Litres per 100 km (L/100km)", "Kilometres per litre (km/L)") == pytest.approx(10)
    assert conv("Fuel Economy", 5, "Litres per 100 km (L/100km)", "Kilometres per litre (km/L)") == pytest.approx(20)
    assert conv("Fuel Economy", 10, "Litres per 100 km (L/100km)", "Miles per US gallon (mpg US)") == pytest.approx(23.5214583)
    assert conv("Fuel Economy", 30, "Miles per US gallon (mpg US)", "Litres per 100 km (L/100km)") == pytest.approx(7.84049)
    assert conv("Fuel Economy", 1, "Miles per UK gallon (mpg UK)", "Miles per US gallon (mpg US)") == pytest.approx(0.8326742)


def test_fuel_economy_zero_rejected():
    cat = CATEGORIES["Fuel Economy"]
    with pytest.raises(ConversionError):
        validate(0, cat.get("Litres per 100 km (L/100km)"), cat)
    with pytest.raises(ConversionError):
        convert_text("0", cat, "Litres per 100 km (L/100km)", "Kilometres per litre (km/L)")


# --------------------------------------------------------------- round trips
def _all_unit_pairs() -> list:
    """Every (from, to) pair in every category, including a sample Currency category."""
    pairs = []
    for name, cat in all_categories({"USD": 1, "EUR": 0.9, "JPY": 150.5, "GBP": 0.79}).items():
        for a in cat.units:
            for b in cat.units:
                pairs.append(pytest.param(cat, a, b, id=f"{name}:{a.label}->{b.label}"))
    return pairs


@pytest.mark.parametrize("cat, a, b", _all_unit_pairs())
def test_round_trip_every_pair(cat, a, b):
    """Converting A -> B -> A must give back the original value."""
    for value in (1.0, 42.5, 0.003, 12345.678):
        there = convert(value, a, b)
        back = convert(there, b, a)
        assert back == pytest.approx(value, rel=1e-9), (value, there, back)


def test_same_unit_is_identity():
    for cat in CATEGORIES.values():
        for unit in cat.units:
            assert convert(7.25, unit, unit) == pytest.approx(7.25)


def test_categories_are_well_formed():
    expected = {"Length", "Mass", "Temperature", "Volume", "Area", "Speed", "Time",
                "Digital Storage", "Energy", "Pressure", "Angle", "Fuel Economy"}
    assert expected <= set(CATEGORIES)
    for cat in CATEGORIES.values():
        assert len(cat.labels) == len(set(cat.labels)), f"duplicate unit label in {cat.name}"
        assert cat.has(cat.default_from) and cat.has(cat.default_to), cat.name


def test_convert_all_contains_every_unit():
    cat = CATEGORIES["Length"]
    rows = convert_all(1, cat.get("Metre (m)"), cat)
    assert [unit for unit, _ in rows] == cat.units
    assert dict((u.symbol, r) for u, r in rows)["cm"] == pytest.approx(100)


# ------------------------------------------------------------------ currency
def test_currency_conversion():
    cat = make_currency_category({"USD": 1, "EUR": 0.5, "JPY": 100})
    assert convert(10, cat.get("US Dollar (USD)"), cat.get("Euro (EUR)")) == pytest.approx(5)
    assert convert(5, cat.get("Euro (EUR)"), cat.get("Japanese Yen (JPY)")) == pytest.approx(1000)


def test_currency_ignores_bad_rates_and_uses_base():
    cat = make_currency_category({"EUR": 0.9, "BAD": "x", "ZERO": 0, "CAD": 1.4}, base_currency="CAD")
    assert cat.has("US Dollar (USD)")          # USD added automatically
    assert not cat.has("ZERO") and not cat.has("BAD")
    assert cat.default_from == "Canadian Dollar (CAD)"


def test_currency_negative_rejected():
    cat = make_currency_category({"USD": 1, "EUR": 0.9})
    with pytest.raises(ConversionError, match="negative"):
        convert_text("-5", cat, "US Dollar (USD)", "Euro (EUR)")


# ------------------------------------------------------------ input parsing
@pytest.mark.parametrize("text, expected", [
    ("42", 42), (" 3.5 ", 3.5), ("-2", -2), ("1,234.5", 1234.5), ("1 000", 1000),
    ("6.02e23", 6.02e23), ("−5", -5), (".5", 0.5),
])
def test_parse_value_ok(text, expected):
    assert parse_value(text) == pytest.approx(expected)


@pytest.mark.parametrize("text", ["", "   ", "abc", "1.2.3", "nan", "inf", "--5", "5kg"])
def test_parse_value_errors(text):
    with pytest.raises(ConversionError):
        parse_value(text)


def test_negative_length_rejected():
    cat = CATEGORIES["Length"]
    with pytest.raises(ConversionError, match="negative"):
        convert_text("-3", cat, "Metre (m)", "Foot (ft)")


def test_convert_text_unknown_unit():
    with pytest.raises(ConversionError):
        convert_text("1", CATEGORIES["Length"], "Metre (m)", "Parsec (pc)")


def test_overflow_is_friendly():
    cat = CATEGORIES["Length"]
    with pytest.raises(ConversionError):
        convert(1e300, cat.get("Light-year (ly)"), cat.get("Nanometre (nm)"))


# ---------------------------------------------------------------- formatting
@pytest.mark.parametrize("value, options, expected", [
    (2.5, FormatOptions(4), "2.5"),
    (3.0, FormatOptions(4), "3"),
    (1234567.891, FormatOptions(2), "1,234,567.89"),
    (1234567.891, FormatOptions(2, thousands_separator=False), "1234567.89"),
    (1 / 3, FormatOptions(0), "0"),
    (2 / 3, FormatOptions(10), "0.6666666667"),
    (1.5e15, FormatOptions(4), "1.5e+15"),
    (1.5e15, FormatOptions(2, scientific=False, thousands_separator=False), "1500000000000000"),
    (2.5e-9, FormatOptions(3), "2.5e-9"),
    (2.5e-9, FormatOptions(3, scientific=False), "0"),
    (-0.00001, FormatOptions(2, scientific=False), "0"),
    (0.0, FormatOptions(4), "0"),
    (-12.3456, FormatOptions(2), "-12.35"),
])
def test_format_number(value, options, expected):
    assert format_number(value, options) == expected
