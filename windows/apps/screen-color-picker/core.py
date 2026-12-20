"""Screen Color Picker core: turn the pixels around a screen point into colour codes, and keep a colour log.

The pure part (colour maths, sampling a captured picture, the CSV log) is here and tested anywhere; app.py
reads the mouse position and grabs the small patch of screen with Pillow on Windows.

Colour maths follows the usual definitions (CSS Color Module Level 4 for HSL and named colours; HSV and CMYK
as in common design tools, CMYK being the simple device-free formula, not a printer profile). The nearest
named colour is the CSS colour with the smallest CIE76 difference (distance in CIELAB, D65 white).
"""
from __future__ import annotations

import csv
import io
import math
from datetime import datetime
from pathlib import Path

from smallapps_win.files import csv_safe_cell
from smallapps_win.spec import Result, fail, number

POINTER, POSITION, HISTORY = "Colour under the mouse pointer", "Colour at a screen position", "Show my saved colours"
MODES = [POINTER, POSITION, HISTORY]
AREAS = {"1 pixel (exact)": 1, "3 × 3 average": 3, "5 × 5 average": 5, "9 × 9 average": 9}
GRID = 2                      # the table shows 2 pixels each side of the point: a 5 × 5 close-up
LOG_COLUMNS = ["Time", "Name", "HEX", "R", "G", "B", "X", "Y"]
MAX_LOG_BYTES = 20 * 1024 * 1024
MAX_COORD = 32768
CSS_COLORS = {
    "aliceblue": "f0f8ff", "antiquewhite": "faebd7", "aqua": "00ffff", "aquamarine": "7fffd4", "azure": "f0ffff",
    "beige": "f5f5dc", "bisque": "ffe4c4", "black": "000000", "blanchedalmond": "ffebcd", "blue": "0000ff",
    "blueviolet": "8a2be2", "brown": "a52a2a", "burlywood": "deb887", "cadetblue": "5f9ea0",
    "chartreuse": "7fff00", "chocolate": "d2691e", "coral": "ff7f50", "cornflowerblue": "6495ed",
    "cornsilk": "fff8dc", "crimson": "dc143c", "cyan": "00ffff", "darkblue": "00008b", "darkcyan": "008b8b",
    "darkgoldenrod": "b8860b", "darkgray": "a9a9a9", "darkgreen": "006400", "darkgrey": "a9a9a9",
    "darkkhaki": "bdb76b", "darkmagenta": "8b008b", "darkolivegreen": "556b2f", "darkorange": "ff8c00",
    "darkorchid": "9932cc", "darkred": "8b0000", "darksalmon": "e9967a", "darkseagreen": "8fbc8f",
    "darkslateblue": "483d8b", "darkslategray": "2f4f4f", "darkslategrey": "2f4f4f", "darkturquoise": "00ced1",
    "darkviolet": "9400d3", "deeppink": "ff1493", "deepskyblue": "00bfff", "dimgray": "696969",
    "dimgrey": "696969", "dodgerblue": "1e90ff", "firebrick": "b22222", "floralwhite": "fffaf0",
    "forestgreen": "228b22", "fuchsia": "ff00ff", "gainsboro": "dcdcdc", "ghostwhite": "f8f8ff", "gold": "ffd700",
    "goldenrod": "daa520", "gray": "808080", "green": "008000", "greenyellow": "adff2f", "grey": "808080",
    "honeydew": "f0fff0", "hotpink": "ff69b4", "indianred": "cd5c5c", "indigo": "4b0082", "ivory": "fffff0",
    "khaki": "f0e68c", "lavender": "e6e6fa", "lavenderblush": "fff0f5", "lawngreen": "7cfc00",
    "lemonchiffon": "fffacd", "lightblue": "add8e6", "lightcoral": "f08080", "lightcyan": "e0ffff",
    "lightgoldenrodyellow": "fafad2", "lightgray": "d3d3d3", "lightgreen": "90ee90", "lightgrey": "d3d3d3",
    "lightpink": "ffb6c1", "lightsalmon": "ffa07a", "lightseagreen": "20b2aa", "lightskyblue": "87cefa",
    "lightslategray": "778899", "lightslategrey": "778899", "lightsteelblue": "b0c4de", "lightyellow": "ffffe0",
    "lime": "00ff00", "limegreen": "32cd32", "linen": "faf0e6", "magenta": "ff00ff", "maroon": "800000",
    "mediumaquamarine": "66cdaa", "mediumblue": "0000cd", "mediumorchid": "ba55d3", "mediumpurple": "9370db",
    "mediumseagreen": "3cb371", "mediumslateblue": "7b68ee", "mediumspringgreen": "00fa9a",
    "mediumturquoise": "48d1cc", "mediumvioletred": "c71585", "midnightblue": "191970", "mintcream": "f5fffa",
    "mistyrose": "ffe4e1", "moccasin": "ffe4b5", "navajowhite": "ffdead", "navy": "000080", "oldlace": "fdf5e6",
    "olive": "808000", "olivedrab": "6b8e23", "orange": "ffa500", "orangered": "ff4500", "orchid": "da70d6",
    "palegoldenrod": "eee8aa", "palegreen": "98fb98", "paleturquoise": "afeeee", "palevioletred": "db7093",
    "papayawhip": "ffefd5", "peachpuff": "ffdab9", "peru": "cd853f", "pink": "ffc0cb", "plum": "dda0dd",
    "powderblue": "b0e0e6", "purple": "800080", "rebeccapurple": "663399", "red": "ff0000",
    "rosybrown": "bc8f8f", "royalblue": "4169e1", "saddlebrown": "8b4513", "salmon": "fa8072",
    "sandybrown": "f4a460", "seagreen": "2e8b57", "seashell": "fff5ee", "sienna": "a0522d", "silver": "c0c0c0",
    "skyblue": "87ceeb", "slateblue": "6a5acd", "slategray": "708090", "slategrey": "708090", "snow": "fffafa",
    "springgreen": "00ff7f", "steelblue": "4682b4", "tan": "d2b48c", "teal": "008080", "thistle": "d8bfd8",
    "tomato": "ff6347", "turquoise": "40e0d0", "violet": "ee82ee", "wheat": "f5deb3", "white": "ffffff",
    "whitesmoke": "f5f5f5", "yellow": "ffff00", "yellowgreen": "9acd32",
}


