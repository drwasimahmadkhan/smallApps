"""Unit Converter (desktop) core: offline conversions between common units, with Pakistani land and gold units.

Every unit of a kind is stored as how many of the kind's base unit it is (metre, square metre, kilogram,
litre, metre per second, byte, second, joule, pascal), from the exact legal definitions where there is one
(1 inch = 2.54 cm, 1 pound = 0.45359237 kg, 1 US gallon = 3.785411784 L). Temperatures and fuel economy are
not plain multiples, so they have their own formulas.

Local units: 1 tola = 11.6638038 g (180 grains), 12 masha = 1 tola, 8 ratti = 1 masha, 80 tola = 1 seer,
40 seer = 1 maund (mann). Land: 1 kanal = 20 marla, 1 murabba = 25 acres, 1 karam = 5.5 ft. The size of a
marla is not the same everywhere, so it is a choice: 272.25 sq ft (revenue record, 9 square karam), 250 sq ft,
or 225 sq ft (most housing societies, so 1 kanal = 4,500 sq ft). An acre is always 43,560 sq ft.
Arithmetic is done with exact decimals and the answer is rounded to the chosen significant digits.
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, localcontext

from smallapps_win.spec import Result, fail, number

D = Decimal
INCH, FOOT, YARD = D("0.0254"), D("0.3048"), D("0.9144")
SQFT = FOOT * FOOT
POUND = D("0.45359237")
TOLA = D("0.0116638038")
US_GAL, IMP_GAL = D("3.785411784"), D("4.54609")
MILE = D("1609.344")
MARLA_SIZES = {"272.25 sq ft (revenue record, Punjab)": D("272.25"), "250 sq ft": D("250"),
               "225 sq ft (most housing societies)": D("225")}
MAX_VALUE = D("1e15")

UNITS: dict[str, dict[str, object]] = {
    "Length": {"millimetre (mm)": D("0.001"), "centimetre (cm)": D("0.01"), "metre (m)": D(1),
               "kilometre (km)": D(1000), "inch (in)": INCH, "foot (ft)": FOOT, "yard / gaz (yd)": YARD,
               "mile (mi)": MILE, "nautical mile": D(1852), "karam (5.5 ft)": FOOT * D("5.5")},
    "Area": {"square centimetre": D("0.0001"), "square metre (m\u00b2)": D(1), "square kilometre": D(10 ** 6),
             "hectare": D(10000), "square inch": INCH * INCH, "square foot (sq ft)": SQFT,
             "square yard / gaz": YARD * YARD, "acre": SQFT * 43560, "square mile": MILE * MILE,
             "marla": "marla", "kanal": "kanal", "murabba (25 acres)": SQFT * 43560 * 25},
    "Weight": {"milligram (mg)": D("0.000001"), "gram (g)": D("0.001"), "kilogram (kg)": D(1),
               "tonne (1,000 kg)": D(1000), "ounce (oz)": POUND / 16, "pound (lb)": POUND, "stone": POUND * 14,
               "troy ounce (gold)": D("0.0311034768"), "ratti": TOLA / 96, "masha": TOLA / 12, "tola": TOLA,
               "seer (80 tola)": TOLA * 80, "maund / mann (40 seer)": TOLA * 3200},
    "Volume": {"millilitre (ml)": D("0.001"), "litre (L)": D(1), "cubic metre (m\u00b3)": D(1000),
               "teaspoon (US)": US_GAL / 768, "tablespoon (US)": US_GAL / 256, "cup (US)": US_GAL / 16,
               "fluid ounce (US)": US_GAL / 128, "gallon (US)": US_GAL, "gallon (UK)": IMP_GAL,
               "cubic inch": INCH ** 3 * 1000, "cubic foot": FOOT ** 3 * 1000},
    "Temperature": {"Celsius (\u00b0C)": "C", "Fahrenheit (\u00b0F)": "F", "Kelvin (K)": "K"},
    "Speed": {"metre per second (m/s)": D(1), "kilometre per hour (km/h)": D(1000) / 3600,
              "mile per hour (mph)": MILE / 3600, "knot": D(1852) / 3600, "foot per second": FOOT},
    "Fuel economy": {"km per litre": "kml", "litres per 100 km": "l100", "miles per gallon (US)": "mpgus",
                     "miles per gallon (UK)": "mpguk"},
    "Data": {"bit": D("0.125"), "byte (B)": D(1), "kilobyte (KB, 1000 B)": D(1000), "megabyte (MB)": D(10 ** 6),
             "gigabyte (GB)": D(10 ** 9), "terabyte (TB)": D(10 ** 12), "kibibyte (KiB, 1024 B)": D(1024),
             "mebibyte (MiB)": D(1024 ** 2), "gibibyte (GiB)": D(1024 ** 3), "tebibyte (TiB)": D(1024 ** 4)},
    "Time": {"second": D(1), "minute": D(60), "hour": D(3600), "day": D(86400), "week": D(604800),
             "year (365 days)": D(31536000)},
    "Energy": {"joule (J)": D(1), "kilojoule (kJ)": D(1000), "calorie (cal)": D("4.184"),
               "kilocalorie (kcal, food Calorie)": D(4184), "watt-hour (Wh)": D(3600),
               "kilowatt-hour (kWh, electricity unit)": D(3600000), "BTU": D("1055.05585262")},
    "Pressure": {"pascal (Pa)": D(1), "kilopascal (kPa)": D(1000), "bar": D(100000), "psi": D("6894.757293168"),
                 "atmosphere (atm)": D(101325), "mmHg": D("133.322387415")},
}
CHOICES = [f"{kind}: {unit}" for kind, units in UNITS.items() for unit in units]


def split(choice: str, label: str) -> tuple[str, str]:
    kind, _, unit = str(choice or "").partition(": ")
    if kind not in UNITS or unit not in UNITS[kind]:
        fail(f"Choose the unit to convert {label}.")
    return kind, unit


def factor(kind: str, unit: str, marla: D) -> D:
    f = UNITS[kind][unit]
    if f == "marla":
        return SQFT * marla
    if f == "kanal":
        return SQFT * marla * 20
    return f


def to_base(kind: str, unit: str, x: D, marla: D) -> D:
    """The value in the kind's base unit (for temperature: Kelvin; for fuel economy: km per litre)."""
    if kind == "Temperature":
        k = {"C": x + D("273.15"), "F": (x - 32) * 5 / 9 + D("273.15"), "K": x}[UNITS[kind][unit]]
        if k < 0:
            fail(f"{x.normalize():f} {unit.split(' (')[0]} is below absolute zero (-273.15 \u00b0C), which is impossible.")
        return k
    if kind == "Fuel economy":
        if x <= 0:
            fail("Fuel economy must be greater than 0.")
        code = UNITS[kind][unit]
        return {"kml": x, "l100": 100 / x, "mpgus": x * MILE / 1000 / US_GAL, "mpguk": x * MILE / 1000 / IMP_GAL}[code]
    return x * factor(kind, unit, marla)


