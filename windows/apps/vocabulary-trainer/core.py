"""Vocabulary Trainer core: learn words by typing them, with spaced practice in Leitner boxes.

The word list is a CSV file (Word, Meaning, Example) that can also be filled in Excel; meanings may be in
Urdu or any language. Every answer is one new row in a practice file next to the list
("<list> practice.csv": Date, Word, Direction, Answer, Result), so nothing is ever rewritten.

Answers are checked kindly: upper/lower case, accents and Urdu vowel marks (zer, zabar, pesh), punctuation,
extra spaces and a leading "to", "a", "an" or "the" do not matter; any one of several meanings separated by
; / or , is accepted. One wrong letter (two in long words) is "almost": shown, but the word is not moved up.

Leitner boxes: a new word starts in box 1. Right moves it up a box, wrong sends it back to box 1 and asks
it again later today. A word in box 1, 2, 3, 4, 5 is asked again after 1, 2, 4, 8, 16 days; right in box 5
makes it mastered (checked again after 32 days). Word -> meaning and meaning -> word are learned separately.
"""
from __future__ import annotations

import csv
import io
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from smallapps_win.spec import fail

MAX_FILE = 20 * 1024 * 1024
MAX_TEXT = 300
BOX_DAYS = {1: 1, 2: 2, 3: 4, 4: 8, 5: 16, 6: 32}
MASTERED = 6
CSV_TYPES = [("Word list", "*.csv *.txt *.tsv"), ("All files", "*.*")]
LIST_COLS = ["Word", "Meaning", "Example"]
LOG_COLS = ["Date", "Word", "Direction", "Answer", "Result"]
W2M, M2W = "word to meaning", "meaning to word"
RIGHT, ALMOST, WRONG = "right", "almost", "wrong"


def clean(value) -> str:
    return " ".join(str(value if value is not None else "").split())


def key(value) -> str:
    return clean(value).casefold()


def field_text(value, label: str, *, required: bool = True) -> str:
    t = clean(value)
    if required and not t:
        fail(f"Type the {label.lower()}.")
    if len(t) > MAX_TEXT:
        fail(f"The {label.lower()} is too long (at most {MAX_TEXT} characters).")
    if t[:1] in ("=", "+", "@"):
        fail(f"The {label.lower()} cannot start with {t[0]} (Excel would run it as a formula).")
    return t


# ---------- CSV files ----------

def read_text(path: Path) -> tuple[bytes, str, str]:
    try:
        if path.stat().st_size > MAX_FILE:
            fail(f"{path.name} is too large (over 20 MB).")
        raw = path.read_bytes()
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    if raw[:2] == b"PK":
        fail(f"{path.name} is really an Excel file. In Excel use Save As, CSV UTF-8.")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw, raw[3:].decode("utf-8", errors="replace"), "utf-8"
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw, raw.decode("utf-16", errors="replace"), "utf-16"
    try:
        return raw, raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return raw, raw.decode("cp1252", errors="replace"), "cp1252"


def rows_of(path: Path) -> tuple[list[list[str]], str, bytes, str]:
    raw, text, enc = read_text(path)
    first = next((ln for ln in text.splitlines() if ln.strip()), "")
    delim = max("\t,;", key=first.count) if any(c in first for c in "\t,;") else ","
    rows = [r for r in csv.reader(io.StringIO(text), delimiter=delim)]
    return rows, delim, raw, enc


def append(path: Path, header: list[str], values: list[str]) -> None:
    """Add one row at the end (the file is made, with a header, if it is new). Old rows are never rewritten."""
    try:
        if not path.exists():
            buf = io.StringIO()
            w = csv.writer(buf, lineterminator="\r\n")
            w.writerow(header)
            w.writerow(values)
            with open(path, "x", encoding="utf-8-sig", newline="") as f:
                f.write(buf.getvalue())
            return
        rows, delim, raw, enc = rows_of(path)
        if enc == "utf-16":
            fail(f"{path.name} is saved as Unicode text. In Excel use Save As, CSV UTF-8, then try again.")
        nl = "\r\n" if b"\r\n" in raw or not raw else "\n"
        buf = io.StringIO()
        csv.writer(buf, delimiter=delim, lineterminator=nl).writerow(values)
        data = ("" if not raw or raw.endswith((b"\n", b"\r")) else nl) + buf.getvalue()
        try:
            encoded = data.encode(enc)
        except UnicodeEncodeError:
            fail(f"{path.name} is saved in an old encoding that cannot hold these letters. "
                 "In Excel use Save As, CSV UTF-8, then try again.")
        with open(path, "ab") as f:
            f.write(encoded)
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except FileExistsError:
        fail(f"{path.name} was created by another program just now. Try again.")
    except OSError as e:
        fail(f"Could not write to {path.name} ({e.strerror or e}).")