def hex_of(rgb) -> str:
    return "#%02X%02X%02X" % tuple(rgb)


def hsl(rgb) -> tuple[int, int, int]:
    """(hue degrees, saturation %, lightness %), rounded as colour pickers show them."""
    r, g, b = (c / 255 for c in rgb)
    mx, mn = max(r, g, b), min(r, g, b)
    light = (mx + mn) / 2
    d = mx - mn
    sat = 0.0 if d == 0 else d / (1 - abs(2 * light - 1))
    return round(_hue(r, g, b, mx, d)) % 360, round(sat * 100), round(light * 100)


def hsv(rgb) -> tuple[int, int, int]:
    r, g, b = (c / 255 for c in rgb)
    mx, mn = max(r, g, b), min(r, g, b)
    d = mx - mn
    return round(_hue(r, g, b, mx, d)) % 360, round(0 if mx == 0 else d / mx * 100), round(mx * 100)


def _hue(r, g, b, mx, d) -> float:
    if d == 0:
        return 0.0
    if mx == r:
        h = ((g - b) / d) % 6
    elif mx == g:
        h = (b - r) / d + 2
    else:
        h = (r - g) / d + 4
    return h * 60


def cmyk(rgb) -> tuple[int, int, int, int]:
    r, g, b = (c / 255 for c in rgb)
    k = 1 - max(r, g, b)
    if k >= 1:
        return 0, 0, 0, 100
    return tuple(round((1 - c - k) / (1 - k) * 100) for c in (r, g, b)) + (round(k * 100),)


def _lab(rgb) -> tuple[float, float, float]:
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > (6 / 29) ** 3 else t / (3 * (6 / 29) ** 2) + 4 / 29
    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


