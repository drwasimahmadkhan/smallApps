from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

WORDS = "Word,Meaning,Example\nbeautiful,khoobsurat; haseen,What a beautiful day\nrestaurant,dhaba; hotel,\nwater,پانی,\n"


def make(tmp_path, log=None):
    lst = tmp_path / "words.csv"
    lst.write_text(WORDS, encoding="utf-8")
    if log:
        (tmp_path / "words practice.csv").write_text("Date,Word,Direction,Answer,Result\n" + log, encoding="utf-8")
    return lst


def form(lst, **kw):
    v = {i.id: i.value for i in app.SPEC["inputs"]}
    v["list"] = str(lst)
    v.update(kw)
    return v


def test_kind_answer_checking():
    assert core.judge("Hotel", "dhaba; hotel")[0] == core.RIGHT          # any one meaning, any case
    assert core.judge("to go", "go")[0] == core.RIGHT                    # leading 'to' ignored
    assert core.judge("کتاب", "کِتاب")[0] == core.RIGHT                  # Urdu zer mark ignored
    assert core.judge("beautifull", "beautiful") == (core.ALMOST, "beautiful")   # one letter off
    assert core.judge("khubsurat", "khoobsurat")[0] == core.ALMOST       # two off in a long word
    assert core.judge("bk", "book")[0] == core.WRONG
    assert core.judge("?", "book")[0] == core.WRONG


def test_leitner_boxes_by_hand(tmp_path):
    # right on 1, 3, 7, 15 and 31 Dec: boxes 2 (2 days), 3 (4), 4 (8), 5 (16), then mastered (32 days)
    log = "".join(f"{d},water,word to meaning,pani,right\n" for d in
                  ("2026-12-01", "2026-12-03", "2026-12-07", "2026-12-15", "2026-12-31"))
    lst = make(tmp_path, log)
    r = app.compute(form(lst, action=app.PROGRESS), date(2027, 1, 5))
    water = next(row for row in r.rows if row[0] == "water")
    assert water[3:7] == ["mastered", "01-Feb-2027", 5, 0]
    assert dict(r.items)["Mastered"] == "1 of 3"
    # one wrong answer sends it back to box 1, asked again the same day
    items, _ = core.load_progress(core.load_words(lst), core.log_path(lst), date(2027, 2, 1))
    it = items[("water", core.W2M)]
    core.apply(it, core.WRONG, date(2027, 2, 1))
    assert (it.box, it.due) == (1, date(2027, 2, 1))


def test_practice_session(tmp_path):
    lst = make(tmp_path)
    today = date(2026, 12, 1)
    with pytest.raises(InputError, match="Ask me the next word first"):
        app.compute(form(lst, action=app.CHECK, answer="haseen"), today)
    r = app.compute(form(lst, action=app.ASK, direction="Meaning → word"), today)
    assert r.text == "khoobsurat; haseen"
    r = app.compute(form(lst, action=app.CHECK, answer="Beautiful", direction="Meaning → word"), today)
    assert dict(r.items)["Result"] == "Right!"
    assert 'again on 03-Dec-2026 (box 2)' in r.note
    assert r.text == "dhaba; hotel"  # the next question is already shown
    r = app.compute(form(lst, action=app.CHECK, answer="resturant", direction="Meaning → word"), today)
    assert dict(r.items)["Result"] == "Almost: check the spelling."
    log = (tmp_path / "words practice.csv").read_text(encoding="utf-8-sig").splitlines()
    assert log == ["Date,Word,Direction,Answer,Result", "2026-12-01,beautiful,meaning to word,Beautiful,right",
                   "2026-12-01,restaurant,meaning to word,resturant,almost"]


def test_add_words(tmp_path):
    lst = tmp_path / "new list.csv"
    r = app.compute(form(lst, action=app.ADD, word="book", meaning="kitab; کتاب", example="I read a book"), date(2026, 12, 1))
    assert dict(r.items)["Words in the list"] == "1"
    assert lst.read_bytes() == "\ufeffWord,Meaning,Example\r\nbook,kitab; کتاب,I read a book\r\n".encode("utf-8")
    with pytest.raises(InputError, match="already in the list"):
        app.compute(form(lst, action=app.ADD, word="Book", meaning="x"), date(2026, 12, 1))


def test_bad_input_is_refused(tmp_path):
    lst = make(tmp_path)
    with pytest.raises(InputError, match="New words per day"):
        app.compute(form(lst, new_per_day="ten"), date(2026, 12, 1))
    app.compute(form(lst, action=app.ASK), date(2026, 12, 1))
    with pytest.raises(InputError, match="Type your answer"):
        app.compute(form(lst, action=app.CHECK, answer="  "), date(2026, 12, 1))
    with pytest.raises(InputError, match="no word list"):
        app.compute(form(tmp_path / "missing.csv"), date(2026, 12, 1))
    bad = tmp_path / "bad.csv"
    bad.write_text("Word,Meaning\nbook,\n", encoding="utf-8")
    with pytest.raises(InputError, match="Row 2 of bad.csv needs both"):
        app.compute(form(bad), date(2026, 12, 1))
