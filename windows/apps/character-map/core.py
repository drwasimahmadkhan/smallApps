"""Character Map core: find Unicode characters by name, code or block, and inspect pasted text character by
character (to find hidden ones like zero-width spaces). Names come from Python's unicodedata (the Unicode
Character Database of the Python version the app was built with)."""
from __future__ import annotations

import re
import unicodedata

from smallapps_win.spec import fail, number

MODES = ["Search by name or code", "Browse a block", "Inspect text"]
MAX_RESULTS, MAX_TEXT = 5000, 100_000
BLOCKS = [  # (name, first, last) from the Unicode Blocks.txt file
    ("Basic Latin", 0x0000, 0x007F), ("Latin-1 Supplement", 0x0080, 0x00FF), ("Latin Extended-A", 0x0100, 0x017F),
    ("Latin Extended-B", 0x0180, 0x024F), ("IPA Extensions", 0x0250, 0x02AF),
    ("Spacing Modifier Letters", 0x02B0, 0x02FF), ("Combining Diacritical Marks", 0x0300, 0x036F),
    ("Greek and Coptic", 0x0370, 0x03FF), ("Cyrillic", 0x0400, 0x04FF), ("Hebrew", 0x0590, 0x05FF),
    ("Arabic", 0x0600, 0x06FF), ("Syriac", 0x0700, 0x074F), ("Arabic Supplement", 0x0750, 0x077F),
    ("Thaana", 0x0780, 0x07BF), ("Arabic Extended-A", 0x08A0, 0x08FF), ("Devanagari", 0x0900, 0x097F),
    ("Bengali", 0x0980, 0x09FF), ("Gurmukhi", 0x0A00, 0x0A7F), ("Gujarati", 0x0A80, 0x0AFF),
    ("Tamil", 0x0B80, 0x0BFF), ("Thai", 0x0E00, 0x0E7F), ("General Punctuation", 0x2000, 0x206F),
    ("Superscripts and Subscripts", 0x2070, 0x209F), ("Currency Symbols", 0x20A0, 0x20CF),
    ("Letterlike Symbols", 0x2100, 0x214F), ("Number Forms", 0x2150, 0x218F), ("Arrows", 0x2190, 0x21FF),
    ("Mathematical Operators", 0x2200, 0x22FF), ("Miscellaneous Technical", 0x2300, 0x23FF),
    ("Enclosed Alphanumerics", 0x2460, 0x24FF), ("Box Drawing", 0x2500, 0x257F), ("Block Elements", 0x2580, 0x259F),
    ("Geometric Shapes", 0x25A0, 0x25FF), ("Miscellaneous Symbols", 0x2600, 0x26FF), ("Dingbats", 0x2700, 0x27BF),
    ("Braille Patterns", 0x2800, 0x28FF), ("CJK Symbols and Punctuation", 0x3000, 0x303F),
    ("Hiragana", 0x3040, 0x309F), ("Katakana", 0x30A0, 0x30FF),
    ("Arabic Presentation Forms-A", 0xFB50, 0xFDFF), ("Arabic Presentation Forms-B", 0xFE70, 0xFEFF),
    ("Halfwidth and Fullwidth Forms", 0xFF00, 0xFFEF), ("Specials", 0xFFF0, 0xFFFF),
    ("Mathematical Alphanumeric Symbols", 0x1D400, 0x1D7FF),
    ("Miscellaneous Symbols and Pictographs", 0x1F300, 0x1F5FF), ("Emoticons", 0x1F600, 0x1F64F),
    ("Transport and Map Symbols", 0x1F680, 0x1F6FF), ("Supplemental Symbols and Pictographs", 0x1F900, 0x1F9FF),
]
BLOCK_NAMES = [b[0] for b in BLOCKS]
CATEGORIES = {"Lu": "Uppercase letter", "Ll": "Lowercase letter", "Lt": "Titlecase letter", "Lm": "Modifier letter",
              "Lo": "Letter", "Mn": "Combining mark", "Mc": "Spacing mark", "Me": "Enclosing mark",
              "Nd": "Digit", "Nl": "Letter number", "No": "Other number", "Pc": "Connector punctuation",
              "Pd": "Dash", "Ps": "Opening bracket", "Pe": "Closing bracket", "Pi": "Opening quote",
              "Pf": "Closing quote", "Po": "Punctuation", "Sm": "Math symbol", "Sc": "Currency symbol",
              "Sk": "Modifier symbol", "So": "Symbol", "Zs": "Space", "Zl": "Line separator",
              "Zp": "Paragraph separator", "Cc": "Control", "Cf": "Format (invisible)", "Cs": "Surrogate",
              "Co": "Private use", "Cn": "Unassigned"}
