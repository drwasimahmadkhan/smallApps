"""Typing Speed Test core: a timed test on random everyday English words (or your own text), scored the
standard way, with an optional CSV of results.

Scoring (the usual typing-test definitions, a "word" being 5 keystrokes including spaces):
    gross WPM = (characters typed, spaces included) / 5 / minutes
    net WPM   = gross WPM - (wrong words / minutes), never below 0
    accuracy  = right characters / (right + wrong characters), position by position within each word; a
                missing or extra letter is a wrong character, and the space after each word counts as right
A word is compared with the word in the same place in the text, so a skipped word makes the next ones wrong,
as in most typing tests. The last word, if the time ran out half way through it, counts only as far as it was
typed. The live window sees what is in the box several times a second, so its clock can start and stop up to
0.2 seconds late; backspaced mistakes are not counted (only what is left in the box). The word list is the
app's own list of common English words; no copyrighted passages are used.
"""
from __future__ import annotations

import csv
import io
import random
import textwrap
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from smallapps_win.files import csv_safe_cell
from smallapps_win.live import Display, LiveView, Tick, clock, countdown, parse_date_time
from smallapps_win.spec import InputError, Result, fail, number

WORDS = tuple(dict.fromkeys("""
the be to of and a in that have it for not on with he as you do at this but his by from they we say her she or an
will my one all would there their what so up out if about who get which go me when make can like time no just him
know take people into year your good some could them see other than then now look only come its over think also back
after use two how our work first well way even new want because any these give day most us is was are has had did
said made find long down call little world still own same tell part place great help through much before line right
too mean old boy follow came show around form three small set put end does another large must big such turn here why
ask went men read need land different home move try kind hand picture again change off play spell air away animal
house point page letter mother answer found study learn should high every near add food between below country plant
last school father keep tree never start city earth eye light thought head under story saw left few while along might
close something seem next hard open example begin life always those both paper together got group often run important
until children side feet car mile night walk white sea began grow took river four carry state once book hear stop
without second later miss idea enough eat face watch far really almost let above girl sometimes mountain cut young
talk soon list song being leave family water sun moon rain market shop price money bank road bus train ticket friend
phone message table chair window door garden flower fruit milk bread rice tea sugar salt cook dinner lunch morning
evening week month today tomorrow yesterday early late busy happy quiet clean simple quick slow warm cold hot strong
short teacher student class lesson number word sentence question report office meeting order bill pay save spend
""".split()))
SOURCES = ["Common words", "Common words with capitals and punctuation", "My own text (below)"]
SHOW = ["Results history", "Score a typed sample"]
LOG_COLUMNS = ["Date", "Time", "Seconds", "Gross WPM", "Net WPM", "Accuracy %", "Wrong words", "Text"]
MAX_OWN = 5000
# ---------- the CSV log (append only, read back, rolled back if the new rows do not read back) ----------

MAX_LOG_BYTES = 50 * 1024 * 1024


def cell_out(value) -> str:
    """A cell as written to the CSV: text Excel would run as a formula gets a leading ' (csv_safe_cell); text that
    already starts with ' gets one more, so cell_in gives back exactly what was written."""
    s = "" if value is None else str(value)
    return "'" + s if s[:1] == "'" else csv_safe_cell(s)


def cell_in(t: str) -> str:
    t = t.replace("\r\n", "\n").replace("\r", "\n")
    return t[1:] if t[:1] == "'" and t[1:2] in ("=", "+", "-", "@", "'", "\t", "\n") else t


