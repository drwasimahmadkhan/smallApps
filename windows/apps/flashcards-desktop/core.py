"""Flashcards (desktop) core: study a deck of cards with spaced repetition, offline.

The deck is a CSV file (Front, Back) that can also be made or edited in Excel, or exported from Anki or
Quizlet as two tab-separated columns. Every answer is added as one row to a progress file next to the deck
("<deck> progress.csv": Date, Card, Grade); old rows are never changed, so the whole history can be read and
the schedule is worked out again from it each time.

Scheduling is SM-2 (SuperMemo 2) with four buttons, as Anki uses it:
  Again  start over: seen again today; ease -0.20
  Hard   1 day for a new card, else max(interval + 1, interval x 1.2); ease -0.15
  Good   1 day, then 6 days, then max(interval + 1, interval x ease)
  Easy   4 days for a new card, else max(interval + 1, interval x ease x 1.3); ease +0.15
Ease starts at 2.5 and never goes below 1.3; intervals are rounded half up and capped at 10 years.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from smallapps_win.spec import fail

MAX_FILE = 20 * 1024 * 1024
MAX_TEXT = 1000
MAX_INTERVAL = 3650
GRADES = ["Again", "Hard", "Good", "Easy"]
CSV_TYPES = [("Flashcard deck", "*.csv *.txt *.tsv"), ("All files", "*.*")]
DECK_COLS = ["Front", "Back"]
LOG_COLS = ["Date", "Card", "Grade"]
FRONT_WORDS = {"front", "question", "term", "word", "prompt"}
BACK_WORDS = {"back", "answer", "definition", "meaning"}


def clean(value) -> str:
    return " ".join(str(value if value is not None else "").split())


def key(value) -> str:
    return clean(value).casefold()


def card_text(value, label: str) -> str:
    t = str(value or "").replace("\r\n", "\n").strip()
    t = "\n".join(" ".join(ln.split()) for ln in t.split("\n"))
    if not t:
        fail(f"Type the {label.lower()} of the card.")
    if len(t) > MAX_TEXT:
        fail(f"The {label.lower()} is too long (at most {MAX_TEXT} characters).")
    if t[0] in "=+@":
        fail(f"The {label.lower()} cannot start with {t[0]} (Excel would run it as a formula). "
             "Start it with a word, e.g. 'Solve: =...'.")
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


def deck_path(value, *, must_exist: bool) -> Path:
    t = clean(value).strip('"')
    if not t:
        fail("Choose the deck file (a .csv file; type a new name to start a new deck).")
    p = Path(t)
    if p.suffix.lower() in (".xlsx", ".xls", ".ods"):
        fail(f"{p.name} is an Excel file. Save it as CSV (Front and Back columns) first.")
    if p.suffix.lower() not in (".csv", ".txt", ".tsv"):
        fail(f"{p.name} is not a .csv file. Give the deck a name ending in .csv.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a deck file.")
    if must_exist and not p.is_file():
        fail(f"There is no deck at {p} yet. Choose Add a card to start it.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return p


def log_path(deck: Path) -> Path:
    return deck.with_name(f"{deck.stem} progress.csv")


@dataclass
class Card:
    front: str
    back: str
    row: int
    reviews: int = 0
    reps: int = 0
    interval: int = 0
    ease: float = 2.5
    due: date | None = None          # None: never studied (new)
    first: date | None = None
    last: date | None = None
    last_grade: str = ""
    last_row: int = -1
    history: list = field(default_factory=list)

    @property
    def key(self) -> str:
        return key(self.front)


def load_deck(path: Path) -> list[Card]:
    if not path.is_file():
        return []
    rows, _, _, _ = rows_of(path)
    start = next((i for i, r in enumerate(rows) if any(c.strip() for c in r)), None)
    if start is None:
        return []
    head = [key(c) for c in rows[start]]
    fi = next((i for i, h in enumerate(head) if h in FRONT_WORDS), None)
    bi = next((i for i, h in enumerate(head) if h in BACK_WORDS), None)
    if fi is None or bi is None:
        if all(len(r) >= 2 for r in rows[start:] if any(c.strip() for c in r)):
            fi, bi, start = 0, 1, start - 1  # no header (an Anki/Quizlet export): first two columns
        else:
            fail(f"{path.name} needs a Front and a Back column (the first row should be: Front, Back).")
    cards: list[Card] = []
    seen: dict[str, int] = {}
    for i in range(start + 1, len(rows)):
        r = rows[i]
        if not any(c.strip() for c in r):
            continue
        front = r[fi].strip() if fi < len(r) else ""
        back = r[bi].strip() if bi < len(r) else ""
        if not front:
            fail(f"Row {i + 1} of {path.name} has no front text. Fill it in or delete the row.")
        k = key(front)
        if k in seen:
            fail(f"Rows {seen[k]} and {i + 1} of {path.name} have the same front \"{clean(front)[:60]}\". "
                 "Each card needs its own front; merge or change one.")
        seen[k] = i + 1
        cards.append(Card(front, back, i + 1))
    return cards


def parse_day(text: str) -> date | None:
    t = clean(text)
    for f in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d-%b-%Y"):
        try:
            return datetime.strptime(t, f).date()
        except ValueError:
            continue
    return None


def _half_up(x: float) -> int:
    return int(x + 0.5)


def schedule(c: Card, grade: str, day: date) -> None:
    """Apply one answer to the card (SM-2 with four buttons)."""
    if grade == "Again":
        c.reps, c.interval = 0, 0
        c.ease = max(1.3, round(c.ease - 0.2, 2))
    else:
        if grade == "Hard":
            iv = 1 if c.reps == 0 else max(c.interval + 1, _half_up(c.interval * 1.2))
            c.ease = max(1.3, round(c.ease - 0.15, 2))
        elif grade == "Good":
            iv = 1 if c.reps == 0 else 6 if c.reps == 1 else max(c.interval + 1, _half_up(c.interval * c.ease))
        else:  # Easy
            iv = 4 if c.reps == 0 else max(c.interval + 1, _half_up(c.interval * c.ease * 1.3))
            c.ease = round(c.ease + 0.15, 2)
        c.reps += 1
        c.interval = min(iv, MAX_INTERVAL)
    c.due = day + timedelta(days=c.interval)
    c.reviews += 1
    c.first = c.first or day
    c.last = day
    c.last_grade = grade


def replay(cards: list[Card], log: Path, today: date) -> dict:
    """Apply the progress file to the cards. Returns counts of what was read."""
    info = {"answers": 0, "orphans": 0, "today": 0, "correct30": 0, "total30": 0}
    if not log.is_file():
        return info
    rows, _, _, _ = rows_of(log)
    start = next((i for i, r in enumerate(rows) if any(c.strip() for c in r)), None)
    if start is None:
        return info
    head = [key(c) for c in rows[start]]
    if head[:3] != ["date", "card", "grade"]:
        fail(f"{log.name} is not a progress file (its first row should be: Date, Card, Grade).")
    by_key = {c.key: c for c in cards}
    entries = []
    for i in range(start + 1, len(rows)):
        r = rows[i]
        if not any(c.strip() for c in r):
            continue
        d = parse_day(r[0]) if r else None
        g = clean(r[2]).title() if len(r) > 2 else ""
        if d is None or g not in GRADES:
            fail(f"Row {i + 1} of {log.name} is not a valid answer (a date, the card's front, and "
                 f"one of {', '.join(GRADES)}). Fix or delete that row in Excel.")
        entries.append((d, i, key(r[1]), g))
    entries.sort()
    for d, i, k, g in entries:
        if d > today:
            fail(f"Row {i + 1} of {log.name} is dated {d}, after today. Check the computer's date.")
        c = by_key.get(k)
        if c is None:
            info["orphans"] += 1
            continue
        schedule(c, g, d)
        c.last_row = i
        info["answers"] += 1
        info["today"] += d == today
        if (today - d).days < 30:
            info["total30"] += 1
            info["correct30"] += g != "Again"
    return info


def queue(cards: list[Card], today: date, new_per_day: int) -> list[Card]:
    """Cards to study now: reviews that are due, then new cards (up to today's limit), then cards
    answered Again today (in the order they were failed)."""
    due = sorted((c for c in cards if c.due is not None and c.due <= today and not (c.last == today and c.last_grade == "Again")),
                 key=lambda c: (c.due, c.last_row))
    new_seen = sum(1 for c in cards if c.first == today)
    new = [c for c in cards if c.due is None][:max(0, new_per_day - new_seen)]
    again = sorted((c for c in cards if c.last == today and c.last_grade == "Again"), key=lambda c: c.last_row)
    return due + new + again


def status(c: Card, today: date) -> str:
    if c.due is None:
        return "new"
    if c.due <= today:
        return "due"
    return "learned" if c.interval >= 21 else "learning"


def show(d: date | None) -> str:
    return d.strftime("%d-%b-%Y") if d else ""