CONTROL_NAMES = {0x00: "NULL", 0x07: "BELL", 0x08: "BACKSPACE", 0x09: "CHARACTER TABULATION (TAB)",
                 0x0A: "LINE FEED (LF)", 0x0B: "LINE TABULATION", 0x0C: "FORM FEED (FF)",
                 0x0D: "CARRIAGE RETURN (CR)", 0x1B: "ESCAPE", 0x7F: "DELETE", 0x85: "NEXT LINE (NEL)"}
NOTES = {0x00A0: "no-break space: looks like a space but is not one", 0x00AD: "soft hyphen: usually invisible",
         0x200B: "zero-width space: invisible", 0x200C: "zero-width non-joiner: needed in Urdu/Persian words, invisible",
         0x200D: "zero-width joiner: invisible (emoji sequences use it)", 0x200E: "left-to-right mark: invisible",
         0x200F: "right-to-left mark: invisible", 0x2028: "line separator", 0x2029: "paragraph separator",
         0x202F: "narrow no-break space", 0x2060: "word joiner: invisible", 0xFEFF: "byte order mark / zero-width no-break space",
         0x09: "tab", 0x0D: "carriage return (Windows line ends are CR LF)", 0x3000: "full-width space",
         0x2018: "curly quote (code needs ')", 0x2019: "curly quote (code needs ')", 0x201C: 'curly quote (code needs ")',
         0x201D: 'curly quote (code needs ")', 0x2013: "en dash (not a minus sign)", 0x2014: "em dash",
         0x2212: "minus sign (not the - key)"}
for _c in list(range(0x202A, 0x202F)) + list(range(0x2066, 0x206A)):
    NOTES[_c] = "text direction control: invisible, can reorder how code reads"

_names: list[tuple[int, str]] | None = None


def all_names() -> list[tuple[int, str]]:
    global _names
    if _names is None:
        _names = [(c, n) for c in range(0x110000) if 0xD800 > c or c > 0xDFFF if (n := unicodedata.name(chr(c), ""))]
    return _names


def name_of(cp: int) -> str:
    n = unicodedata.name(chr(cp), "")
    if n:
        return n
    if cp in CONTROL_NAMES:
        return f"<control> {CONTROL_NAMES[cp]}"
    cat = unicodedata.category(chr(cp))
    return {"Cc": "<control>", "Co": "<private use>", "Cs": "<surrogate>", "Cn": "<unassigned>"}.get(cat, "<no name>")


def block_of(cp: int) -> str:
    return next((n for n, a, b in BLOCKS if a <= cp <= b), "-")


def shown(cp: int) -> str:
    """How the character is shown in the table: combining marks on a dotted circle, invisible ones as a name."""
    ch = chr(cp)
    cat = unicodedata.category(ch)
    if cat in ("Mn", "Me", "Mc"):
        return "\u25cc" + ch
    if cat in ("Cc", "Cf", "Zl", "Zp", "Cs", "Cn") or cp in (0x00A0, 0x3000):
        return "(invisible)"
    return ch


def describe(cp: int) -> list[str]:
    ch = chr(cp)
    utf8 = " ".join(f"{b:02X}" for b in ch.encode("utf-8", "surrogatepass"))
    esc = f"\\u{cp:04x}" if cp <= 0xFFFF else f"\\U{cp:08x}"
    return [shown(cp), f"U+{cp:04X}", name_of(cp), CATEGORIES.get(unicodedata.category(ch), "?"), utf8,
            f"&#x{cp:X};", esc]


COLUMNS = ["Char", "Code point", "Name", "Kind", "UTF-8 bytes", "HTML", "Escape"]


