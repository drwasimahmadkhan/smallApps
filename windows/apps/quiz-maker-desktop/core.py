"""Quiz Maker (desktop) core: write multiple-choice quizzes, print or take them, and mark the answers.

A quiz is a CSV file, one question per row: Question, A, B, C, D (E and F optional), Answer (the letter),
Marks (optional, 1 if empty) and Explanation (optional). It can be typed in Excel too. A paper code shuffles
the questions and their options the same way every time, so a teacher can hand out different versions of
one quiz and still mark each with its own code. Marked results can be added to "<quiz> results.csv".

Grades use the bands of Pakistani boards: A1 80% and above, A 70%, B 60%, C 50%, D 40%, E 33%, below 33% F.
"""
from __future__ import annotations

import csv
import io
import random
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from smallapps_win.files import csv_safe_cell
from smallapps_win.spec import fail, number

MAX_FILE = 20 * 1024 * 1024
MAX_TEXT = 1000
MAX_QUESTIONS = 300
LETTERS = "ABCDEF"
CSV_TYPES = [("Quiz", "*.csv *.txt"), ("All files", "*.*")]
QUIZ_COLS = ["Question", "A", "B", "C", "D", "E", "F", "Answer", "Marks", "Explanation"]
RESULT_COLS = ["Date", "Name", "Paper code", "Score", "Out of", "Percent", "Grade"]
BANDS = [(80, "A1"), (70, "A"), (60, "B"), (50, "C"), (40, "D"), (33, "E"), (0, "F")]


def clean(value) -> str:
    return " ".join(str(value if value is not None else "").split())


def key(value) -> str:
    return clean(value).casefold()


def text(value, label: str, *, required: bool = True, max_len: int = MAX_TEXT) -> str:
    t = clean(value)
    if required and not t:
        fail(f"Type the {label.lower()}.")
    if len(t) > max_len:
        fail(f"{label} is too long (at most {max_len} characters).")
    if t[:1] in ("=", "+", "@"):
        fail(f"{label} cannot start with {t[0]} (Excel would run it as a formula). Start it with a word.")
    return t


# ---------- CSV files ----------

def cell_out(value) -> str:
    """A cell as written to the CSV: text Excel would run as a formula (= + - @ ...) gets a leading '
    (files.csv_safe_cell; plain numbers like -5 stay numbers); text that starts with ' gets one more."""
    s = "" if value is None else str(value)
    return "'" + s if s[:1] == "'" else csv_safe_cell(s)


def cell_in(t: str) -> str:
    """Undo cell_out when a quiz is read back: '-x comes back as -x."""
    return t[1:] if t[:1] == "'" and t[1:2] in ("=", "+", "-", "@", "'", "\t", "\r", "\n") else t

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
            w.writerow([cell_out(x) for x in values])
            with open(path, "x", encoding="utf-8-sig", newline="") as f:
                f.write(buf.getvalue())
            return
        rows, delim, raw, enc = rows_of(path)
        if enc == "utf-16":
            fail(f"{path.name} is saved as Unicode text. In Excel use Save As, CSV UTF-8, then try again.")
        nl = "\r\n" if b"\r\n" in raw or not raw else "\n"
        buf = io.StringIO()
        csv.writer(buf, delimiter=delim, lineterminator=nl).writerow([cell_out(x) for x in values])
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


