"""Typing Tutor core: twelve graded touch-typing lessons for the standard English (QWERTY) keyboard, from the
home row to capitals, numbers and punctuation, practised line by line in a live window.

Each lesson adds a few keys to the ones learnt before. Its lines mix short key drills (mostly the new keys)
with real words that use only the keys learnt so far, from the app's own list of common English words. The
lines of a lesson are the same every time (a fixed seed per lesson and line), so progress can be compared.
Type a line and press Enter: the line is scored (accuracy position by position, speed in words per minute of
5 keystrokes) and the next line appears. A lesson is passed at the accuracy goal (92% by default; touch-typing
courses commonly ask for 90-95%); passing opens the next lesson. Progress is saved in the user's app data
folder. Keys typed wrong most often are listed so they can be practised.
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path

from smallapps_win.live import Display, LiveView, Tick, app_data_dir
from smallapps_win.spec import Result, fail, number

SLUG = "typing-tutor-desktop"
STATE_FILE = "progress.json"
HOME_LEFT, HOME_RIGHT = "asdf", "jkl;"

# (name, keys added in this lesson)
LESSONS = [
    ("Home row: left hand", "asdf"),
    ("Home row: right hand", "jkl;"),
    ("Whole home row", "gh"),
    ("Top row: e and i", "ei"),
    ("Top row: r t y u", "rtyu"),
    ("Top row: q w o p", "qwop"),
    ("Bottom row: c v b n m", "cvbnm"),
    ("Bottom row: z x , . /", "zx,./"),
    ("Capital letters (Shift)", "ABCDEFGHIJKLMNOPQRSTUVWXYZ"),
    ("Numbers 1 to 0", "1234567890"),
    ("Punctuation: ' \" ? ! - ( ) :", "'\"?!-():"),
    ("All keys together", ""),
]
SHOW = ["Lessons and progress", "Practice lines of the chosen lesson"]
LESSON_NAMES = [f"{i}. {n}" for i, (n, _) in enumerate(LESSONS, 1)]

WORDS = tuple(dict.fromkeys("""
a as ad add ads all ask asks dad dads fad fall falls flag flags flask gas glad glass hall halls has had half lad lads
lash sad salad salads shall slash flash dash gash hash
the be to of and in that have it for not on with he you do at this but his by from they we say her she or an will my
one would there their what so up out if about who get which go me when make can like time no just him know take
people into year your good some could them see other than then now look only come its over think also back after use
two how our work first well way even new want because any these give day most us is was are did said made find long
down call little world still own same tell part place great help through much before line right too mean old boy
follow came show around form three small set put end does another large must big such turn here why went men read
need land different home move try kind hand picture again change off play spell air away animal house point page
letter mother answer found study learn should high every near food between below country plant last school father keep
tree never start city earth eye light thought head under story saw left few while along might close something seem
next hard open example begin life always those both paper together got group often run important until children side
feet car mile night walk white sea began grow took river four carry state once book hear stop without second later
miss idea enough eat face watch far really almost let above girl sometimes mountain cut young talk soon list song
being leave family water sun moon rain market shop price money bank road bus train ticket friend phone message table
chair window door garden flower fruit milk bread rice tea sugar salt cook dinner lunch morning evening week month
today tomorrow early late busy happy quiet clean simple quick slow warm cold hot strong short teacher student class
lesson number word question report office meeting order bill pay save spend zoo box fix next quiz size
""".split()))
CONTRACTIONS = ("don't", "it's", "can't", "I'm", "we'll", "isn't", "you're", "that's", "didn't", "won't")
HYPHENATED = ("well-known", "part-time", "full-time", "first-class", "long-term", "one-way", "self-made", "old-fashioned")
LINE_WIDTH = 44


def letters_up_to(n: int) -> str:
    """All keys of lessons 1..n (1-based)."""
    return "".join(k for _, k in LESSONS[:n])


def lesson_number(value) -> int:
    v = str(value or "").strip()
    if v in LESSON_NAMES:
        return LESSON_NAMES.index(v) + 1
    return int(number(v, "Lesson", integer=True, minimum=1, maximum=len(LESSONS)))


def _drill(rng: random.Random, new: str, known: str) -> str:
    groups, out = [], 0
    while out < LINE_WIDTH - 5:
        size = rng.choice((2, 3, 3, 4))
        g = "".join(rng.choice(new) if rng.random() < 0.6 or not known else rng.choice(known) for _ in range(size))
        groups.append(g)
        out += size + 1
    return " ".join(groups)


def _fill(rng: random.Random, pool: list[str], make=lambda w, r: w) -> str:
    words, size = [], 0
    while True:
        w = make(rng.choice(pool), rng)
        if size + len(w) + (1 if words else 0) > LINE_WIDTH and words:
            return " ".join(words)
        words.append(w)
        size += len(w) + (1 if len(words) > 1 else 0)


def _numbers(w: str, r: random.Random) -> str:
    return str(r.choice((r.randint(1, 99), r.randint(100, 999), r.randint(1947, 2030)))) if r.random() < 0.4 else w


def _punct(w: str, r: random.Random) -> str:
    x = r.random()
    if x < 0.12:
        return f"({w})"
    if x < 0.22:
        return f"\"{w}\""
    if x < 0.3:
        return w + "?"
    if x < 0.38:
        return w + "!"
    if x < 0.46:
        return w + ":"
    if x < 0.54:
        return r.choice(CONTRACTIONS)
    if x < 0.6:
        return r.choice(HYPHENATED)
    return w


def lesson_lines(n: int, count: int = 6) -> list[str]:
    """The practice lines of lesson n (1-based): the same every time."""
    name, new = LESSONS[n - 1]
    letters = letters_up_to(min(n, 8))                 # the lowercase keys known by then
    lower = set(letters)
    pool = [w for w in WORDS if set(w) <= lower]
    lines = []
    for i in range(count):
        rng = random.Random(n * 1000 + i)
        if n <= 8 and (i < 2 or len(pool) < 8):        # drills on the new keys first, and while words are few
            known = "".join(ch for ch in letters if ch not in new and ch.isalpha())
            lines.append(_drill(rng, new, known or HOME_LEFT))
        elif n <= 8:
            fresh = [w for w in pool if set(w) & set(new)] or pool
            lines.append(_fill(rng, fresh if i % 2 == 0 else pool))
        elif n == 9:
            lines.append(_fill(rng, list(WORDS), lambda w, r: w.capitalize() if r.random() < 0.5 else w))
        elif n == 10:
            lines.append(_fill(rng, list(WORDS), _numbers))
        elif n == 11:
            lines.append(_fill(rng, list(WORDS), _punct))
        else:                                          # everything: capitals, numbers and punctuation
            def mixed(w, r):
                x = r.random()
                return _numbers(w, r) if x < 0.15 else _punct(w, r) if x < 0.4 else w.capitalize() if x < 0.5 else w
            lines.append(_fill(rng, list(WORDS), mixed))
    return lines


@dataclass
class LineScore:
    right: int
    wrong: int
    seconds: float
    chars: int
    missed: dict = field(default_factory=dict)      # expected key -> times typed wrong

    @property
    def accuracy(self) -> float:
        total = self.right + self.wrong
        return 100.0 * self.right / total if total else 0.0

    @property
    def wpm(self) -> float:
        return self.chars / 5 / (self.seconds / 60) if self.seconds > 0 else 0.0


def score_line(target: str, typed: str, seconds: float) -> LineScore:
    """Compare word by word (a slip in one word does not spoil the rest), position by position inside a word.
    Spaces between words count as right keys; missing or extra letters as wrong ones."""
    t_words, y_words = target.split(), typed.split()
    right = wrong = 0
    missed: dict[str, int] = {}
    for i in range(max(len(t_words), len(y_words))):
        t = t_words[i] if i < len(t_words) else ""
        y = y_words[i] if i < len(y_words) else ""
        for j in range(max(len(t), len(y))):
            a = t[j] if j < len(t) else ""
            b = y[j] if j < len(y) else ""
            if a and a == b:
                right += 1
            else:
                wrong += 1
                if a:
                    missed[a] = missed.get(a, 0) + 1
        if i < len(t_words) - 1 and i < len(y_words) - 1:
            right += 1                                   # the space after the word
    return LineScore(right, wrong, seconds, len(typed.strip()), missed)


def accuracy_goal(value) -> float:
    return number(value, "Accuracy goal (%)", minimum=50, maximum=100)


# ---------- saved progress ----------

def clean_progress(data) -> dict:
    """{'lesson': n, 'best': {'n': [accuracy, wpm]}} from saved data; anything odd is dropped."""
    out = {"lesson": 1, "best": {}}
    if not isinstance(data, dict):
        return out
    if isinstance(data.get("lesson"), int) and 1 <= data["lesson"] <= len(LESSONS):
        out["lesson"] = data["lesson"]
    best = data.get("best")
    if isinstance(best, dict):
        for k, v in best.items():
            if str(k).isdigit() and 1 <= int(k) <= len(LESSONS) and isinstance(v, list) and len(v) == 2 \
                    and all(isinstance(x, (int, float)) and 0 <= x <= 1000 for x in v):
                out["best"][str(int(k))] = [float(v[0]), float(v[1])]
    return out


def read_progress(path: Path) -> dict:
    try:
        return clean_progress(json.loads(path.read_text(encoding="utf-8-sig")))
    except FileNotFoundError:
        return clean_progress(None)
    except (OSError, ValueError, UnicodeDecodeError):
        fail(f"The saved progress ({path}) could not be read.")


# ---------- the live window ----------

class TutorView(LiveView):
    title = "Typing tutor"
    buttons = (("restart", "Restart lesson"), ("prev", "◀ Lesson"), ("next", "Lesson ▶"))
    tick_ms = 200
    big_font = 22
    text_box = True
    text_label = "Type the line above, then press Enter:"
    state_file = STATE_FILE

    def __init__(self, lesson: int, goal: float, count: int = 6):
        self.goal, self.count = goal, count
        self.best: dict[str, list[float]] = {}
        self.version = 0
        self.msg = ""
        self._start(lesson)

    def _start(self, n: int) -> None:
        self.n = n
        self.lines = lesson_lines(n, self.count)
        self.i = 0
        self.scores: list[LineScore] = []
        self.started: float | None = None
        self.finished = False
        self.version += 1

    def state(self):
        return {"lesson": self.n, "best": self.best}

    def restore(self, data, from_form: bool) -> None:
        saved = clean_progress(data)
        self.best = saved["best"]
        if not from_form and saved["lesson"] != self.n:
            self._start(saved["lesson"])

    def unlocked(self) -> int:
        """The highest lesson that may be opened: one after the last passed."""
        passed = [int(k) for k, v in self.best.items() if v[0] >= self.goal]
        return min(len(LESSONS), max(passed, default=0) + 1)

    def press(self, button: str, t: Tick) -> str | None:
        if button == "restart":
            self._start(self.n)
            return f"Lesson {self.n} from the first line."
        if button == "prev":
            if self.n == 1:
                return "This is the first lesson."
            self._start(self.n - 1)
            return None
        if button == "next":
            if self.n == len(LESSONS):
                return "This is the last lesson."
            if self.n + 1 > self.unlocked():
                return f"Pass this lesson first ({self.goal:g}% accuracy). You can also choose any lesson in Settings…."
            self._start(self.n + 1)
            return None
        return None

    def text_changed(self, text: str, t: Tick) -> None:
        if self.finished:
            return
        if self.started is None and text.strip():
            self.started = t.mono
        if "\n" in text:                              # Enter: score the line
            typed = text.split("\n", 1)[0]
            if not typed.strip():
                self.version += 1                     # an empty Enter just clears the box
                return
            secs = max(0.5, t.mono - (self.started if self.started is not None else t.mono))
            self.scores.append(score_line(self.lines[self.i], typed, secs))
            self.i += 1
            self.started = None
            self.version += 1
            if self.i >= len(self.lines):
                self._lesson_done()

    def total(self) -> LineScore:
        s = LineScore(sum(x.right for x in self.scores), sum(x.wrong for x in self.scores),
                      sum(x.seconds for x in self.scores), sum(x.chars for x in self.scores))
        for x in self.scores:
            for k, v in x.missed.items():
                s.missed[k] = s.missed.get(k, 0) + v
        return s

    def _lesson_done(self) -> None:
        self.finished = True
        tot = self.total()
        old = self.best.get(str(self.n))
        if old is None or (tot.accuracy, tot.wpm) > tuple(old):
            self.best[str(self.n)] = [round(tot.accuracy, 1), round(tot.wpm, 1)]

    def weak_keys(self, s: LineScore) -> str:
        top = sorted(s.missed.items(), key=lambda kv: (-kv[1], kv[0]))[:4]
        return ", ".join(f"{'space' if k == ' ' else k} ({v})" for k, v in top)

    def render(self, t: Tick) -> Display:
        name = LESSONS[self.n - 1][0]
        tot = self.total()
        if self.finished:
            passed = tot.accuracy >= self.goal
            lines = [f"Keys to practise: {self.weak_keys(tot)}" if tot.missed else "No wrong keys. Well done!",
                     ("Passed: Lesson ▶ opens the next lesson." if passed and self.n < len(LESSONS) else
                      "Passed: that was the last lesson." if passed else
                      f"Not passed yet: the goal is {self.goal:g}% accuracy. Restart lesson to try again.")]
            return Display(big=f"{tot.accuracy:.0f}% · {tot.wpm:.0f} WPM", sub=f"Lesson {self.n}: {name} finished",
                           lines=lines, tone="done" if passed else "warn", text="", text_id=self.version,
                           disabled=set() if passed or self.n + 1 <= self.unlocked() else {"next"})
        sub = f"Lesson {self.n} of {len(LESSONS)}: {name} · line {self.i + 1} of {len(self.lines)}"
        if self.scores:
            last = self.scores[-1]
            sub += f" · last line {last.accuracy:.0f}%, {last.wpm:.0f} WPM"
        new = LESSONS[self.n - 1][1]
        lines = [f"Next: {self.lines[self.i + 1]}" if self.i + 1 < len(self.lines) else "Last line of the lesson"]
        if new and self.n <= 8:
            lines.append("New keys: " + "  ".join(new))
        if self.n == 1 and not self.scores:
            lines.append("Rest your fingers on A S D F and J K L ; (bumps on F and J); thumbs on the space bar.")
        if tot.missed:
            lines.append(f"Keys to practise: {self.weak_keys(tot)}")
        return Display(big=self.lines[self.i], sub=sub, lines=lines, text="", text_id=self.version,
                       disabled={"prev"} if self.n == 1 else (set() if self.n + 1 <= self.unlocked() else {"next"}))


def make_view(values: dict) -> TutorView:
    return TutorView(lesson_number(values.get("lesson", LESSON_NAMES[0])), accuracy_goal(values.get("goal", "92")),
                     line_count(values.get("count", "6")))


def line_count(value) -> int:
    return int(number(value, "Lines per lesson", integer=True, minimum=3, maximum=20))


def overview(values: dict, progress_file: Path | None = None) -> Result:
    show = values.get("show", SHOW[0])
    if show not in SHOW:
        fail("Choose what to show.")
    n = lesson_number(values.get("lesson", LESSON_NAMES[0]))
    goal = accuracy_goal(values.get("goal", "92"))
    count = line_count(values.get("count", "6"))
    if show == SHOW[1]:
        lines = lesson_lines(n, count)
        return Result(items=[("Lesson", LESSON_NAMES[n - 1]), ("Keys used", " ".join(sorted(set("".join(lines)) - {" "}))),
                          ("Lines", str(len(lines)))],
                      text="\n".join(lines), note="The same lines appear in the live window for this lesson.")
    progress = read_progress(progress_file or app_data_dir(SLUG) / STATE_FILE)
    rows = []
    for i, (name, keys) in enumerate(LESSONS, 1):
        b = progress["best"].get(str(i))
        rows.append([i, name, " ".join(keys) if len(keys) <= 10 else "A to Z" if keys.isupper() else keys,
                     f"{b[0]:.1f}%" if b else "-", f"{b[1]:.0f}" if b else "-",
                     "yes" if b and b[0] >= goal else "not yet" if b else "-"])
    passed = sum(1 for r in rows if r[5] == "yes")
    items = [("Lessons passed", f"{passed} of {len(LESSONS)}"), ("Accuracy goal", f"{goal:g}%"),
             ("Last lesson opened", LESSON_NAMES[progress["lesson"] - 1])]
    return Result(items=items, columns=["#", "Lesson", "New keys", "Best accuracy", "Best WPM", "Passed"],
                  rows=rows, note="Speed is words per minute of 5 keystrokes. Progress is saved on this PC only.")
