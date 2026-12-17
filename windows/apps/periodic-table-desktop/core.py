"""Periodic Table (desktop) core: every element with its details, a molar mass calculator and lists.

Atomic weights are the IUPAC abridged standard atomic weights (to 4 or 5 significant figures, as printed in
school and FSc tables). For elements with no stable isotope the mass number of the longest-lived isotope is
given in brackets, e.g. Tc [97]. Electronegativity is the Pauling value where it is well established; it is
left out for noble gases and for heavy elements without an agreed value.

Electron configurations follow the Aufbau (n + l) order with the known exceptions (Cr, Cu, Nb, Mo, Ru, Rh,
Pd, Ag, La, Ce, Gd, Pt, Au, Ac, Th, Pa, U, Np, Cm, Lr). For elements from 104 on they are predictions.
"""
from __future__ import annotations

import difflib
import re
from decimal import ROUND_HALF_UP, Decimal

from smallapps_win.spec import Result, fail, number

# Z symbol name weight (brackets = mass number of the longest-lived isotope) Pauling electronegativity
_DATA = """
1 H Hydrogen 1.008 2.20|2 He Helium 4.0026 -|3 Li Lithium 6.94 0.98|4 Be Beryllium 9.0122 1.57|5 B Boron 10.81 2.04
6 C Carbon 12.011 2.55|7 N Nitrogen 14.007 3.04|8 O Oxygen 15.999 3.44|9 F Fluorine 18.998 3.98|10 Ne Neon 20.180 -
11 Na Sodium 22.990 0.93|12 Mg Magnesium 24.305 1.31|13 Al Aluminium 26.982 1.61|14 Si Silicon 28.085 1.90
15 P Phosphorus 30.974 2.19|16 S Sulfur 32.06 2.58|17 Cl Chlorine 35.45 3.16|18 Ar Argon 39.95 -
19 K Potassium 39.098 0.82|20 Ca Calcium 40.078 1.00|21 Sc Scandium 44.956 1.36|22 Ti Titanium 47.867 1.54
23 V Vanadium 50.942 1.63|24 Cr Chromium 51.996 1.66|25 Mn Manganese 54.938 1.55|26 Fe Iron 55.845 1.83
27 Co Cobalt 58.933 1.88|28 Ni Nickel 58.693 1.91|29 Cu Copper 63.546 1.90|30 Zn Zinc 65.38 1.65
31 Ga Gallium 69.723 1.81|32 Ge Germanium 72.630 2.01|33 As Arsenic 74.922 2.18|34 Se Selenium 78.971 2.55
35 Br Bromine 79.904 2.96|36 Kr Krypton 83.798 3.00|37 Rb Rubidium 85.468 0.82|38 Sr Strontium 87.62 0.95
39 Y Yttrium 88.906 1.22|40 Zr Zirconium 91.224 1.33|41 Nb Niobium 92.906 1.6|42 Mo Molybdenum 95.95 2.16
43 Tc Technetium [97] 1.9|44 Ru Ruthenium 101.07 2.2|45 Rh Rhodium 102.91 2.28|46 Pd Palladium 106.42 2.20
47 Ag Silver 107.87 1.93|48 Cd Cadmium 112.41 1.69|49 In Indium 114.82 1.78|50 Sn Tin 118.71 1.96
51 Sb Antimony 121.76 2.05|52 Te Tellurium 127.60 2.1|53 I Iodine 126.90 2.66|54 Xe Xenon 131.29 2.6
55 Cs Caesium 132.91 0.79|56 Ba Barium 137.33 0.89|57 La Lanthanum 138.91 1.10|58 Ce Cerium 140.12 1.12
59 Pr Praseodymium 140.91 1.13|60 Nd Neodymium 144.24 1.14|61 Pm Promethium [145] -|62 Sm Samarium 150.36 1.17
63 Eu Europium 151.96 -|64 Gd Gadolinium 157.25 1.20|65 Tb Terbium 158.93 -|66 Dy Dysprosium 162.50 1.22
67 Ho Holmium 164.93 1.23|68 Er Erbium 167.26 1.24|69 Tm Thulium 168.93 1.25|70 Yb Ytterbium 173.05 -
71 Lu Lutetium 174.97 1.27|72 Hf Hafnium 178.49 1.3|73 Ta Tantalum 180.95 1.5|74 W Tungsten 183.84 2.36
75 Re Rhenium 186.21 1.9|76 Os Osmium 190.23 2.2|77 Ir Iridium 192.22 2.20|78 Pt Platinum 195.08 2.28
79 Au Gold 196.97 2.54|80 Hg Mercury 200.59 2.00|81 Tl Thallium 204.38 1.62|82 Pb Lead 207.2 2.33
83 Bi Bismuth 208.98 2.02|84 Po Polonium [209] 2.0|85 At Astatine [210] 2.2|86 Rn Radon [222] -
87 Fr Francium [223] 0.7|88 Ra Radium [226] 0.9|89 Ac Actinium [227] 1.1|90 Th Thorium 232.04 1.3
91 Pa Protactinium 231.04 1.5|92 U Uranium 238.03 1.38|93 Np Neptunium [237] 1.36|94 Pu Plutonium [244] 1.28
95 Am Americium [243] -|96 Cm Curium [247] -|97 Bk Berkelium [247] -|98 Cf Californium [251] -
99 Es Einsteinium [252] -|100 Fm Fermium [257] -|101 Md Mendelevium [258] -|102 No Nobelium [259] -
103 Lr Lawrencium [266] -|104 Rf Rutherfordium [267] -|105 Db Dubnium [268] -|106 Sg Seaborgium [269] -
107 Bh Bohrium [270] -|108 Hs Hassium [269] -|109 Mt Meitnerium [278] -|110 Ds Darmstadtium [281] -
111 Rg Roentgenium [282] -|112 Cn Copernicium [285] -|113 Nh Nihonium [286] -|114 Fl Flerovium [289] -
115 Mc Moscovium [290] -|116 Lv Livermorium [293] -|117 Ts Tennessine [294] -|118 Og Oganesson [294] -
"""

