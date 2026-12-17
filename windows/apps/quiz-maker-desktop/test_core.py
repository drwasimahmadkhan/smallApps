import csv
from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

HERE = Path(__file__).parent
app = loader.load(HERE / "app.py")
core = app.core
DAY = date(2026, 3, 2)


def add(quiz, question, options, answer, marks="1", explanation=""):
    return app.compute({"quiz": str(quiz), "action": app.ADD, "question": question, "options": options,
                        "answer": answer, "marks": marks, "explanation": explanation}, today=DAY)


def make(tmp_path):
    quiz = tmp_path / "Class 5 GK.csv"
    add(quiz, "Capital of Pakistan?", "Lahore\nIslamabad\nKarachi\nQuetta", "B")
    add(quiz, "2 + 3 x 4 = ?", "A) 20\nB) 14\nC) 24", "b", marks="2", explanation="Multiply first: 3 x 4 = 12, then add 2.")
    add(quiz, "The sun is a star.", "True\nFalse", "A")
    return quiz


def mark(quiz, answers, **kw):
    v = {"quiz": str(quiz), "action": app.MARK, "answers": answers, "code": "0"}
    v.update(kw)
    return app.compute(v, today=DAY)


def test_add_and_answer_key(tmp_path):
    quiz = make(tmp_path)
    qs = core.load_quiz(quiz)
    assert [q.text for q in qs] == ["Capital of Pakistan?", "2 + 3 x 4 = ?", "The sun is a star."]
    assert qs[1].options == ["20", "14", "24"]          # typed "A) 20" lost its letter
    assert [q.answer for q in qs] == [1, 1, 0] and [q.marks for q in qs] == [1, 2, 1]
    rows = list(csv.reader(quiz.read_text(encoding="utf-8-sig").splitlines()))
    assert rows[0] == core.QUIZ_COLS and rows[2][:4] == ["2 + 3 x 4 = ?", "20", "14", "24"] and rows[2][7] == "B"
    r = app.compute({"quiz": str(quiz), "action": app.KEY, "code": "0"}, today=DAY)
    assert "Key in one line: BBA" in r.text and dict(r.items)["Total marks"] == "4"
    paper = app.compute({"quiz": str(quiz), "action": app.PAPER, "code": "0", "title": "GK test"}, today=DAY).text
    assert paper.startswith("GK test\n3 questions, 4 marks.") and "Answer" not in paper and "[2 marks]" in paper


def test_marking_by_hand(tmp_path):
    quiz = make(tmp_path)
    # all right: 1 + 2 + 1 = 4 of 4
    r = dict(mark(quiz, "B B A").items)
    assert r["Score"] == "4 out of 4" and r["Percent"] == "100.0%" and r["Grade"] == "A1"
    # numbered, Q2 left out: 1 + 1 = 2 of 4 = 50% -> C
    r = mark(quiz, "1b, 3-a")
    assert dict(r.items)["Score"] == "2 out of 4" and dict(r.items)["Grade"] == "C"
    assert r.rows[1][:4] == [2, "-", "B", "left out"]
    # Q1 right, Q2 wrong with 1/4 negative marking: 1 - 0.25 x 2 = 0.5 of 4 = 12.5% -> F
    r = mark(quiz, "BA-", minus="Lose 1/4 mark for a wrong answer")
    items = dict(r.items)
    assert items["Score"] == "0.5 out of 4" and items["Percent"] == "12.5%" and items["Grade"] == "F"
    assert items["Right / wrong / left out"] == "1 / 1 / 1"
    assert r.rows[1] == [2, "A", "B", "wrong", "-0.5", "Multiply first: 3 x 4 = 12, then add 2."]
    # all wrong with 1/2 off: -0.5 - 1 - 0.5 = -2, shown, but the percent stays 0
    r = dict(mark(quiz, "ACB", minus="Lose 1/2 mark for a wrong answer").items)
    assert r["Score"] == "-2 out of 4" and r["Percent"] == "0.0%"


def test_paper_codes_are_fixed_and_markable(tmp_path):
    quiz = make(tmp_path)
    qs = core.load_quiz(quiz)
    a, b = core.version(qs, 7), core.version(qs, 7)
    assert [(q.text, q.options) for q in a] == [(q.text, q.options) for q in b]   # same code, same paper
    assert sorted(q.text for q in a) == sorted(q.text for q in qs)
    tf = next(q for q in a if q.text == "The sun is a star.")
    assert tf.options == ["True", "False"]                                       # true/false never flipped
    for q in a:
        assert q.options[q.answer] == next(x for x in qs if x.text == q.text).options[x_ans(qs, q.text)]
    key = "".join(core.LETTERS[q.answer] for q in a)
    assert dict(mark(quiz, key, code="7").items)["Score"] == "4 out of 4"
    assert core.version(qs, 0) == qs


def x_ans(qs, text):
    return next(q.answer for q in qs if q.text == text)


def test_results_are_appended(tmp_path):
    quiz = make(tmp_path)
    mark(quiz, "BBA", name="Ayesha", save=True)
    mark(quiz, "B-A", name="Bilal", save=True)
    rows = list(csv.reader(core.results_path(quiz).read_text(encoding="utf-8-sig").splitlines()))
    assert rows[0] == core.RESULT_COLS
    assert rows[1] == ["2026-03-02", "Ayesha", "0", "4", "4", "100.0", "A1"]
    assert rows[2] == ["2026-03-02", "Bilal", "0", "2", "4", "50.0", "C"]
    with pytest.raises(InputError, match="name"):
        mark(quiz, "BBA", save=True)


def test_bad_input(tmp_path):
    quiz = make(tmp_path)
    before = quiz.read_bytes()
    with pytest.raises(InputError, match="A, B, C, D"):
        add(quiz, "Largest planet?", "Mars\nJupiter\nVenus\nEarth", "E")
    with pytest.raises(InputError, match="formula"):
        add(quiz, "=1+1", "1\n2", "B")
    with pytest.raises(InputError, match="same"):
        add(quiz, "Pick one", "Red\nred", "A")
    with pytest.raises(InputError, match="already has this question"):
        add(quiz, "capital of  Pakistan?", "A\nB", "A")
    assert quiz.read_bytes() == before
    with pytest.raises(InputError, match="2 answers for 3"):
        mark(quiz, "BB")
    with pytest.raises(InputError, match="no question 4"):
        mark(quiz, "1B 4A")
    with pytest.raises(InputError, match="options A-B"):
        mark(quiz, "BBC")
    with pytest.raises(InputError, match="Excel"):
        mark(tmp_path / "quiz.xlsx", "B")
    with pytest.raises(InputError, match="no quiz"):
        mark(tmp_path / "missing.csv", "B")
    (tmp_path / "notes.csv").write_text("Name,Phone\nAli,123\n", encoding="utf-8")
    with pytest.raises(InputError, match="not a quiz"):
        mark(tmp_path / "notes.csv", "B")


def test_formula_like_options_are_guarded_and_read_back(tmp_path):
    quiz = tmp_path / "maths.csv"
    add(quiz, "Which is the opposite of 7?", "-7\n7\n- seven (written)", "A")
    rows = list(csv.reader(quiz.read_text(encoding="utf-8-sig").splitlines()))
    assert rows[1][1:4] == ["-7", "7", "'- seven (written)"]   # a plain number stays a number; text is guarded
    qs = core.load_quiz(quiz)
    assert qs[0].options == ["-7", "7", "- seven (written)"]
    assert dict(mark(quiz, "A").items)["Score"] == "1 out of 1"