_NAMED_LAB = [(name, _lab(bytes.fromhex(h))) for name, h in CSS_COLORS.items()]


def nearest_name(rgb) -> tuple[str, float]:
    """(CSS colour name, CIE76 difference). A difference under about 2.3 is hard to see."""
    lab = _lab(rgb)
    name, best = min(((n, math.dist(lab, l)) for n, l in _NAMED_LAB), key=lambda t: t[1])
    return name, best


def describe(rgb) -> list[tuple[str, str]]:
    h, s, l = hsl(rgb)
    hv, sv, vv = hsv(rgb)
    c, m, y, k = cmyk(rgb)
    name, diff = nearest_name(rgb)
    near = name if diff < 0.5 else f"close to {name} (difference {diff:.1f})"
    return [("HEX", hex_of(rgb)), ("RGB", "rgb(%d, %d, %d)" % tuple(rgb)), ("HSL", f"hsl({h}, {s}%, {l}%)"),
            ("HSV", f"hsv({hv}, {sv}%, {vv}%)"), ("CMYK", f"{c}%, {m}%, {y}%, {k}%"), ("Named colour", near)]


# ---------- sampling a captured patch ----------

def area(value) -> int:
    if value not in AREAS:
        fail("Choose how many pixels to read.")
    return AREAS[value]


def position(text) -> tuple[int, int]:
    """'640, 360' or '640 360' -> (640, 360). Negative values are screens left of or above the main one."""
    parts = [p for p in str(text or "").replace(",", " ").split() if p]
    if len(parts) != 2:
        fail("Type the screen position as x, y (e.g. 640, 360).")
    x, y = (int(number(p, n, integer=True, minimum=-MAX_COORD, maximum=MAX_COORD)) for p, n in zip(parts, "XY"))
    return x, y