ELEMENTS: list[dict] = []
for _part in re.split(r"[|\n]", _DATA.strip()):
    _z, _sym, _name, _w, _en = _part.split()
    ELEMENTS.append({"z": int(_z), "symbol": _sym, "name": _name, "weight": Decimal(_w.strip("[]")),
                     "stable": not _w.startswith("["), "en": None if _en == "-" else _en})
BY_SYMBOL = {e["symbol"]: e for e in ELEMENTS}
OTHER_NAMES = {"aluminum": 13, "sulphur": 16, "cesium": 55, "natrium": 11, "kalium": 19, "ferrum": 26,
               "cuprum": 29, "argentum": 47, "aurum": 79, "plumbum": 82, "stannum": 50, "hydrargyrum": 80,
               "wolfram": 74, "stibium": 51}

NOBLE = [2, 10, 18, 36, 54, 86, 118]
METALLOIDS = {5, 14, 32, 33, 51, 52}
NONMETALS = {1, 6, 7, 8, 15, 16, 34}
HALOGENS = {9, 17, 35, 53, 85, 117}
GASES = {1, 2, 7, 8, 9, 10, 17, 18, 36, 54, 86}
LIQUIDS = {35, 80}
EXCEPTIONS = {  # outer subshells that differ from the plain Aufbau order
    24: {"3d": 5, "4s": 1}, 29: {"3d": 10, "4s": 1}, 41: {"4d": 4, "5s": 1}, 42: {"4d": 5, "5s": 1},
    44: {"4d": 7, "5s": 1}, 45: {"4d": 8, "5s": 1}, 46: {"4d": 10, "5s": 0}, 47: {"4d": 10, "5s": 1},
    57: {"4f": 0, "5d": 1}, 58: {"4f": 1, "5d": 1}, 64: {"4f": 7, "5d": 1}, 78: {"5d": 9, "6s": 1},
    79: {"5d": 10, "6s": 1}, 89: {"5f": 0, "6d": 1}, 90: {"5f": 0, "6d": 2}, 91: {"5f": 2, "6d": 1},
    92: {"5f": 3, "6d": 1}, 93: {"5f": 4, "6d": 1}, 96: {"5f": 7, "6d": 1}, 103: {"6d": 0, "7p": 1},
}
AVOGADRO = Decimal("6.02214076e23")   # exact since 2019
ACTIONS = ["Look up an element", "Molar mass of a formula", "List elements"]
LISTS = ["All elements", "A group (1-18)", "A period (1-7)", "Metals", "Non-metals", "Metalloids", "Noble gases",
         "Halogens", "Alkali metals", "Alkaline earth metals", "Transition metals", "Lanthanides", "Actinides",
         "Gases at room temperature", "Liquids at room temperature", "Radioactive (no stable isotope)"]