def list_path(value, *, must_exist: bool) -> Path:
    t = clean(value).strip('"')
    if not t:
        fail("Choose the word list file (a .csv file; type a new name to start a new list).")
    p = Path(t)
    if p.suffix.lower() in (".xlsx", ".xls", ".ods"):
        fail(f"{p.name} is an Excel file. Save it as CSV (Word, Meaning columns) first.")
    if p.suffix.lower() not in (".csv", ".txt", ".tsv"):
        fail(f"{p.name} is not a .csv file. Give the list a name ending in .csv.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a word list.")
    if must_exist and not p.is_file():
        fail(f"There is no word list at {p} yet. Choose Add a word to start it.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return p


def log_path(lst: Path) -> Path:
    return lst.with_name(f"{lst.stem} practice.csv")


@dataclass
class Word:
    word: str
    meaning: str
    example: str
    row: int

    @property
    def key(self) -> str:
        return key(self.word)


def load_words(path: Path) -> list[Word]:
    if not path.is_file():
        return []
    rows, _, _, _ = rows_of(path)
    start = next((i for i, r in enumerate(rows) if any(c.strip() for c in r)), None)
    if start is None:
        return []
    head = [key(c) for c in rows[start]]
    wi = next((i for i, h in enumerate(head) if h in ("word", "term", "english", "front")), None)
    mi = next((i for i, h in enumerate(head) if h in ("meaning", "definition", "translation", "urdu", "back")), None)
    ei = next((i for i, h in enumerate(head) if h in ("example", "sentence", "usage")), None)
    if wi is None or mi is None:
        fail(f"{path.name} needs a Word and a Meaning column (the first row should be: Word, Meaning, Example).")
    out: list[Word] = []
    seen: dict[str, int] = {}
    for i in range(start + 1, len(rows)):
        r = rows[i]
        if not any(c.strip() for c in r):
            continue
        w = clean(r[wi]) if wi < len(r) else ""
        m = clean(r[mi]) if mi < len(r) else ""
        if not w or not m:
            fail(f"Row {i + 1} of {path.name} needs both a word and its meaning.")
        if key(w) in seen:
            fail(f"Rows {seen[key(w)]} and {i + 1} of {path.name} both have the word \"{w}\". "
                 "Put all its meanings in one row, separated by ;")
        seen[key(w)] = i + 1
        out.append(Word(w, m, clean(r[ei]) if ei is not None and ei < len(r) else "", i + 1))
    return out


# ---------- checking an answer ----------

ARTICLE = re.compile(r"^(to|a|an|the)\s+")


def norm(text: str) -> str:
    t = unicodedata.normalize("NFKD", str(text)).casefold()
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    t = t.replace("\u0640", "")  # Arabic/Urdu tatweel
    t = "".join(ch if ch.isalnum() or ch.isspace() else " " for ch in t)
    t = " ".join(t.split())
    return ARTICLE.sub("", t)


def alternatives(text: str) -> list[str]:
    parts = [norm(p) for p in re.split(r"[;/,،]", text)]
    out = [p for p in parts if p]
    whole = norm(text)
    if whole and whole not in out:
        out.append(whole)
    return out


def distance(a: str, b: str, cap: int = 3) -> int:
    """Levenshtein distance (stops counting above cap)."""
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def judge(answer: str, expected: str) -> tuple[str, str]:
    """(right / almost / wrong, the accepted form that was closest)."""
    a = norm(answer)
    alts = alternatives(expected)
    if not a or a == "?":
        return WRONG, alts[0] if alts else ""
    if a in alts:
        return RIGHT, a
    best = min(alts, key=lambda e: distance(a, e))
    d = distance(a, best)
    allowed = 2 if len(best) >= 9 else 1 if len(best) >= 4 else 0
    return (ALMOST if 0 < d <= allowed else WRONG), best


# ---------- progress ----------

@dataclass
class Item:
    word: Word
    direction: str
    box: int = 0            # 0 = never practised
    due: date | None = None
    right: int = 0
    wrong: int = 0
    last: date | None = None
    last_result: str = ""
    last_row: int = -1
    first: date | None = None

    @property
    def prompt(self) -> str:
        return self.word.word if self.direction == W2M else self.word.meaning

    @property
    def expected(self) -> str:
        return self.word.meaning if self.direction == W2M else self.word.word


def apply(it: Item, result: str, day: date) -> None:
    if result == RIGHT:
        it.box = min(MASTERED, max(it.box, 1) + 1)
        it.due = day + timedelta(days=BOX_DAYS[it.box])
        it.right += 1
    elif result == ALMOST:
        it.box = max(it.box, 1)
        it.due = day + timedelta(days=1)
        it.right += 1
    else:
        it.box = 1
        it.due = day
        it.wrong += 1
    it.first = it.first or day
    it.last, it.last_result = day, result


def parse_day(text: str) -> date | None:
    t = clean(text)
    for f in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d-%b-%Y"):
        try:
            return datetime.strptime(t, f).date()
        except ValueError:
            continue
    return None


def load_progress(words: list[Word], log: Path, today: date) -> tuple[dict, dict]:
    items = {(w.key, d): Item(w, d) for w in words for d in (W2M, M2W)}
    info = {"answers": 0, "today": 0, "right7": 0, "total7": 0, "orphans": 0}
    if not log.is_file():
        return items, info
    rows, _, _, _ = rows_of(log)
    start = next((i for i, r in enumerate(rows) if any(c.strip() for c in r)), None)
    if start is None:
        return items, info
    if [key(c) for c in rows[start][:5]] != [c.lower() for c in LOG_COLS]:
        fail(f"{log.name} is not a practice file (its first row should be: {', '.join(LOG_COLS)}).")
    entries = []
    for i in range(start + 1, len(rows)):
        r = rows[i] + [""] * 5
        if not any(c.strip() for c in r):
            continue
        d, direction, result = parse_day(r[0]), key(r[2]), key(r[4])
        if d is None or direction not in (W2M, M2W) or result not in (RIGHT, ALMOST, WRONG):
            fail(f"Row {i + 1} of {log.name} is not a valid answer row. Fix or delete it in Excel.")
        if d > today:
            fail(f"Row {i + 1} of {log.name} is dated after today. Check the computer's date.")
        entries.append((d, i, key(r[1]), direction, result))
    for d, i, k, direction, result in sorted(entries):
        it = items.get((k, direction))
        if it is None:
            info["orphans"] += 1
            continue
        apply(it, result, d)
        it.last_row = i
        info["answers"] += 1
        info["today"] += d == today
        if (today - d).days < 7:
            info["total7"] += 1
            info["right7"] += result != WRONG
    return items, info


def queue(items: dict, directions: tuple, today: date, new_per_day: int) -> list[Item]:
    pool = [it for (k, d), it in items.items() if d in directions]
    order = {w: n for n, w in enumerate(sorted({it.word.row for it in pool}))}
    failed = [it for it in pool if it.last == today and it.last_result == WRONG]
    due = sorted((it for it in pool if it.due is not None and it.due <= today and it not in failed),
                 key=lambda it: (it.due, it.last_row))
    started_today = sum(1 for it in pool if it.first == today)
    new = sorted((it for it in pool if it.due is None), key=lambda it: (order[it.word.row], it.direction != W2M))
    new = new[:max(0, new_per_day - started_today)]
    return due + new + sorted(failed, key=lambda it: it.last_row)


def box_name(it: Item) -> str:
    if it.box == 0:
        return "new"
    return "mastered" if it.box >= MASTERED else f"box {it.box}"
