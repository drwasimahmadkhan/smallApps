import random
import string
import unicodedata
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
T = Tick.at(datetime(2026, 12, 18, 17, 0), mono=1)


def test_urdu_alphabet_order_and_code_points():
    # the 39 letters, in order, as listed in the Wikipedia article "Urdu alphabet"
    assert core.URDU == "ابپتٹثجچحخدڈذرڑزژسشصضطظعغفقکگلمنںوہھءیے"
    assert len(core.URDU) == 39 and len(core.URDU_MAIN) == 36
    names = [unicodedata.name(c) for c in core.URDU]
    assert names[27] == "ARABIC LETTER KEHEH" and names[34] == "ARABIC LETTER HEH GOAL"   # ک and ہ, not Arabic kaf/heh
    assert names[-2:] == ["ARABIC LETTER FARSI YEH", "ARABIC LETTER YEH BARREE"]          # ی and ے
    rng = random.Random(3)
    seen = set()
    for _ in range(400):
        q = core.question(core.GAMES[5], rng)
        k = core.URDU_MAIN.index(q.show)
        assert q.right == core.URDU_MAIN[k + 1] and q.show not in "نہ" and len(set(q.choices)) == 3
        seen.add(q.show)
    assert "ب" in seen and "و" in seen and "ے" not in seen       # the last letter is never asked about


def test_numbers_and_letters_questions_are_right():
    rng = random.Random(11)
    for _ in range(300):
        q = core.question(core.GAMES[0], rng, 10)
        assert q.show.count("★") == int(q.right) and 1 <= int(q.right) <= 10
        a = core.question(core.GAMES[1], rng, 10)
        x, y = (int(v) for v in a.show.split(" = ")[0].split(" + "))
        assert int(a.right) == x + y <= 10 and all(0 <= int(c) <= 10 for c in a.choices)
        s = core.question(core.GAMES[2], rng, 20)
        x, y = (int(v) for v in s.show.split(" = ")[0].split(" − "))
        assert int(s.right) == x - y >= 0
        n = core.question(core.GAMES[3], rng)
        assert ord(n.right) == ord(n.show[0]) + 1
        c = core.question(core.GAMES[4], rng)
        assert c.right.lower() == c.show.lower() and c.right != c.show
        assert len({*q.choices}) == len({*a.choices}) == len({*n.choices}) == 3
    assert core.stars(7) == "★★★★★ ★★"
    assert core.stars(12) == "★★★★★ ★★★★★\n★★"


def test_play_try_again_stars_and_shown_answer():
    view = core.make_view({"game": core.GAMES[3], "top": "10"}, rng=random.Random(5))
    q = view.g.q
    d = view.render(T)
    assert d.big.split("\n")[0] == q.show and d.disabled == {"next"}
    assert d.big.split("\n")[1] == "      ".join(f"{m} {c}" for m, c in zip(core.MARKS, q.choices))
    view.press("abc"[q.answer], T)
    d = view.render(T)
    assert d.tone == "done" and d.chime and d.lines[0].startswith("Stars: ★ (1 of 1)")
    view.press("next", T)
    q2 = view.g.q
    wrong = [i for i in range(3) if i != q2.answer]
    view.press("abc"[wrong[0]], T)
    d = view.render(T)
    assert (d.sub, d.tone) == ("Not quite. Try again!", "warn") and "✗" in d.big.split("\n")[1]
    view.press("abc"[wrong[1]], T)
    d = view.render(T)
    assert d.sub.startswith(f"It is {core.MARKS[q2.answer]} {q2.right}.") and d.disabled == {"a", "b", "c"}
    assert d.lines[0] == "Stars: ★ (1 of 2)"                     # no star after two wrong tries


def test_worksheet_is_repeatable_with_its_number():
    one = core.worksheet({"game": core.GAMES[1], "top": "10", "count": "8", "seed": "1947"})
    two = core.worksheet({"game": core.GAMES[1], "top": "10", "count": "8", "seed": "1947"})
    assert one.rows == two.rows and len(one.rows) == 8
    for row in one.rows:
        x, y = (int(v) for v in row[1].split(" = ")[0].split(" + "))
        assert int(row[4]) == x + y
    assert dict(one.items)["Worksheet number"] == "1947"


def test_bad_settings_are_refused():
    with pytest.raises(InputError, match="at least 5"):
        core.top_number("3")
    with pytest.raises(InputError, match="Choose a game"):
        app.SPEC["live"]({"game": "Chess", "top": "10"})
    with pytest.raises(InputError, match="at most 50"):
        core.worksheet({"game": core.GAMES[0], "count": "500"})
    with pytest.raises(InputError, match="valid number for Worksheet number"):
        core.worksheet({"game": core.GAMES[0], "seed": "abc"})