MAX_FORMULA = 120
MAX_COUNT = 10 ** 6


# ---------- facts worked out from the atomic number ----------

def period_of(z: int) -> int:
    return next(i + 1 for i, last in enumerate(NOBLE) if z <= last)


def group_of(z: int) -> int | None:
    """Group 1-18, or None for the lanthanides and actinides (57-71, 89-103)."""
    p = period_of(z)
    start = ([0] + NOBLE)[p - 1]
    pos = z - start
    if p == 1:
        return 1 if z == 1 else 18
    if p in (2, 3):
        return pos if pos <= 2 else pos + 10
    if p in (4, 5):
        return pos
    if 3 <= pos <= 17:
        return None
    return pos if pos <= 2 else pos - 14


def category(z: int) -> str:
    g = group_of(z)
    if 57 <= z <= 71:
        return "Lanthanide"
    if 89 <= z <= 103:
        return "Actinide"
    if z in NOBLE:
        return "Noble gas"
    if z in HALOGENS:
        return "Halogen"
    if z in METALLOIDS:
        return "Metalloid"
    if z in NONMETALS:
        return "Non-metal"
    if g == 1:
        return "Alkali metal"
    if g == 2:
        return "Alkaline earth metal"
    if 3 <= g <= 12:
        return "Transition metal"
    return "Post-transition metal"


def block_of(z: int) -> str:
    if 57 <= z <= 71 or 89 <= z <= 103:
        return "f"
    g = group_of(z)
    if g in (1, 2) or z == 2:
        return "s"
    return "d" if 3 <= g <= 12 else "p"


def state(z: int) -> str:
    if z >= 100:
        return "Unknown (made only a few atoms at a time)"
    return "Gas" if z in GASES else "Liquid" if z in LIQUIDS else "Solid"


_ORDER = sorted(((n, l) for n in range(1, 8) for l in range(0, 4) if l < n), key=lambda t: (t[0] + t[1], t[0]))
_LETTER = "spdf"


def configuration(z: int) -> str:
    """'[Ar] 3d6 4s2' for iron: the noble-gas core, then the outer subshells in order of n."""
    filled = configuration_parts(z)
    filled.update(EXCEPTIONS.get(z, {}))
    core_z = max([g for g in NOBLE if g < z], default=0)
    core = configuration_parts(core_z) if core_z else {}
    outer = {k: v for k, v in filled.items() if v and core.get(k) != v}
    shown = " ".join(f"{k}{v}" for k, v in sorted(outer.items(), key=lambda kv: (int(kv[0][0]), _LETTER.index(kv[0][1]))))
    prefix = f"[{next(e['symbol'] for e in ELEMENTS if e['z'] == core_z)}] " if core_z else ""
    return (prefix + shown).strip()