def patch_box(point: tuple[int, int], size: int, screen: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    """Pillow bbox (left, top, right, bottom) of the patch to grab around point, kept on the screens.
    screen is (left, top, width, height) of all screens together."""
    x, y = point
    sl, st, sw, sh = screen
    if not (sl <= x < sl + sw and st <= y < st + sh):
        fail(f"({x}, {y}) is off the screen. The screens cover x {sl} to {sl + sw - 1} and y {st} to {st + sh - 1}.")
    r = max(GRID, size // 2)
    return max(sl, x - r), max(st, y - r), min(sl + sw, x + r + 1), min(st + sh, y + r + 1)


def sample(img, origin: tuple[int, int], point: tuple[int, int], size: int) -> dict:
    """Read the grabbed patch. origin: screen position of the patch's top-left pixel.
    Returns {'rgb': averaged colour, 'centre': exact pixel, 'count': pixels averaged, 'grid': 5 × 5 hex codes}."""
    rgb_img = img.convert("RGB")
    ox, oy = origin
    cx, cy = point[0] - ox, point[1] - oy
    if not (0 <= cx < rgb_img.width and 0 <= cy < rgb_img.height):
        fail("The point is outside the captured patch.")
    r = size // 2
    px = [rgb_img.getpixel((cx + dx, cy + dy)) for dy in range(-r, r + 1) for dx in range(-r, r + 1)
          if 0 <= cx + dx < rgb_img.width and 0 <= cy + dy < rgb_img.height]
    avg = tuple(round(sum(p[i] for p in px) / len(px)) for i in range(3))
    grid = [[hex_of(rgb_img.getpixel((cx + dx, cy + dy))) if 0 <= cx + dx < rgb_img.width
             and 0 <= cy + dy < rgb_img.height else "—" for dx in range(-GRID, GRID + 1)]
            for dy in range(-GRID, GRID + 1)]
    return {"rgb": avg, "centre": rgb_img.getpixel((cx, cy)), "count": len(px), "grid": grid}


def result(s: dict, point: tuple[int, int], size: int) -> Result:
    items = describe(s["rgb"])
    x, y = point
    items.append(("Position", f"x {x}, y {y}"))
    if size > 1:
        items.append(("Averaged", f"{s['count']} pixels ({size} × {size}); the exact pixel is {hex_of(s['centre'])}"))
    cols = ["Row"] + [f"x{d:+d}" if d else "x" for d in range(-GRID, GRID + 1)]
    rows = [[f"y{d:+d}" if d else "y"] + line for d, line in zip(range(-GRID, GRID + 1), s["grid"])]
    return Result(items=items, columns=cols, rows=rows,
                  note="The table is a close-up of the pixels around the point (the middle cell is the point).")


# ---------- the colour log (a CSV file the user chooses) ----------

def log_path(value) -> Path | None:
    t = str(value or "").strip().strip('"')
    if not t:
        return None
    p = Path(t)
    if p.suffix.lower() != ".csv":
        fail(f"{p.name} is not a .csv file. Give the colour log a name ending in .csv.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a file.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return p


def label(value) -> str:
    t = " ".join(str(value or "").split())
    if len(t) > 60:
        fail("Keep the colour's name under 60 characters.")
    return t


def read_log(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    try:
        if path.stat().st_size > MAX_LOG_BYTES:
            fail(f"{path.name} is too large to be a colour log.")
        text = path.read_bytes().decode("utf-8-sig")
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except UnicodeDecodeError:
        fail(f"{path.name} is not a UTF-8 CSV file. In Excel use Save As, CSV UTF-8.")
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    rows = [r for r in csv.reader(io.StringIO(text)) if any(c.strip() for c in r)]
    if not rows:
        return []
    if [c.strip() for c in rows[0]] != LOG_COLUMNS:
        fail(f"{path.name} is not a colour log from this app (its first row should be {', '.join(LOG_COLUMNS)}). "
             "Choose a new file name.")
    return [dict(zip(LOG_COLUMNS, r)) for r in rows[1:]]


def add_to_log(path: Path, rgb, point, name: str, when: datetime) -> int:
    """Append one colour (creating the file with a header if new). Never rewrites old rows; if writing fails
    half-way the file is cut back to what it was. Returns how many colours the log holds now."""
    old = read_log(path)
    existed = path.exists()
    size = path.stat().st_size if existed else 0
    blank = not existed or not path.read_bytes().replace(b"\xef\xbb\xbf", b"").strip()
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    if blank:
        w.writerow(LOG_COLUMNS)
    w.writerow([when.strftime("%Y-%m-%d %H:%M:%S"), csv_safe_cell(name), hex_of(rgb), *rgb, *point])
    data = buf.getvalue().encode("utf-8")
    try:
        if existed:
            with open(path, "rb") as f:
                if size and not blank:
                    f.seek(size - 1)
                    if f.read(1) not in (b"\n", b"\r"):
                        data = b"\r\n" + data
            with open(path, "ab") as f:
                try:
                    f.write(data)
                    f.flush()
                except OSError:
                    f.truncate(size)
                    raise
        else:
            with open(path, "xb") as f:
                f.write(b"\xef\xbb\xbf" + data)
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except FileExistsError:
        fail(f"{path.name} was created by another program just now. Try again.")
    except OSError as e:
        fail(f"Could not write to {path.name} ({e.strerror or e}).")
    return len(old) + 1


def history(path: Path | None) -> Result:
    if path is None:
        fail("Choose the colour log file (.csv) to show.")
    rows = read_log(path)
    if not rows:
        return Result(items=[("Saved colours", "0")], note=f"{path.name} has no colours yet.")
    table = [[r.get("Time", ""), r.get("Name", "").lstrip("'"), r.get("HEX", ""),
              f"{r.get('R', '')}, {r.get('G', '')}, {r.get('B', '')}", f"{r.get('X', '')}, {r.get('Y', '')}"]
             for r in reversed(rows)]
    return Result(items=[("Saved colours", str(len(rows))), ("Newest", table[0][2]), ("File", str(path))],
                  columns=["Time", "Name", "HEX", "RGB", "Position"], rows=table, note="Newest first.")
