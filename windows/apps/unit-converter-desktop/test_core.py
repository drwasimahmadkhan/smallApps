from decimal import Decimal
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

REVENUE, SOCIETY = list(core.MARLA_SIZES)[0], list(core.MARLA_SIZES)[2]


def form(value, frm, to, **kw):
    v = {"value": value, "from": frm, "to": to, "marla": REVENUE, "digits": "6"}
    v.update(kw)
    return v


def conv(x, a, b, marla="272.25"):
    return core.convert(x, a, b, Decimal(marla))


def test_land_units_worked_by_hand():
    # 1 acre = 43,560 sq ft = 160 marla of 272.25 sq ft = 8 kanal.
    assert conv(1, "Area: acre", "Area: marla") == 160
    assert conv(1, "Area: acre", "Area: kanal") == 8
    # 5 kanal = 100 marla x 272.25 = 27,225 sq ft = 0.625 acre.
    assert conv(5, "Area: kanal", "Area: acre") == Decimal("0.625")
    # In a society (225 sq ft marla) 1 kanal = 4,500 sq ft = 4,500 x 0.09290304 m2 = 418.06368 m2.
    assert conv(1, "Area: kanal", "Area: square foot (sq ft)", "225") == 4500
    assert conv(1, "Area: kanal", "Area: square metre (m\u00b2)", "225") == Decimal("418.06368")
    assert conv(1, "Area: marla", "Area: square foot (sq ft)", "272.25") == conv(9, "Area: square foot (sq ft)",
                                                                              "Area: square foot (sq ft)") * Decimal("30.25")
    r = core.run(form("10", "Area: marla", "Area: kanal", marla=SOCIETY))
    assert r.items[0] == ("10 marla =", "0.5 kanal")
    assert dict(r.rows)["square foot (sq ft)"] == "2,250"


def test_weights_temperature_fuel_and_data():
    assert conv(1, "Weight: tola", "Weight: gram (g)") == Decimal("11.6638038")
    assert conv(1, "Weight: maund / mann (40 seer)", "Weight: kilogram (kg)") == Decimal("37.32417216")
    assert conv(1, "Weight: tola", "Weight: masha") == 12 and conv(1, "Weight: masha", "Weight: ratti") == 8
    assert conv("98.6", "Temperature: Fahrenheit (\u00b0F)", "Temperature: Celsius (\u00b0C)") == 37
    assert conv(-40, "Temperature: Celsius (\u00b0C)", "Temperature: Fahrenheit (\u00b0F)") == -40
    assert conv(0, "Temperature: Celsius (\u00b0C)", "Temperature: Kelvin (K)") == Decimal("273.15")
    assert conv(10, "Fuel economy: km per litre", "Fuel economy: litres per 100 km") == 10
    # 10 km/l x 3.785411784 L / 1.609344 km = 23.5215 miles per US gallon
    r = core.run(form("10", "Fuel economy: km per litre", "Fuel economy: miles per gallon (US)"))
    assert r.items[0][1] == "23.5215 miles per gallon (US)"
    assert conv(1, "Data: gibibyte (GiB)", "Data: gigabyte (GB)") == Decimal("1.073741824")
    r = core.run(form("100", "Speed: kilometre per hour (km/h)", "Speed: mile per hour (mph)"))
    assert r.items[0][1] == "62.1371 mile per hour (mph)"     # 100 / 1.609344 = 62.13712
    r = core.run(form("32", "Pressure: psi", "Pressure: bar", digits="4"))
    assert r.items[0][1] == "2.206 bar"                         # 32 x 6894.757 Pa = 220,632 Pa


def test_display_rounding():
    assert core.show(Decimal("1234567.891"), 6) == "1,234,570"
    assert core.show(Decimal("9.9999996"), 6) == "10"
    assert core.show(Decimal("0.000123456789"), 3) == "0.000123"
    assert core.show(Decimal("1e-12"), 3) == "1 \u00d7 10^-12"
    r = core.run(form("1", "Length: millimetre (mm)", "Length: mile (mi)"))
    assert r.items[0][1] == "0.000000621371 mile (mi)"


def test_bad_input_is_refused():
    with pytest.raises(InputError, match="cannot be converted"):
        core.run(form("1", "Length: metre (m)", "Weight: kilogram (kg)"))
    with pytest.raises(InputError, match="absolute zero"):
        core.run(form("-300", "Temperature: Celsius (\u00b0C)", "Temperature: Kelvin (K)"))
    with pytest.raises(InputError, match="cannot be negative"):
        core.run(form("-5", "Length: metre (m)", "Length: foot (ft)"))
    with pytest.raises(InputError, match="greater than 0"):
        core.run(form("0", "Fuel economy: litres per 100 km", "Fuel economy: km per litre"))
    with pytest.raises(InputError, match="valid number"):
        core.run(form("five", "Length: metre (m)", "Length: foot (ft)"))
    with pytest.raises(InputError, match="too large"):
        core.run(form("1e20", "Length: metre (m)", "Length: foot (ft)"))
    with pytest.raises(InputError, match="Type the value"):
        core.run(form("", "Length: metre (m)", "Length: foot (ft)"))
    with pytest.raises(InputError, match="Choose the unit"):
        core.run(form("1", "Length: parsec", "Length: foot (ft)"))
    assert core.run(form("0", "Length: metre (m)", "Length: foot (ft)")).items[0][1] == "0 foot (ft)"


def test_spec_matches_catalog():
    assert app.SPEC["name"] == "Unit Converter (desktop)" and app.SPEC["tagline"] == "Offline unit conversion"
    v = {i.id: i.value for i in app.SPEC["inputs"]}
    assert core.run(v).items[0] == ("1 kanal =", "5,445 square foot (sq ft)")   # 20 x 272.25