def configuration_parts(z: int) -> dict[str, int]:
    filled: dict[str, int] = {}
    left = z
    for n, l in _ORDER:
        if left <= 0:
            break
        take = min(left, 2 * (2 * l + 1))
        filled[f"{n}{_LETTER[l]}"] = take
        left -= take
    return filled


def valence_electrons(z: int) -> str:
    g = group_of(z)
    if z == 2:
        return "2"
    if g in (1, 2):
        return str(g)
    if g and g >= 13:
        return str(g - 10)
    return "varies (d/f-block)"


def weight_text(e: dict) -> str:
    return str(e["weight"]) if e["stable"] else f"[{e['weight']}]"


# ---------- finding an element ----------

def find(value) -> dict:
    t = " ".join(str(value or "").split())
    if not t:
        fail("Type an element: its symbol (Fe), name (iron) or atomic number (26).")
    if re.fullmatch(r"\d+", t):
        z = int(number(t, "Atomic number", integer=True, minimum=1, maximum=118))
        return ELEMENTS[z - 1]
    if re.fullmatch(r"[A-Za-z]{1,3}", t):
        sym = t[0].upper() + t[1:].lower()
        if sym in BY_SYMBOL:
            return BY_SYMBOL[sym]
    low = t.lower()
    for e in ELEMENTS:
        if e["name"].lower() == low:
            return e
    if low in OTHER_NAMES:
        return ELEMENTS[OTHER_NAMES[low] - 1]
    names = [e["name"].lower() for e in ELEMENTS] + list(OTHER_NAMES)
    close = difflib.get_close_matches(low, names, n=3, cutoff=0.7)
    hint = f" Did you mean {', '.join(c.title() for c in close)}?" if close else ""
    fail(f"\"{t}\" is not an element symbol, name or number from 1 to 118.{hint}")


def details(e: dict) -> Result:
    z = e["z"]
    g = group_of(z)
    items = [(f"{e['symbol']} — {e['name']}", f"atomic number {z}"),
             ("Atomic mass", f"{weight_text(e)} " + ("g/mol" if e["stable"] else "(mass number of the longest-lived isotope)")),
             ("Group", str(g) if g else ("lanthanides (f-block, row below the table)" if z < 89
                                         else "actinides (f-block, row below the table)")),
             ("Period", str(period_of(z))), ("Block", block_of(z)), ("Type", category(z)),
             ("Electron configuration", configuration(z) + (" (predicted)" if z >= 104 else "")),
             ("Valence electrons", valence_electrons(z)),
             ("Electronegativity (Pauling)", e["en"] or "not listed"),
             ("State at room temperature", state(z)),
             ("Radioactive", "no" if e["stable"] and z not in (90, 91, 92) else "yes")]
    near = [x for x in ELEMENTS if group_of(x["z"]) == g and g] if g else \
        [x for x in ELEMENTS if (57 <= x["z"] <= 71) == (z < 89) and (57 <= x["z"] <= 71 or 89 <= x["z"] <= 103)]
    return Result(items=items, columns=["Z", "Symbol", "Name", "Atomic mass", "Period"],
                  rows=[[x["z"], x["symbol"], x["name"], weight_text(x), period_of(x["z"])] for x in near],
                  note=(f"The table lists group {g}." if g else "The table lists the series.") +
                  " Atomic masses are IUPAC abridged standard atomic weights.")


# ---------- molar mass ----------

_FTOKEN = re.compile(r"\s*(?:([A-Z][a-z]?)|(\d+)|([(\[{])|([)\]}])|([·.*•]))")


