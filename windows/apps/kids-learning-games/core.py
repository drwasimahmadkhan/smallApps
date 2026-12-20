"""Kids Learning Games core: gentle counting, sums and alphabet games (English and Urdu letters) for young
children, played in a live window with three big answer buttons, and printable worksheets with an answer key.

No ads, no network, no clock: a question waits as long as the child needs. A wrong answer says "try again";
after two wrong tries the right answer is shown. A star is earned for each question answered right first time.

Urdu letters follow the 39-letter order of the Urdu alphabet (as in the Wikipedia article "Urdu alphabet"):
ا ب پ ت ٹ ث ج چ ح خ د ڈ ذ ر ڑ ز ژ س ش ص ض ط ظ ع غ ف ق ک گ ل م ن ں و ہ ھ ء ی ے
School charts (qaida) differ only in where they put ں, ھ and ء, or leave them out. So the "what comes next"
game uses the other 36 letters and never asks what comes after ن or ہ, where charts disagree; every question
then has the same answer on any chart. Urdu letters are written with their proper Urdu code points (ک, ی, ہ,
not the Arabic look-alikes).
"""
from __future__ import annotations

import random
import string
from dataclasses import dataclass, field

from smallapps_win.live import Display, LiveView, Tick
from smallapps_win.spec import Result, fail, number

GAMES = ["Counting", "Adding", "Taking away", "English letters: what comes next",
         "English letters: capital and small", "Urdu letters: what comes next"]
URDU = ("\u0627\u0628\u067e\u062a\u0679\u062b\u062c\u0686\u062d\u062e\u062f\u0688\u0630\u0631\u0691\u0632\u0698"
        "\u0633\u0634\u0635\u0636\u0637\u0638\u0639\u063a\u0641\u0642\u06a9\u06af\u0644\u0645\u0646\u06ba\u0648"
        "\u06c1\u06be\u0621\u06cc\u06d2")
URDU_MAIN = "".join(ch for ch in URDU if ch not in "\u06ba\u06be\u0621")       # without ں ھ ء
URDU_NOT_ASKED = "\u0646\u06c1"                                                 # ن and ہ: charts disagree on what follows
MARKS = ("●", "■", "▲")
STAR, LRM = "★", "\u200e"


@dataclass
class Question:
    show: str                 # the big picture: stars, a sum, a letter
    prompt: str
    choices: list[str]
    answer: int               # index into choices
    urdu: bool = False

    @property
    def right(self) -> str:
        return self.choices[self.answer]


def stars(n: int) -> str:
    """n stars in groups of five, so they are easy to count."""
    groups = [STAR * min(5, n - i) for i in range(0, n, 5)]
    rows = [" ".join(groups[i:i + 2]) for i in range(0, len(groups), 2)]
    return "\n".join(rows)


def _choices(rng: random.Random, right, others: list) -> tuple[list, int]:
    pool = [o for o in dict.fromkeys(others) if o != right]
    picks = rng.sample(pool, 2) + [right]
    rng.shuffle(picks)
    return picks, picks.index(right)


def top_number(value) -> int:
    return int(number(value, "Biggest number", integer=True, minimum=5, maximum=20))


def question(game: str, rng: random.Random, top: int = 10) -> Question:
    if game not in GAMES:
        fail("Choose a game.")
    if game == GAMES[0]:
        n = rng.randint(1, top)
        ch, i = _choices(rng, n, [x for x in range(max(1, n - 3), min(top, n + 3) + 1)])
        return Question(stars(n), "How many stars?", [str(c) for c in ch], i)
    if game == GAMES[1]:
        a = rng.randint(1, top - 1)
        b = rng.randint(1, top - a)
        n = a + b
        ch, i = _choices(rng, n, [x for x in range(max(0, n - 3), min(top, n + 3) + 1)])
        picture = f"  ({'●' * a} and {'●' * b})" if n <= 10 else ""
        return Question(f"{a} + {b} = ?", "How many altogether?" + picture, [str(c) for c in ch], i)
    if game == GAMES[2]:
        a = rng.randint(2, top)
        b = rng.randint(1, a)
        n = a - b
        ch, i = _choices(rng, n, [x for x in range(max(0, n - 3), min(top, n + 3) + 1)])
        return Question(f"{a} − {b} = ?", f"Take {b} away from {a}. How many are left?", [str(c) for c in ch], i)
    if game == GAMES[3]:
        k = rng.randint(0, 24)
        letters = string.ascii_uppercase
        ch, i = _choices(rng, letters[k + 1], [letters[j] for j in range(max(0, k - 2), min(26, k + 5))])
        return Question(f"{letters[k]}  →  ?", f"Which letter comes after {letters[k]}?", ch, i)
    if game == GAMES[4]:
        k = rng.randrange(26)
        small, big = string.ascii_lowercase[k], string.ascii_uppercase[k]
        if rng.random() < 0.5:
            ch, i = _choices(rng, big, list(string.ascii_uppercase))
            return Question(small, f"Which is the capital letter of {small}?", ch, i)
        ch, i = _choices(rng, small, list(string.ascii_lowercase))
        return Question(big, f"Which is the small letter of {big}?", ch, i)
    askable = [c for c in URDU_MAIN[:-1] if c not in URDU_NOT_ASKED]
    c = rng.choice(askable)
    k = URDU_MAIN.index(c)
    near = [URDU_MAIN[j] for j in range(max(0, k - 2), min(len(URDU_MAIN), k + 5))]
    ch, i = _choices(rng, URDU_MAIN[k + 1], near)
    return Question(c, f"Which Urdu letter comes after {LRM}{c}{LRM}?", ch, i, urdu=True)


