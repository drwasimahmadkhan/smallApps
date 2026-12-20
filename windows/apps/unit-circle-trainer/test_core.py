from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

# Worked out by hand from the reference angles and ASTC (any trigonometry textbook's unit circle):
# angle: (sin, cos, tan)
HAND = {0: ("0", "1", "0"), 30: ("1/2", "sqrt3/2", "sqrt3/3"), 45: ("sqrt2/2", "sqrt2/2", "1"),
        60: ("sqrt3/2", "1/2", "sqrt3"), 90: ("1", "0", "undefined"), 120: ("sqrt3/2", "-1/2", "-sqrt3"),
        135: ("sqrt2/2", "-sqrt2/2", "-1"), 150: ("1/2", "-sqrt3/2", "-sqrt3/3"), 180: ("0", "-1", "0"),
        210: ("-1/2", "-sqrt3/2", "sqrt3/3"), 225: ("-sqrt2/2", "-sqrt2/2", "1"), 240: ("-sqrt3/2", "-1/2", "sqrt3"),
        270: ("-1", "0", "undefined"), 300: ("-sqrt3/2", "1/2", "-sqrt3"), 315: ("-sqrt2/2", "sqrt2/2", "-1"),
        330: ("-1/2", "sqrt3/2", "-sqrt3/3")}


def form(**kw):
    v = {i.id: i.value for i in app.SPEC["inputs"]}
    v.update(kw)
    return v


def test_every_value_matches_the_hand_table():
    assert core.ANGLES == sorted(HAND)
    for d, vals in HAND.items():
        for f, want in zip(("sin", "cos", "tan"), vals):
            assert str(core.value(f, d)).replace("\u221a", "sqrt") == want, (f, d)
    # reciprocals: sec 120 = 1/(-1/2) = -2, csc 225 = -2/sqrt2 = -sqrt2, cot 330 = -sqrt3, sec 30 = 2/sqrt3 = 2sqrt3/3
    assert [str(core.value(f, d)) for f, d in [("sec", 120), ("csc", 225), ("cot", 330), ("sec", 30), ("cot", 270),
                                               ("csc", 0)]] == ["-2", "-\u221a2", "-\u221a3", "2\u221a3/3", "0", "undefined"]
    assert [core.radians(d) for d in (210, 45, 180, 270, 0, -30)] == ["7\u03c0/6", "\u03c0/4", "\u03c0", "3\u03c0/2", "0", "-\u03c0/6"]


def test_answers_in_many_forms_are_read_safely():
    assert core.read_answer("sqrt(3)/2")[0] == "exact" and abs(core.read_answer("sqrt(3)/2")[1] - 0.8660254) < 1e-6
    assert core.mark("1/\u221a3", core.value("tan", 30)) == (True, "right")       # same as sqrt3/3
    assert core.mark("2/sqrt3", core.value("sec", 30)) == (True, "right")
    assert core.mark("\u2212\u00bd", core.value("sin", 210)) == (True, "right")    # unicode minus and half
    assert core.mark("3. -1/2", core.value("cos", 240)) == (True, "right")         # numbered line
    assert core.mark("0.87", core.value("sin", 60)) == (True, "right (as a decimal)")
    assert core.mark("0.8", core.value("sin", 60)) == (False, "wrong")
    assert core.mark("UNDEFINED", core.value("tan", 270)) == (True, "right")
    assert core.mark("0", core.value("tan", 90)) == (False, "wrong")
    assert core.mark("__import__('os')", core.value("sin", 30)) == (False, "could not read it")
    assert core.mark("1/0", core.value("sin", 30)) == (False, "could not read it")
    assert core.mark("sqrt" + "9" * 400, core.value("sin", 30)) == (False, "could not read it")   # no overflow