def parse_formula(text: str) -> dict[str, int]:
    """'CuSO4·5H2O' -> {'Cu': 1, 'S': 1, 'O': 9, 'H': 10}. Brackets ( ) [ ] { } and hydrate dots allowed."""
    t = str(text or "").strip()
    if not t:
        fail("Type a chemical formula, like H2SO4, Ca(OH)2 or CuSO4·5H2O.")
    if len(t) > MAX_FORMULA:
        fail(f"The formula is too long (at most {MAX_FORMULA} characters).")
    if re.search(r"[+\-^]|\d[+-]$", t):
        fail("Leave out charges (+, -, ^): type the neutral formula, e.g. SO4 for the sulfate group.")
    parts = re.split(r"\s*[·.*•]\s*", t)   # CuSO4·5H2O -> CuSO4 and 5H2O
    total: dict[str, int] = {}
    for idx, part in enumerate(parts):
        if not part:
            fail(f"\"{t}\" has an empty part around a dot.")
        m = re.match(r"(\d+)\s*", part)
        if m and idx == 0:
            fail(f"\"{t}\" starts with a number. Type the formula of one unit (H2O, not 2H2O); numbers in front "
                 "belong only after a dot, as in CuSO4·5H2O.")
        mult = int(m.group(1)) if m else 1
        body = part[m.end():] if m else part
        if mult == 0:
            fail("A count of 0 in front of a part of the formula makes no sense.")
        for k, v in _group(body, t).items():
            total[k] = total.get(k, 0) + v * mult
            if total[k] > MAX_COUNT:
                fail(f"The formula has too many {k} atoms (at most {MAX_COUNT:,}).")
    return total


def _group(body: str, whole: str) -> dict[str, int]:
    stack: list[dict[str, int]] = [{}]
    opens: list[str] = []
    i = 0
    pairs = {")": "(", "]": "[", "}": "{"}
    while i < len(body):
        m = _FTOKEN.match(body, i)
        if not m or m.end() == i:
            ch = body[i:].strip()[:1]
            if ch.islower():
                fail(f"\"{whole}\": element symbols start with a capital letter (Co is cobalt, CO is carbon monoxide). "
                     f"Check \"{ch}\".")
            fail(f"\"{whole}\" has \"{ch}\", which is not part of a formula.")
        sym, num, op, cl, _ = m.groups()
        i = m.end()
        count = 1
        n = re.match(r"\d+", body[i:])
        if sym:
            if sym not in BY_SYMBOL:
                close = [s for s in BY_SYMBOL if s.lower() == sym.lower()]
                fail(f"\"{sym}\" in \"{whole}\" is not an element symbol." + (f" Did you mean {close[0]}?" if close else ""))
            if n:
                count = int(n.group())
                i += n.end()
                if count == 0:
                    fail(f"\"{whole}\": {sym}0 means no {sym} atoms; leave it out.")
            stack[-1][sym] = stack[-1].get(sym, 0) + count
        elif op:
            stack.append({})
            opens.append(op)
        elif cl:
            if not opens or opens[-1] != pairs[cl]:
                fail(f"\"{whole}\" has a \"{cl}\" that does not match an opening bracket.")
            opens.pop()
            if n:
                count = int(n.group())
                i += n.end()
            inner = stack.pop()
            if not inner:
                fail(f"\"{whole}\" has empty brackets.")
            for k, v in inner.items():
                stack[-1][k] = stack[-1].get(k, 0) + v * count
        elif num:
            fail(f"\"{whole}\": the number {num} must come right after an element or a bracket (or at the start "
                 "of a hydrate part like 5H2O).")
    if opens:
        fail(f"\"{whole}\" has a \"{opens[-1]}\" that is never closed.")
    if not stack[0]:
        fail(f"\"{whole}\" has no elements in it.")
    return stack[0]


def r2(d: Decimal, places: str = "0.001") -> str:
    return str(d.quantize(Decimal(places), rounding=ROUND_HALF_UP))