def choice_line(q: Question, crossed: set[int] = frozenset()) -> str:
    """'●  7      ■  8      ▲  6': each answer beside the mark on its button. Urdu letters are fenced with
    left-to-right marks so each one stays beside its own mark whatever way the text is drawn."""
    parts = []
    for i, (m, c) in enumerate(zip(MARKS, q.choices)):
        c = f"{LRM}{c}{LRM}" if q.urdu else c
        parts.append(f"{LRM if q.urdu else ''}{m} {'✗' if i in crossed else c}")
    return "      ".join(parts)


@dataclass
class Game:
    """One child's round: the question now, tries, stars."""
    game: str
    top: int
    rng: random.Random
    asked: int = 0
    stars: int = 0
    tries: int = 0
    crossed: set = field(default_factory=set)
    solved: bool = False
    q: Question | None = None

    def next(self) -> Question:
        last = self.q.show if self.q else None
        for _ in range(5):                       # avoid the same question twice in a row
            self.q = question(self.game, self.rng, self.top)
            if self.q.show != last:
                break
        self.asked += 1
        self.tries, self.crossed, self.solved = 0, set(), False
        return self.q

    def answer(self, i: int) -> str:
        """'right', 'again', 'shown' (two wrong tries: the answer is shown) or 'done' (already answered)."""
        if self.solved or self.q is None:
            return "done"
        if i == self.q.answer:
            self.solved = True
            if self.tries == 0:
                self.stars += 1
            return "right"
        self.tries += 1
        self.crossed.add(i)
        if self.tries >= 2:
            self.solved = True
            return "shown"
        return "again"


PRAISE = ("Well done!", "Great!", "Yes, that's right!", "Super!", "Shabash!")


class KidsView(LiveView):
    title = "Learning games"
    buttons = (("a", f"  {MARKS[0]}  "), ("b", f"  {MARKS[1]}  "), ("c", f"  {MARKS[2]}  "), ("next", "Next  ▶"))
    tick_ms = 250
    big_font = 40

    def __init__(self, game: str, top: int, rng: random.Random | None = None):
        if game not in GAMES:
            fail("Choose a game.")
        self.g = Game(game, top, rng or random.Random())
        self.g.next()
        self.feedback = ""
        self.tone = "normal"
        self.ring = False

    def press(self, button: str, t: Tick) -> str | None:
        if button == "next":
            if not self.g.solved:
                self.feedback, self.tone = "Have a go first, or pick any answer to see.", "normal"
                return None
            self.g.next()
            self.feedback, self.tone = "", "normal"
            return None
        result = self.g.answer("abc".index(button))
        if result == "right":
            self.feedback = PRAISE[self.g.asked % len(PRAISE)] + ("  +1 " + STAR if self.g.tries == 0 else "")
            self.tone, self.ring = "done", True
        elif result == "again":
            self.feedback, self.tone = "Not quite. Try again!", "warn"
        elif result == "shown":
            q = self.g.q
            self.feedback = f"It is {MARKS[q.answer]} {LRM if q.urdu else ''}{q.right}{LRM if q.urdu else ''}. " \
                            "Press Next for another one."
            self.tone = "normal"
        return None

    def render(self, t: Tick) -> Display:
        q = self.g.q
        ring, self.ring = self.ring, False
        sub = self.feedback or q.prompt
        if self.g.solved and self.tone == "done":
            sub += "   Press Next ▶"
        answered = self.g.asked - (0 if self.g.solved else 1)
        lines = [(f"Stars: {STAR * min(self.g.stars, 20)}{'…' if self.g.stars > 20 else ''} ({self.g.stars} of {answered})"
                  if answered else "Stars: none yet. Pick the answer with its button below."),
                 q.prompt if self.feedback else ""]
        disabled = {"a", "b", "c"} if self.g.solved else {"next"}
        return Display(big=f"{q.show}\n{choice_line(q, self.g.crossed)}", sub=sub, lines=[x for x in lines if x],
                       tone=self.tone, chime=ring, disabled=disabled)


def make_view(values: dict, rng: random.Random | None = None) -> KidsView:
    return KidsView(values.get("game", GAMES[0]), top_number(values.get("top", "10")), rng)


def worksheet(values: dict) -> Result:
    game = values.get("game", GAMES[0])
    top = top_number(values.get("top", "10"))
    n = int(number(values.get("count") or "10", "Questions", integer=True, minimum=1, maximum=50))
    seed_text = str(values.get("seed") or "").strip()
    seed = int(number(seed_text, "Worksheet number", integer=True, minimum=1, maximum=999999)) if seed_text else \
        random.SystemRandom().randint(1, 999999)
    g = Game(game, top, random.Random(seed))
    rows = []
    for k in range(1, n + 1):
        q = g.next()
        show = q.show.replace("\n", "  ")
        rows.append([k, show, q.prompt, "   ".join(f"{m} {c}" for m, c in zip(MARKS, q.choices)), q.right])
    items = [("Game", game), ("Questions", str(n)), ("Worksheet number", str(seed)),
             ("Numbers up to", str(top) if game in GAMES[:3] else "-")]
    return Result(items=items, columns=["#", "Question", "Ask", "Choices", "Answer"], rows=rows,
                  note="Type the same worksheet number to get the same questions again. Copy or Export CSV to print; "
                       "cut off the Answer column for the child's copy.")
