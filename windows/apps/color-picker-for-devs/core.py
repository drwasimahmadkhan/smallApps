"""Color Picker for Devs core: read a colour in any common notation, give every code a developer pastes, check
text contrast (WCAG 2.2) and make a tint/shade scale.

Accepted: #RGB, #RGBA, #RRGGBB, #RRGGBBAA, 0xAARRGGBB (Android / C#), rgb()/rgba() with numbers or percentages,
hsl()/hsla() (comma or space syntax, optional "/ alpha"), the 148 CSS colour names, or three plain numbers
"255, 128, 0". Formulas: CSS Color Module Level 4 (HSL to RGB, names) and WCAG 2.2 (relative luminance and
contrast ratio, success criteria 1.4.3 and 1.4.6).
"""
from __future__ import annotations

import math
import re

from smallapps_win.spec import Result, fail, number

COPY_STYLES = ["#RRGGBB", "RRGGBB (no #)", "#rrggbb (lower case)", "rgb(r, g, b)", "hsl(h, s%, l%)",
               "0xFFRRGGBB (Android, C#)"]
STEPS = (0.9, 0.75, 0.5, 0.25, 0.1)   # tint/shade amounts for the scale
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


def _r(x: float) -> int:
    """Round half up (178.5 -> 179), as colour tools do; Python's round() would give 178."""
    return int(math.floor(x + 0.5))


def _channel(text: str, what: str) -> int:
    t = text.strip()
    if t.endswith("%"):
        p = number(t[:-1], what, minimum=0, maximum=100)
        return _r(p * 255 / 100)
    return int(number(t, what, minimum=0, maximum=255, integer=True))


def _alpha(text: str | None) -> float:
    if text is None:
        return 1.0
    t = text.strip()
    if t.endswith("%"):
        return number(t[:-1], "Alpha", minimum=0, maximum=100) / 100
    return number(t, "Alpha", minimum=0, maximum=1)


def _args(body: str) -> tuple[list[str], str | None]:
    """'255, 128, 0' / '255 128 0 / 50%' / '255,128,0,0.5' -> (three parts, alpha or None)."""
    alpha = None
    if "/" in body:
        body, alpha = body.split("/", 1)
    parts = [p for p in re.split(r"[,\s]+", body.strip()) if p]
    if len(parts) == 4 and alpha is None:
        parts, alpha = parts[:3], parts[3]
    if len(parts) != 3:
        fail("A colour needs three values (red, green, blue or hue, saturation, lightness).")
    return parts, alpha