def molar_mass(formula: str, grams_text: str = "") -> Result:
    counts = parse_formula(formula)
    # Hill order: C first, then H, then A-Z; without carbon everything A-Z
    order = sorted(counts, key=lambda s: (s != "C", s != "H", s)) if "C" in counts else sorted(counts)
    mm = sum(BY_SYMBOL[s]["weight"] * c for s, c in counts.items())
    rows = []
    for s in order:
        part = BY_SYMBOL[s]["weight"] * counts[s]
        rows.append([s, BY_SYMBOL[s]["name"], counts[s], weight_text(BY_SYMBOL[s]), r2(part),
                     f"{r2(part * 100 / mm, '0.01')}%"])
    items = [("Molar mass", f"{r2(mm, '0.01')} g/mol"), ("More exactly", f"{r2(mm)} g/mol"),
             ("Atoms in one formula unit", f"{sum(counts.values()):,}"),
             ("Elements", ", ".join(order))]
    g = str(grams_text or "").strip()
    if g:
        grams = Decimal(str(number(g, "Mass in grams", positive=True, maximum=1e12)))
        moles = grams / mm
        items.append((f"{g} g is", f"{moles.quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)} mol"))
        items.append(("Formula units (particles)", f"{moles * AVOGADRO:.4E}".replace("E+", " x 10^")))
    note = "Mass % = (atomic mass x count) / molar mass x 100. Molar mass in g/mol equals the formula mass in u."
    if any(not BY_SYMBOL[s]["stable"] for s in counts):
        note += " Elements in brackets have no stable isotope; their mass number was used."
    return Result(items=items, columns=["Symbol", "Element", "Count", "Atomic mass", "Mass (g/mol)", "Mass %"],
                  rows=rows, note=note)


# ---------- lists ----------

def element_list(kind: str, value) -> Result:
    if kind not in LISTS:
        fail("Choose which elements to list.")
    tests = {
        "All elements": lambda z: True,
        "Metals": lambda z: category(z) not in ("Non-metal", "Noble gas", "Halogen", "Metalloid"),
        "Non-metals": lambda z: category(z) in ("Non-metal", "Noble gas", "Halogen"),
        "Metalloids": lambda z: z in METALLOIDS,
        "Noble gases": lambda z: z in NOBLE,
        "Halogens": lambda z: z in HALOGENS,
        "Alkali metals": lambda z: category(z) == "Alkali metal",
        "Alkaline earth metals": lambda z: category(z) == "Alkaline earth metal",
        "Transition metals": lambda z: category(z) == "Transition metal",
        "Lanthanides": lambda z: category(z) == "Lanthanide",
        "Actinides": lambda z: category(z) == "Actinide",
        "Gases at room temperature": lambda z: z in GASES,
        "Liquids at room temperature": lambda z: z in LIQUIDS,
        "Radioactive (no stable isotope)": lambda z: not ELEMENTS[z - 1]["stable"] or z in (90, 91, 92),
    }
    title = kind
    if kind == "A group (1-18)":
        g = int(number(value, "Group number", integer=True, minimum=1, maximum=18))
        test, title = (lambda z: group_of(z) == g), f"Group {g}"
    elif kind == "A period (1-7)":
        p = int(number(value, "Period number", integer=True, minimum=1, maximum=7))
        test, title = (lambda z: period_of(z) == p), f"Period {p}"
    else:
        test = tests[kind]
    rows = [[e["z"], e["symbol"], e["name"], weight_text(e), group_of(e["z"]) or "f", period_of(e["z"]),
             category(e["z"]), e["en"] or ""] for e in ELEMENTS if test(e["z"])]
    return Result(items=[("List", title), ("Elements", str(len(rows))),
                         ("Lightest", f"{rows[0][2]} ({rows[0][3]})"), ("Heaviest", f"{rows[-1][2]} ({rows[-1][3]})")],
                  columns=["Z", "Symbol", "Name", "Atomic mass", "Group", "Period", "Type", "Electronegativity"],
                  rows=rows, note="Group f = lanthanide or actinide (the two rows under the main table).")


def run(v: dict) -> Result:
    action = v.get("action")
    if action == ACTIONS[0]:
        return details(find(v.get("element")))
    if action == ACTIONS[1]:
        return molar_mass(v.get("formula"), v.get("grams"))
    if action == ACTIONS[2]:
        return element_list(v.get("list"), v.get("list_number"))
    fail("Choose what to do.")