def parse_code(token: str) -> int | None:
    m = re.fullmatch(r"(?:U\+|u\+|0x|0X|\\u|\\U)([0-9A-Fa-f]{1,8})", token)
    if not m:
        return None
    cp = int(m.group(1), 16)
    if cp > 0x10FFFF:
        fail(f"{token} is beyond the last Unicode code point (U+10FFFF).")
    return cp


def search(query: str, limit: int) -> tuple[list[int], int]:
    """Code points matching the query, and how many matched in all. A query is either a code (U+0628, 0x628),
    a range (U+0660-U+0669), a single character, or words that must all be in the name (rupee sign)."""
    q = (query or "").strip()
    if not q:
        fail("Type a name (like rupee or arabic letter beh), a code like U+0628, a range like U+0660-U+0669, "
             "or paste one character.")
    if len(q) > 200:
        fail("The search is too long (at most 200 characters).")
    rng = re.fullmatch(r"(\S+)\s*(?:-|\.\.|to)\s*(\S+)", q)
    if rng and parse_code(rng.group(1)) is not None and parse_code(rng.group(2)) is not None:
        a, b = parse_code(rng.group(1)), parse_code(rng.group(2))
        if a > b:
            fail("The range must go from the lower code to the higher one.")
        found = [c for c in range(a, b + 1) if not 0xD800 <= c <= 0xDFFF and unicodedata.category(chr(c)) != "Cn"]
        return found[:limit], len(found)
    cp = parse_code(q)
    if cp is None and re.fullmatch(r"[0-9A-Fa-f]{4,6}", q) and re.search(r"[0-9]", q):
        cp = parse_code("U+" + q)  # 0628 typed without U+ (a word such as FACE has no digit, so stays a word)
    if cp is not None:
        if 0xD800 <= cp <= 0xDFFF:
            fail(f"U+{cp:04X} is a surrogate, half of a UTF-16 pair, not a character on its own.")
        return [cp], 1
    if len(q) == 1 or (len(q) == 2 and unicodedata.category(q[1]) in ("Mn", "Me", "Mc", "Cf")):
        return [ord(ch) for ch in q][:limit], len(q)
    words = [w.upper() for w in re.split(r"[\s_]+", q) if w]
    found = [c for c, n in all_names() if all(w in n for w in words)]
    exact = [c for c in found if all(re.search(r"\b" + re.escape(w) + r"\b", name_of(c)) for w in words)]
    ordered = exact + [c for c in found if c not in set(exact)]  # whole-word matches first
    return ordered[:limit], len(ordered)


def browse(block: str, limit: int) -> tuple[list[int], int]:
    hit = next((b for b in BLOCKS if b[0] == block), None)
    if not hit:
        fail("Choose a block from the list.")
    found = [c for c in range(hit[1], hit[2] + 1) if unicodedata.category(chr(c)) != "Cn"]
    return found[:limit], len(found)


def inspect(text: str) -> tuple[list[list], dict]:
    """One row per different character, in order of first appearance: shown, code, name, kind, count,
    first position (1-based) and a note for characters that are invisible or easy to mistake."""
    if not text:
        fail("Paste the text to inspect.")
    if len(text) > MAX_TEXT:
        fail(f"The text is too long (at most {MAX_TEXT:,} characters).")
    first: dict[int, int] = {}
    count: dict[int, int] = {}
    for i, ch in enumerate(text, 1):
        cp = ord(ch)
        if 0xD800 <= cp <= 0xDFFF:
            fail("The text has half of an emoji (a lone surrogate) in it. Paste it again.")
        first.setdefault(cp, i)
        count[cp] = count.get(cp, 0) + 1
    rows = []
    for cp in first:
        d = describe(cp)
        note = NOTES.get(cp, "")
        if not note and unicodedata.category(chr(cp)) == "Cf":
            note = "invisible formatting character"
        rows.append([d[0], d[1], d[2], d[3], count[cp], first[cp], note])
    special = sum(count[cp] for cp in first if NOTES.get(cp) or unicodedata.category(chr(cp)) in ("Cf", "Cc")
                  and cp not in (0x0A,))
    stats = {"characters": len(text), "different": len(first), "special": special,
             "non_ascii": sum(n for cp, n in count.items() if cp > 0x7F)}
    return rows, stats


def check_limit(value) -> int:
    return int(number(value, "Most results", minimum=1, maximum=MAX_RESULTS, integer=True))