def test_a_quiz_is_repeatable_and_marked_against_the_hand_table():
    v = form(quiz=7, count=12, funcs=core.SCT, form=core.MIXED)
    q1 = core.questions(7, 12, ["sin", "cos", "tan"], core.MIXED)
    assert q1 == core.questions(7, 12, ["sin", "cos", "tan"], core.MIXED)     # same number, same quiz
    assert len({(f, d) for f, d, _ in q1}) == 12                              # no repeats
    assert core.questions(8, 12, ["sin", "cos", "tan"], core.MIXED) != q1
    quiz = app.compute(v)
    assert quiz.text.splitlines()[0] == f"1. {q1[0][0]} {q1[0][2]} = ?"
    answers = [HAND[d][("sin", "cos", "tan").index(f)] for f, d, _ in q1]
    answers[0], answers[1] = "2", ""                                          # one wrong, one left out
    res = app.compute(form(action=core.CHECK, quiz=7, count=12, funcs=core.SCT, form=core.MIXED,
                           answers="\n".join(answers) + "\n\n"))
    items = dict(res.items)
    assert items["Score"] == "10 of 12" and items["Percent"] == "83%"
    assert res.rows[0][4] == "wrong" and res.rows[1][4] == "no answer" and res.rows[2][4] == "right"
    short = app.compute(form(count=40, funcs=core.SC))
    assert dict(short.items)["Questions"] == "32" and "Only 32 different questions" in short.note


def test_reference_table_and_explaining_an_angle():
    t = app.compute(form(action=core.TABLE, funcs=core.ALL6))
    assert t.rows[7] == ["150\u00b0", "5\u03c0/6", "Q2", "30\u00b0", "1/2", "-\u221a3/2", "-\u221a3/3", "-2\u221a3/3",
                         "2", "-\u221a3"]
    e = app.compute(form(action=core.EXPLAIN, angle="-30"))
    items = dict(e.items)
    assert items["Same position as"].startswith("330") and items["Where"] == "quadrant 4 (cos and sec positive)"
    assert items["Reference angle"] == "30\u00b0" and e.rows[0][:2] == ["sin", "-1/2"]
    assert dict(app.compute(form(action=core.EXPLAIN, angle="7pi/6")).items)["Reference angle"] == "30\u00b0"
    odd = app.compute(form(action=core.EXPLAIN, angle="20"))
    assert odd.rows[0] == ["sin", "-", "0.342020"] and "no simple exact value" in odd.note   # sin 20 = 0.3420201
    assert app.compute(form(action=core.EXPLAIN, angle="90")).rows[2] == ["tan", "undefined", "undefined"]
    big = dict(app.compute(form(action=core.EXPLAIN, angle="1000000")).items)
    assert big["Same position as"].startswith("280\u00b0") and big["Angle"] == "1,000,000\u00b0"   # 1e6 - 2777*360
    near = dict(app.compute(form(action=core.EXPLAIN, angle="3.14159 rad")).items)
    assert near["Angle"] == "179.999848\u00b0" and near["Where"] == "quadrant 2"   # just short of 180


def test_bad_settings_are_refused_with_a_reason():
    with pytest.raises(InputError, match="Number of questions must be at most 48"):
        app.compute(form(count=60))
    with pytest.raises(InputError, match="Quiz number must be a whole number"):
        app.compute(form(quiz="2.5"))
    with pytest.raises(InputError, match="Enter a valid number for Quiz number"):
        app.compute(form(quiz="abc"))
    with pytest.raises(InputError, match="Type your answers"):
        app.compute(form(action=core.CHECK, answers="\n \n"))
    with pytest.raises(InputError, match="12 answer lines but only 10"):
        app.compute(form(action=core.CHECK, answers="\n".join(["1/2"] * 12)))
    with pytest.raises(InputError, match="Angle \\(degrees\\)"):
        app.compute(form(action=core.EXPLAIN, angle="thirty"))
    with pytest.raises(InputError, match="Type an angle"):
        app.compute(form(action=core.EXPLAIN, angle=" "))