def hsl_to_rgb(h: float, s: float, l: float) -> tuple[int, int, int]:
    """h degrees, s and l from 0 to 1 (CSS Color 4 formula)."""
    h = h % 360
    c = (1 - abs(2 * l - 1)) * s
    x = c * (1 - abs((h / 60) % 2 - 1))
    m = l - c / 2
    r1, g1, b1 = [(c, x, 0), (x, c, 0), (0, c, x), (0, x, c), (x, 0, c), (c, 0, x)][int(h // 60) % 6]
    return tuple(_r((v + m) * 255) for v in (r1, g1, b1))


def parse(text) -> tuple[tuple[int, int, int], float]:
    """Any accepted notation -> ((r, g, b), alpha 0..1)."""
    t = " ".join(str(text or "").strip().lower().split())
    if not t:
        fail("Type a colour, e.g. #3554d1, rgb(53, 84, 209), hsl(229, 61%, 51%) or tomato.")
    if t in CSS_COLORS:
        return tuple(bytes.fromhex(CSS_COLORS[t])), 1.0
    if t == "transparent":
        return (0, 0, 0), 0.0
    m = re.fullmatch(r"0x([0-9a-f]{8})", t)
    if m:
        a, r, g, b = bytes.fromhex(m[1])
        return (r, g, b), a / 255
    m = re.fullmatch(r"#?([0-9a-f]{3,8})", t)
    if m and len(m[1]) in (3, 4, 6, 8) and (t.startswith("#") or len(m[1]) in (6, 8)):
        h = m[1]
        if len(h) <= 4:
            h = "".join(ch * 2 for ch in h)
        vals = bytes.fromhex(h)
        return tuple(vals[:3]), (vals[3] / 255 if len(vals) == 4 else 1.0)
    m = re.fullmatch(r"(rgba?|hsla?)\((.*)\)", t)
    if m:
        parts, alpha = _args(m[2])
        if m[1].startswith("rgb"):
            rgb = tuple(_channel(p, n) for p, n in zip(parts, ("Red", "Green", "Blue")))
        else:
            hue = number(parts[0].removesuffix("deg"), "Hue", minimum=-3600, maximum=3600)
            sat, light = (number(p.removesuffix("%"), n, minimum=0, maximum=100) / 100
                          for p, n in zip(parts[1:], ("Saturation", "Lightness")))
            rgb = hsl_to_rgb(hue, sat, light)
        return rgb, _alpha(alpha)
    if re.fullmatch(r"[\d.%\s,/]+", t):
        parts, alpha = _args(t)
        return tuple(_channel(p, n) for p, n in zip(parts, ("Red", "Green", "Blue"))), _alpha(alpha)
    if re.fullmatch(r"#?[0-9a-z]+", t) and t.startswith("#"):
        fail(f'"{text}" is not a hex colour. Use 3, 4, 6 or 8 hex digits (0-9, a-f), e.g. #3554d1.')
    fail(f'"{text}" is not a colour this app knows. Try #3554d1, rgb(53, 84, 209), hsl(229, 61%, 51%) or a '
         "CSS name such as tomato.")


def hex_of(rgb) -> str:
    return "#%02X%02X%02X" % tuple(rgb)


def hsl(rgb) -> tuple[int, int, int]:
    r, g, b = (c / 255 for c in rgb)
    mx, mn = max(r, g, b), min(r, g, b)
    l = (mx + mn) / 2
    d = mx - mn
    if d == 0:
        return 0, 0, _r(l * 100)
    s = d / (1 - abs(2 * l - 1))
    if mx == r:
        h = ((g - b) / d) % 6
    elif mx == g:
        h = (b - r) / d + 2
    else:
        h = (r - g) / d + 4
    return _r(h * 60) % 360, _r(s * 100), _r(l * 100)


def luminance(rgb) -> float:
    """WCAG 2.2 relative luminance."""
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def over(rgb, alpha: float, background) -> tuple[int, int, int]:
    """A see-through colour as it looks over an opaque background."""
    return tuple(_r(c * alpha + bg * (1 - alpha)) for c, bg in zip(rgb, background))


def ratio_text(ratio: float) -> str:
    """Two decimals, cut not rounded (as the WebAIM checker shows it), so 4.499 shows 4.49 and never looks like a
    pass at 4.50."""
    return f"{math.floor(ratio * 100 + 1e-9) / 100:.2f}"


def wcag(ratio: float) -> str:
    """Which WCAG 2.2 levels the ratio meets, for normal and large text (18 pt, or 14 pt bold)."""
    # compare the ratio as shown (2 decimals), as WCAG checkers do; 4.499 is not rounded up to pass
    r = math.floor(ratio * 100 + 1e-9) / 100
    if r >= 7:
        return "AAA for all text"
    if r >= 4.5:
        return "AA for all text, AAA for large text"
    if r >= 3:
        return "AA for large text only (and for icons and borders)"
    return "fails: too faint for text"


def mix(rgb, target, amount: float) -> tuple[int, int, int]:
    return tuple(_r(c + (t - c) * amount) for c, t in zip(rgb, target))


def copy_text(rgb, style: str) -> str:
    h = hex_of(rgb)
    if style == COPY_STYLES[1]:
        return h[1:]
    if style == COPY_STYLES[2]:
        return h.lower()
    if style == COPY_STYLES[3]:
        return "rgb(%d, %d, %d)" % tuple(rgb)
    if style == COPY_STYLES[4]:
        return "hsl(%d, %d%%, %d%%)" % hsl(rgb)
    if style == COPY_STYLES[5]:
        return "0xFF" + h[1:]
    return h


def report(text, against="white", style=COPY_STYLES[0]) -> tuple[Result, str]:
    """(result, the text to copy)."""
    if style not in COPY_STYLES:
        fail("Choose what to copy.")
    rgb, a = parse(text)
    bg_text = str(against or "").strip() or "white"
    bg, bg_a = parse(bg_text)
    if bg_a < 1:
        fail("The background to check against must be solid (no transparency).")
    h, s, l = hsl(rgb)
    a255 = _r(a * 255)
    seen = over(rgb, a, bg) if a < 1 else rgb
    ratio = contrast(seen, bg)
    names = [n for n, v in CSS_COLORS.items() if v == hex_of(rgb)[1:].lower()]
    items = [("HEX", hex_of(rgb))]
    if a < 1:
        items.append(("HEX with alpha", hex_of(rgb) + "%02X" % a255))
        items.append(("rgba()", "rgba(%d, %d, %d, %s)" % (*rgb, f"{a:.3g}")))
    items += [("rgb()", "rgb(%d, %d, %d)" % rgb), ("hsl()", f"hsl({h}, {s}%, {l}%)"),
              ("Android / C# ARGB", "0x%02X%s" % (a255, hex_of(rgb)[1:])),
              ("Swift / UIColor", "UIColor(red: %.3f, green: %.3f, blue: %.3f, alpha: %.3f)" % (*(c / 255 for c in rgb), a)),
              ("CSS name", ", ".join(names) if names else "none (not one of the 148 named colours)"),
              (f"Contrast on {bg_text}", f"{ratio_text(ratio)} : 1, {wcag(ratio)}"),
              ("Best text colour on it", "black" if contrast(seen, (0, 0, 0)) >= contrast(seen, (255, 255, 255)) else "white")]
    rows = []
    for label, target, amounts in (("tint", (255, 255, 255), STEPS), ("shade", (0, 0, 0), STEPS[::-1])):
        for amt in amounts:
            c = mix(rgb, target, amt)
            rows.append([f"{int(amt * 100)}% {label}", hex_of(c), "%d, %d, %d" % c,
                         ratio_text(contrast(c, (255, 255, 255))), ratio_text(contrast(c, (0, 0, 0)))])
        if label == "tint":
            rows.append(["the colour", hex_of(rgb), "%d, %d, %d" % rgb, ratio_text(contrast(rgb, (255, 255, 255))),
                         ratio_text(contrast(rgb, (0, 0, 0)))])
    note = ("Tints mix with white and shades with black in sRGB. Contrast follows WCAG 2.2: 4.5 : 1 for body text, "
            "3 : 1 for large text.")
    if a < 1:
        note += f" The see-through colour was checked as it looks over {bg_text}."
    res = Result(items=items, columns=["Step", "HEX", "RGB", "Contrast on white", "Contrast on black"], rows=rows,
                 note=note)
    return res, copy_text(rgb, style)