def from_base(kind: str, unit: str, b: D, marla: D) -> D:
    if kind == "Temperature":
        code = UNITS[kind][unit]
        return {"C": b - D("273.15"), "F": (b - D("273.15")) * 9 / 5 + 32, "K": b}[code]
    if kind == "Fuel economy":
        code = UNITS[kind][unit]
        return {"kml": b, "l100": 100 / b, "mpgus": b * 1000 * US_GAL / MILE, "mpguk": b * 1000 * IMP_GAL / MILE}[code]
    return b / factor(kind, unit, marla)


def convert(x, from_choice: str, to_choice: str, marla: D = D("272.25")) -> D:
    kind, unit = split(from_choice, "from")
    kind2, unit2 = split(to_choice, "to")
    if kind != kind2:
        fail(f"{kind} cannot be converted to {kind2}. Choose two units of the same kind.")
    with localcontext() as ctx:
        ctx.prec = 50
        return from_base(kind2, unit2, to_base(kind, unit, D(str(x)), marla), marla)


def show(x: D, digits: int) -> str:
    """Rounded to `digits` significant digits, with thousands commas, no exponent for everyday sizes."""
    if x == 0:
        return "0"
    with localcontext() as ctx:
        ctx.prec = 60
        exp = x.adjusted()
        r = x.quantize(D(1).scaleb(exp - digits + 1), rounding=ROUND_HALF_UP)
        if r.adjusted() > exp:      # 9.999 -> 10.00: one digit more before the point
            r = x.quantize(D(1).scaleb(exp - digits + 2), rounding=ROUND_HALF_UP)
        if abs(r) >= D("1e15") or abs(r) < D("1e-9"):
            m = f"{r:.{digits - 1}E}"
            mant, e = m.split("E")
            return f"{mant.rstrip('0').rstrip('.')} \u00d7 10^{int(e)}"
        s = f"{r.normalize():f}" if r != r.to_integral_value() else f"{r.to_integral_value():f}"
    whole, _, frac = s.lstrip("-").partition(".")
    return ("-" if r < 0 else "") + f"{int(whole):,}" + (f".{frac}" if frac else "")


def run(v: dict) -> Result:
    digits = int(number(str(v.get("digits") or "6"), "Significant digits", minimum=1, maximum=15, integer=True))
    marla_choice = v.get("marla") or next(iter(MARLA_SIZES))
    if marla_choice not in MARLA_SIZES:
        fail("Choose the size of a marla.")
    marla = MARLA_SIZES[marla_choice]
    raw = str(v.get("value") or "").strip()
    if not raw:
        fail("Type the value to convert.")
    x = D(str(number(raw, "Value", exponent=True)))
    if abs(x) > MAX_VALUE:
        fail("The value is too large (at most 10^15).")
    kind, unit = split(v.get("from"), "from")
    kind2, unit2 = split(v.get("to"), "to")
    if x < 0 and kind != "Temperature":
        fail(f"A {kind.lower()} cannot be negative.")
    answer = convert(x, v["from"], v["to"], marla)
    one = convert(1, v["from"], v["to"], marla) if kind not in ("Temperature", "Fuel economy") else None
    rows = [[u, show(convert(x, v["from"], f"{kind}: {u}", marla), digits)] for u in UNITS[kind]]
    items = [(f"{show(x, 15)} {unit} =", f"{show(answer, digits)} {unit2}"), ("Kind", kind)]
    if one is not None:
        items += [("1 " + unit.split(" (")[0], f"{show(one, digits)} {unit2}"),
                  ("1 " + unit2.split(" (")[0], f"{show(1 / one, digits) if one else '0'} {unit}")]
    else:
        items += [("Formula", "a scale with an offset (not a plain multiple)" if kind == "Temperature"
                   else "the inverse kind of measure (more km per litre = fewer litres per 100 km)")]
    note = f"Rounded to {digits} significant digits."
    if kind == "Area":
        note += f" A marla is taken as {marla_choice}; a kanal is 20 marla."
    return Result(items=items, columns=[f"{kind} unit", "Value"], rows=rows, note=note)