def log_path(value, label: str, *, must_exist: bool) -> Path:
    t = str(value or "").strip().strip('"')
    if not t:
        fail(f"Choose the {label} (a .csv file; type a new name to start a new one).")
    p = Path(t)
    if p.suffix.lower() in (".xlsx", ".xls", ".xlsm", ".ods"):
        fail(f"{p.name} is an Excel file. Use a .csv file (Excel opens and saves CSV).")
    if p.suffix.lower() != ".csv":
        fail(f"{p.name} is not a .csv file. Give the {label} a name ending in .csv.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a file.")
    if must_exist and not p.is_file():
        fail(f"There is no {label} at {p} yet.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return p


def _decode(raw: bytes, name: str) -> str:
    if raw[:2] == b"PK":
        fail(f"{name} is really an Excel file. In Excel use Save As, CSV.")
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def _header_map(header: list[str], columns: list[str], name: str) -> dict[str, int]:
    keys = [" ".join(c.split()).casefold() for c in header]
    where = {}
    for col in columns:
        if col.casefold() not in keys:
            fail(f"{name} was not made by this app: its first row has no \"{col}\" column. "
                 f"Its first row should be: {', '.join(columns)}.")
        where[col] = keys.index(col.casefold())
    return where


def read_log(path: Path, columns: list[str]) -> list[tuple[int, dict]]:
    """[(spreadsheet row number, {column: text})] for every non-blank row under the header row."""
    try:
        if path.stat().st_size > MAX_LOG_BYTES:
            fail(f"{path.name} is larger than 50 MB. Start a new file, or split this one in Excel.")
        raw = path.read_bytes()
    except FileNotFoundError:
        fail(f"File not found: {path}")
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    try:
        rows = list(csv.reader(io.StringIO(_decode(raw, path.name))))
    except csv.Error as e:
        fail(f"{path.name} is not a readable CSV file ({e}).")
    h = next((i for i, r in enumerate(rows) if any(c.strip() for c in r)), None)
    if h is None:
        return []
    where = _header_map(rows[h], columns, path.name)
    out = []
    for i in range(h + 1, len(rows)):
        r = rows[i]
        if any(c.strip() for c in r):
            out.append((i + 1, {c: cell_in(r[j].strip()) if j < len(r) else "" for c, j in where.items()}))
    return out


def append_log(path: Path, columns: list[str], rows: list[list]) -> None:
    """Add rows at the end of the CSV (made with a header row when new). Old rows are never rewritten. The new
    rows are read back; if they do not read back exactly, the file is cut back to what it was."""
    if not rows:
        return
    lines = [[cell_out(c) for c in r] for r in rows]

    def text(ls):
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\r\n").writerows(ls)
        return buf.getvalue()
    try:
        if not path.exists():
            head = io.StringIO()
            csv.writer(head, lineterminator="\r\n").writerow(columns)
            with open(path, "x", encoding="utf-8-sig", newline="") as f:   # BOM: Excel shows Urdu text
                f.write(head.getvalue() + text(lines))
            size = None
        else:
            size = path.stat().st_size
            with open(path, "rb") as f:
                start = f.read(65536)
                f.seek(max(0, size - 1))
                last = f.read(1)
            first = next(csv.reader(io.StringIO(_decode(start, path.name).split("\n", 1)[0])), [])
            if any(x.strip() for x in first):   # put each value under its own heading, even if moved in Excel
                where = _header_map(first, columns, path.name)
                width = max(len(first), max(where.values()) + 1)
                placed = []
                for ln in lines:
                    out = [""] * width
                    for c, v in zip(columns, ln):
                        out[where[c]] = v
                    placed.append(out)
                lines = placed
            if start.startswith((b"\xff\xfe", b"\xfe\xff")):
                fail(f"{path.name} is saved as Unicode text. In Excel use Save As, CSV UTF-8.")
            data = ("" if size == 0 or last in (b"\n", b"\r") else "\r\n") + text(lines)
            if size == 0:
                head = io.StringIO()
                csv.writer(head, lineterminator="\r\n").writerow(columns)
                data = "\ufeff" + head.getvalue() + data
            with open(path, "ab") as f:
                f.write(data.encode("utf-8"))
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except FileExistsError:
        fail(f"{path.name} was created by another program just now. Try again.")
    except OSError as e:
        fail(f"Could not write to {path.name} ({e.strerror or e}).")
    try:                                      # read back only what was added, so a big log stays quick
        with open(path, "rb") as f:
            f.seek(size or 0)
            tail = f.read()
        got = [r for r in csv.reader(io.StringIO(_decode(tail, path.name))) if any(c.strip() for c in r)]
        if size is None or size == 0:
            got = got[1:]                     # the header row written with them
        ok = [[cell_in(c.strip()) for c in r] for r in got] == [[cell_in(x.strip()) for x in ln] for ln in lines]
    except (OSError, InputError, csv.Error):
        ok = False
    if not ok:
        try:
            if size is None:
                path.unlink()
            else:
                with open(path, "r+b") as f:
                    f.truncate(size)
        except OSError:
            fail(f"The new rows in {path.name} did not read back correctly and could not be taken out again. "
                 "Check the last rows in Excel.")
        fail(f"The new rows did not read back correctly from {path.name}, so they were taken out again. "
             "Check the file in Excel (it may have been changed while this app was writing).")


# ---------- scoring ----------

@dataclass
class Score:
    seconds: float
    typed_chars: int      # spaces between words included
    right: int
    wrong: int
    wrong_words: list[tuple[str, str]]    # (typed, expected)
    words_done: int

    @property
    def minutes(self) -> float:
        return self.seconds / 60

    @property
    def gross(self) -> float:
        return self.typed_chars / 5 / self.minutes if self.seconds > 0 else 0.0

    @property
    def net(self) -> float:
        return max(0.0, self.gross - len(self.wrong_words) / self.minutes) if self.seconds > 0 else 0.0

    @property
    def accuracy(self) -> float:
        total = self.right + self.wrong
        return 100.0 * self.right / total if total else 100.0


def score(target: list[str], typed: str, seconds: float, *, ended: bool = True, finished: bool = False) -> Score:
    """Score what was typed against the target words.

    ended: the time is up, so a half-typed last word that is already wrong counts as a wrong word (a correct
    beginning of the word does not). finished: the typist stopped, so the last word counts as a whole word even
    without a space after it (used when scoring a pasted sample)."""
    words = typed.split()
    trailing = typed[-1:].isspace()
    right = wrong = chars = 0
    bad = []
    for i, w in enumerate(words):
        t = target[i] if i < len(target) else ""
        last = i == len(words) - 1
        space = 1 if not last or trailing else 0
        chars += len(w) + space
        same = sum(a == b for a, b in zip(w, t))
        partial = last and not (trailing or finished) and not (i == len(target) - 1 and w == t)
        if partial:
            right += same
            wrong += len(w) - same
            if ended and not t.startswith(w):
                bad.append((w, t))
            continue
        right += same + space
        wrong += max(len(w), len(t)) - same
        if w != t:
            bad.append((w, t))
    whole = trailing or finished or (words and len(words) == len(target) and words[-1] == target[-1])
    return Score(seconds, chars, right, wrong, bad, len(words) if whole else max(0, len(words) - 1))


def wpm_text(s: Score) -> list[tuple[str, str]]:
    return [("Net speed", f"{s.net:.0f} WPM"), ("Gross speed", f"{s.gross:.1f} WPM"),
            ("Accuracy", f"{s.accuracy:.1f}%"), ("Wrong words", str(len(s.wrong_words))),
            ("Time", clock(round(s.seconds)))]


# ---------- the text to type ----------

def own_words(text) -> list[str]:
    words = str(text or "").split()
    if len(" ".join(words)) > MAX_OWN:
        fail(f"Your own text is too long (at most {MAX_OWN:,} characters).")
    if len(words) < 5:
        fail("Type or paste at least 5 words of your own text, or choose Common words.")
    return words


def passage(source: str, count: int, rng: random.Random, own: str = "") -> list[str]:
    if source not in SOURCES:
        fail("Choose the text to type.")
    if source == SOURCES[2]:
        return own_words(own)
    words = [rng.choice(WORDS) for _ in range(count)]
    if source == SOURCES[1]:
        out, cap = [], True
        for w in words:
            w = w.capitalize() if cap else w
            cap = False
            r = rng.random()
            if r < 0.08:
                w, cap = w + ".", True
            elif r < 0.14:
                w += ","
            elif r < 0.16:
                w, cap = w + "?", True
            out.append(w)
        words = out
    return words


def test_seconds(value) -> int:
    return int(number(value, "Test length (seconds)", integer=True, minimum=15, maximum=600))


# ---------- the live window ----------

class SpeedView(LiveView):
    title = "Typing speed test"
    buttons = (("new", "New test"), ("again", "Same text again"))
    tick_ms = 200
    big_font = 44
    text_box = True
    text_label = "Type here. The clock starts with your first key:"

    def __init__(self, seconds: int, source: str, own: str = "", log: Path | None = None,
                 rng: random.Random | None = None):
        self.seconds, self.source, self.own, self.log = seconds, source, own, log
        self.rng = rng or random.Random()
        self.version = 0
        self.history: list[float] = []
        self.msg = ""
        self._new_text()

    def _new_text(self) -> None:
        # enough words for 200 WPM (own text: as given)
        self.target = passage(self.source, max(40, self.seconds * 200 // 60 + 10), self.rng, self.own)
        self._reset()

    def _reset(self) -> None:
        self.typed = ""
        self.start: float | None = None
        self.result: Score | None = None
        self.version += 1

    def press(self, button: str, t: Tick) -> str | None:
        if button == "new":
            self._new_text()
            return "New text. Start typing when ready."
        if button == "again":
            self._reset()
            return "Same text again. Start typing when ready."
        return None

    def text_changed(self, text: str, t: Tick) -> None:
        if self.result is not None:
            return                         # the test is over: what is typed now does not count
        if self.start is None and text.strip():
            self.start = t.mono
        self.typed = text
        words = text.split()
        if words and len(words) >= len(self.target) and words[len(self.target) - 1] == self.target[-1] \
                and self.start is not None:
            self._finish(t)                # the whole text is typed

    def _finish(self, t: Tick) -> None:
        secs = min(self.seconds, max(0.2, t.mono - self.start))
        self.result = score(self.target, self.typed, secs)
        r = self.result
        if self.log:
            try:
                append_log(self.log, LOG_COLUMNS, [[f"{t.local:%Y-%m-%d}", f"{t.local:%H:%M}", f"{secs:.1f}",
                                                    f"{r.gross:.1f}", f"{r.net:.1f}", f"{r.accuracy:.1f}",
                                                    len(r.wrong_words), self.source]])
                self.msg = f"Saved to {self.log.name}."
            except InputError as e:
                self.msg = f"Not saved: {e}"

    def window(self, done: int, width: int = 64, rows: int = 4) -> list[str]:
        """A few lines of the text around the word being typed, that word in [brackets]."""
        marked = [f"[{w}]" if i == done else w for i, w in enumerate(self.target)]
        lines = textwrap.wrap(" ".join(marked), width) or [""]
        at = next((i for i, ln in enumerate(lines) if "[" in ln), len(lines) - 1)
        lo = max(0, min(at, len(lines) - rows))
        return lines[lo:lo + rows]

    def render(self, t: Tick) -> Display:
        if self.start is not None and self.result is None and t.mono - self.start >= self.seconds:
            self._finish(t)
        if self.result is not None:
            r = self.result
            lines = [f"typed \"{w}\" for \"{x}\"" if x else f"extra word \"{w}\"" for w, x in r.wrong_words[:5]]
            if len(r.wrong_words) > 5:
                lines.append(f"... and {len(r.wrong_words) - 5} more")
            lines += [m for m in (self.msg,) if m] + ["Press New test or Same text again to try again."]
            return Display(big=f"{r.net:.0f} WPM", sub=f"Net speed · gross {r.gross:.1f} WPM · accuracy "
                           f"{r.accuracy:.1f}% · {len(r.wrong_words)} wrong word(s) · {r.words_done} words",
                           lines=lines, tone="done", chime=False, text=None, text_id=self.version)
        if self.start is None:
            return Display(big=clock(self.seconds), sub="Start typing the text below in the box. The clock "
                           "starts with your first key.", lines=self.window(0), text="", text_id=self.version)
        el = max(0.0, t.mono - self.start)
        live = score(self.target, self.typed, max(el, 1.0), ended=False)
        words = self.typed.split()
        last_ok = not words or self.typed[-1:].isspace() or \
            (len(words) <= len(self.target) and self.target[len(words) - 1].startswith(words[-1]))
        sub = f"{live.net:.0f} WPM so far · accuracy {live.accuracy:.0f}%" + ("" if last_ok else " · check this word")
        left = self.seconds - el
        return Display(big=countdown(left), sub=sub, lines=self.window(live.words_done),
                       tone="warn" if left <= 10 else "normal", text="", text_id=self.version)


def make_view(values: dict, rng: random.Random | None = None) -> SpeedView:
    log_text = str(values.get("log") or "").strip()
    log = log_path(log_text, "results file", must_exist=False) if log_text else None
    return SpeedView(test_seconds(values.get("seconds", "60")), values.get("source", SOURCES[0]),
                     values.get("own", ""), log, rng)


# ---------- the form: results history, or score a sample ----------

def history(values: dict) -> Result:
    path = log_path(values.get("log"), "results file", must_exist=True)
    tests, bad = [], []
    for row, d in read_log(path, LOG_COLUMNS):
        try:
            day = parse_date_time(d["Date"], "Date", need_time=False).date()
            net = number(d["Net WPM"], "Net WPM", minimum=0, maximum=400)
            gross = number(d["Gross WPM"], "Gross WPM", minimum=0, maximum=400)
            acc = number(d["Accuracy %"], "Accuracy", minimum=0, maximum=100)
            secs = number(d["Seconds"], "Seconds", minimum=0, maximum=3600)
        except InputError:
            bad.append(row)
            continue
        tests.append((day, d["Time"], secs, gross, net, acc, d["Wrong words"], d["Text"]))
    if not tests:
        fail(f"{path.name} has no results yet. Take a test in the live window first." if not bad else
             f"None of the rows in {path.name} could be read.")
    last5 = tests[-5:]
    first5 = tests[:5]
    best = max(tests, key=lambda x: x[4])
    items = [("Tests", str(len(tests))),
             ("Best net speed", f"{best[4]:.0f} WPM on {best[0]:%d %b %Y}"),
             ("Average of the last 5", f"{sum(x[4] for x in last5) / len(last5):.1f} WPM, "
                                       f"accuracy {sum(x[5] for x in last5) / len(last5):.1f}%"),
             ("Change since the first 5", f"{sum(x[4] for x in last5) / len(last5) - sum(x[4] for x in first5) / len(first5):+.1f} WPM")]
    rows = [[f"{x[0]:%Y-%m-%d}", x[1], f"{x[2]:g}", f"{x[3]:.1f}", f"{x[4]:.1f}", f"{x[5]:.1f}", x[6], x[7]]
            for x in reversed(tests)]
    note = f"{len(bad)} row(s) could not be read and were left out (spreadsheet row " + \
        ", ".join(map(str, bad[:5])) + ")." if bad else ""
    return Result(items=items, columns=["Date", "Time", "Seconds", "Gross WPM", "Net WPM", "Accuracy %",
                                        "Wrong words", "Text"], rows=rows, note=note)


def score_sample(values: dict) -> Result:
    target = str(values.get("own") or "").split()
    if len(target) < 1:
        fail("Paste the text that was to be typed into 'My own text'.")
    typed = str(values.get("typed") or "")
    if not typed.strip():
        fail("Paste what was typed.")
    secs = number(values.get("sample_seconds"), "Time taken (seconds)", minimum=1, maximum=7200)
    s = score(target, typed, secs, finished=True)
    rows = [[w, x or "(extra word)"] for w, x in s.wrong_words]
    return Result(items=wpm_text(s) + [("Words typed", f"{s.words_done} of {len(target)}")],
                  columns=["Typed", "Should be"], rows=rows,
                  note="Every word is compared with the word in the same place in the text.")


def run(values: dict) -> Result:
    show = values.get("show", SHOW[0])
    if show not in SHOW:
        fail("Choose what to show.")
    return history(values) if show == SHOW[0] else score_sample(values)