def quiz_path(value, *, must_exist: bool) -> Path:
    t = clean(value).strip('"')
    if not t:
        fail("Choose the quiz file (a .csv file; type a new name to start a new quiz).")
    p = Path(t)
    if p.suffix.lower() in (".xlsx", ".xls", ".ods"):
        fail(f"{p.name} is an Excel file. Save it as CSV first (Question, A, B, C, D, Answer columns).")
    if p.suffix.lower() not in (".csv", ".txt"):
        fail(f"{p.name} is not a .csv file. Give the quiz a name ending in .csv.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a quiz file.")
    if must_exist and not p.is_file():
        fail(f"There is no quiz at {p} yet. Choose Add a question to start it.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return p


def results_path(quiz: Path) -> Path:
    return quiz.with_name(f"{quiz.stem} results.csv")


def marks(value, label: str = "Marks") -> float:
    t = clean(value)
    if not t:
        return 1.0
    n = number(t, label, minimum=0.25, maximum=100)
    if round(n * 4) != n * 4:
        fail(f"{label} must be a whole number or end in .25, .5 or .75.")
    return n


@dataclass
class Question:
    text: str
    options: list[str]
    answer: int          # index into options
    marks: float
    explanation: str
    row: int


def make_question(q, opts: list, answer, mark, expl, row: int = 0) -> Question:
    qt = text(q, "Question")
    raw = [clean(o) for o in opts]
    while raw and not raw[-1]:
        raw.pop()
    if any(not o for o in raw):
        gap = LETTERS[raw.index("")]
        fail(f"Option {gap} is empty but a later option is filled. Fill the options in order A, B, C ...")
    if len(raw) < 2:
        fail("A question needs at least two options (A and B). For true/false, write True and False.")
    for o, letter in zip(raw, LETTERS):
        text(o, f"Option {letter}")
    if len({key(o) for o in raw}) != len(raw):
        fail("Two options are the same. Each option must be different.")
    a = clean(answer).upper().rstrip(").")
    if a not in LETTERS[:len(raw)] or len(a) != 1:
        fail(f"The answer must be one of the option letters {', '.join(LETTERS[:len(raw)])}.")
    return Question(qt, raw, LETTERS.index(a), marks(mark), text(expl, "Explanation", required=False), row)


def load_quiz(path: Path) -> list[Question]:
    if not path.is_file():
        return []
    rows, _, _, _ = rows_of(path)
    start = next((i for i, r in enumerate(rows) if any(c.strip() for c in r)), None)
    if start is None:
        return []
    head = [key(c).rstrip(":") for c in rows[start]]
    def col(*names):
        return next((i for i, h in enumerate(head) if h in names), None)
    qi, ai = col("question", "q"), col("answer", "correct", "key")
    opt = [col(letter.lower(), f"option {letter.lower()}") for letter in LETTERS]
    mi, ei = col("marks", "mark", "points"), col("explanation", "reason", "note")
    if qi is None or ai is None or opt[0] is None or opt[1] is None:
        fail(f"{path.name} is not a quiz: the first row should be Question, A, B, C, D, Answer (Marks and "
             "Explanation are optional).")
    out = []
    for i in range(start + 1, len(rows)):
        r = rows[i]
        if not any(c.strip() for c in r):
            continue
        get = lambda j: cell_in(r[j]) if j is not None and j < len(r) else ""
        try:
            out.append(make_question(get(qi), [get(j) for j in opt], get(ai), get(mi), get(ei), i + 1))
        except Exception as e:
            fail(f"Row {i + 1} of {path.name}: {e}")
        if len(out) > MAX_QUESTIONS:
            fail(f"{path.name} has more than {MAX_QUESTIONS} questions.")
    return out


def paper_code(value) -> int:
    t = clean(value)
    return int(number(t, "Paper code", integer=True, minimum=0, maximum=9999)) if t else 0


def version(qs: list[Question], code: int) -> list[Question]:
    """The paper for a code: 0 keeps the file's order; any other code shuffles questions and options the
    same way every time (options like 'All of the above' stay last)."""
    if code == 0:
        return list(qs)
    rng = random.Random(code * 7919 + len(qs))
    order = list(qs)
    rng.shuffle(order)
    out = []
    for q in order:
        idx = list(range(len(q.options)))
        fixed = [i for i in idx if re.search(r"\b(all|none|both) of (the )?(above|these)\b|^(true|false)$",
                                                 q.options[i], re.I)]
        movable = [i for i in idx if i not in fixed]
        rng.shuffle(movable)
        new = movable + fixed
        out.append(Question(q.text, [q.options[i] for i in new], new.index(q.answer), q.marks, q.explanation, q.row))
    return out


def paper_text(qs: list[Question], title: str, code: int, *, key: bool = False) -> str:
    total = sum(q.marks for q in qs)
    varied = any(x.marks != 1 for x in qs)
    lines = [title + (f"  (paper code {code})" if code else ""),
             f"{len(qs)} questions, {fmt(total)} marks. Choose one answer for each question.", ""]
    for n, q in enumerate(qs, 1):
        m = f"  [{fmt(q.marks)} mark{'s' if q.marks != 1 else ''}]" if varied else ""
        lines.append(f"{n}. {q.text}{m}")
        lines += [f"   ({LETTERS[i]}) {o}" for i, o in enumerate(q.options)]
        if key:
            lines.append(f"   Answer: {LETTERS[q.answer]}" + (f" - {q.explanation}" if q.explanation else ""))
        lines.append("")
    if key:
        lines.append("Key in one line: " + "".join(LETTERS[q.answer] for q in qs))
    return "\n".join(lines).rstrip() + "\n"


def fmt(n: float) -> str:
    return f"{n:g}" if n == int(n) else f"{n:.2f}".rstrip("0")


def read_answers(value, qs: list[Question]) -> list[int | None]:
    """'1A 2C 3B', '1-a, 2-c' or 'ACB-D' (- or _ for a question left out) -> option index or None."""
    t = str(value or "").upper().strip()
    if not t:
        fail("Type the answers, e.g. ACBD or 1A 2C 3B 4D. Use - for a question left out.")
    n = len(qs)
    got: list[int | None] = [None] * n
    if re.search(r"\d", t):
        pairs = re.findall(r"(\d+)\s*[-.:)=]?\s*([A-Z_-])", t)
        rest = re.sub(r"(\d+)\s*[-.:)=]?\s*([A-Z_-])", "", t)
        if re.search(r"[0-9A-Z]", rest) or not pairs:
            fail("Write numbered answers like 1A 2C 3B, or just the letters in order like ACB.")
        seen = set()
        for num, letter in pairs:
            k = int(num)
            if not 1 <= k <= n:
                fail(f"There is no question {k}; the paper has {n} questions.")
            if k in seen:
                fail(f"Question {k} is answered twice.")
            seen.add(k)
            got[k - 1] = None if letter in "-_" else _letter(letter, qs[k - 1], k)
        return got
    letters = re.sub(r"[\s,;|/]+", "", t)
    if not re.fullmatch(r"[A-Z_-]+", letters):
        fail("Answers can only be letters A to F, and - for a question left out.")
    if len(letters) != n:
        fail(f"You gave {len(letters)} answers for {n} questions. Use - for a question you left out.")
    return [None if ch in "-_" else _letter(ch, q, i + 1) for i, (ch, q) in enumerate(zip(letters, qs))]


def _letter(ch: str, q: Question, k: int) -> int:
    i = LETTERS.find(ch)
    if i < 0 or i >= len(q.options):
        fail(f"Question {k} has options {LETTERS[0]}-{LETTERS[len(q.options) - 1]}; {ch} is not one of them.")
    return i


def mark(qs: list[Question], answers: list, minus: float) -> dict:
    score = 0.0
    right = wrong = left = 0
    rows = []
    for n, (q, a) in enumerate(zip(qs, answers), 1):
        if a is None:
            got, state = 0.0, "left out"
            left += 1
        elif a == q.answer:
            got, state = q.marks, "right"
            right += 1
        else:
            got, state = -minus * q.marks, "wrong"
            wrong += 1
        score += got
        rows.append([n, LETTERS[a] if a is not None else "-", LETTERS[q.answer], state, fmt(got), q.explanation])
    total = sum(q.marks for q in qs)
    pct = max(0.0, score) / total * 100 if total else 0.0
    return {"score": score, "total": total, "pct": pct, "right": right, "wrong": wrong, "left": left,
            "rows": rows, "grade": grade(pct)}


def grade(pct: float) -> str:
    return next(g for cut, g in BANDS if pct + 1e-9 >= cut)
