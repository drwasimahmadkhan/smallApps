from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def form(deck, **kw):
    v = {"deck": str(deck), "action": app.NEXT, "front": "", "back": "", "new_per_day": "20"}
    v.update(kw)
    return v


def test_sm2_intervals_worked_by_hand():
    c = core.Card("Kitab", "Book", 2)
    steps = [("Good", date(2026, 12, 1)), ("Good", date(2026, 12, 2)), ("Good", date(2026, 12, 8))]
    for g, d in steps:
        core.schedule(c, g, d)
    # 1 day, then 6 days, then 6 x 2.5 = 15 days
    assert (c.interval, c.due) == (15, date(2026, 12, 23))
    core.schedule(c, "Again", date(2026, 12, 23))
    assert (c.interval, c.due, c.ease) == (0, date(2026, 12, 23), 2.3)
    for d in (date(2026, 12, 23), date(2026, 12, 24), date(2026, 12, 30)):
        core.schedule(c, "Good", d)
    # 1, 6, then 6 x 2.3 = 13.8 -> 14 days after 30 Dec = 13 Jan 2027
    assert (c.interval, c.due) == (14, date(2027, 1, 13))
    e = core.Card("Pani", "Water", 3)
    core.schedule(e, "Easy", date(2026, 12, 1))
    assert (e.interval, e.ease) == (4, 2.65)
    core.schedule(e, "Hard", date(2026, 12, 5))  # max(4 + 1, 4 x 1.2 = 4.8 -> 5)
    assert (e.interval, e.ease, e.due) == (5, 2.5, date(2026, 12, 10))


def test_study_session_from_a_deck_and_its_history(tmp_path):
    deck = tmp_path / "urdu words.csv"
    deck.write_text("Front,Back\nKitab,Book\nPani,Water\nGhar,House\nDost,Friend\n", encoding="utf-8")
    (tmp_path / "urdu words progress.csv").write_text(
        "Date,Card,Grade\n2026-12-01,Kitab,Good\n2026-12-01,Pani,Good\n2026-12-02,pani,Good\n2026-12-01,Old card,Good\n",
        encoding="utf-8")
    today = date(2026, 12, 2)
    # Kitab is due (1 day after 1 Dec); Pani was answered today (next in 6 days); Ghar and Dost are new.
    r = app.compute(form(deck, new_per_day="1"), today)
    assert r.text == "Kitab"
    assert dict(r.items)["Card"] == "1 of 2 waiting (review)"  # Kitab + one new card (limit 1, none seen today)
    with pytest.raises(InputError, match="Show the answer first"):
        app.compute(form(deck, action="Good (remembered)"), today)
    r = app.compute(form(deck, action=app.ANSWER), today)
    assert r.text.endswith("Book")
    r = app.compute(form(deck, action="Good (remembered)", new_per_day="1"), today)
    assert "Recorded Good for \"Kitab\": you will see it in 6 days (08-Dec-2026)" in r.note
    assert r.text == "Ghar"
    assert (tmp_path / "urdu words progress.csv").read_text(encoding="utf-8").endswith("2026-12-02,Kitab,Good\n")
    r = app.compute(form(deck, action=app.OVERVIEW), today)
    items = dict(r.items)
    assert items["New"] == "2" and items["Learning"] == "2" and items["Remembered (last 30 days)"] == "100% of 4"
    assert "1 answer(s) belong to cards no longer in the deck" in r.note


def test_add_cards_and_anki_exports(tmp_path):
    deck = tmp_path / "new deck.csv"
    app.compute(form(deck, action=app.ADD, front="Capital of Pakistan?", back="Islamabad"), date(2026, 12, 1))
    r = app.compute(form(deck, action=app.ADD, front="Largest city?", back="Karachi"), date(2026, 12, 1))
    assert dict(r.items)["Cards in the deck"] == "2"
    assert deck.read_bytes().startswith(b"\xef\xbb\xbfFront,Back\r\n")
    with pytest.raises(InputError, match="already has a card"):
        app.compute(form(deck, action=app.ADD, front="capital of  pakistan?", back="x"), date(2026, 12, 1))
    tsv = tmp_path / "anki.txt"
    tsv.write_text("hola\thello\ngracias\tthank you\n", encoding="utf-8")  # no header row
    assert [c.front for c in core.load_deck(tsv)] == ["hola", "gracias"]


def test_bad_input_is_refused(tmp_path):
    deck = tmp_path / "d.csv"
    deck.write_text("Front,Back\nA,1\n", encoding="utf-8")
    with pytest.raises(InputError, match="New cards per day"):
        app.compute(form(deck, new_per_day="many"), date(2026, 12, 1))
    with pytest.raises(InputError, match="formula"):
        app.compute(form(deck, action=app.ADD, front="=1+1", back="2"), date(2026, 12, 1))
    with pytest.raises(InputError, match="Excel file"):
        app.compute(form(tmp_path / "d.xlsx"), date(2026, 12, 1))
    dup = tmp_path / "dup.csv"
    dup.write_text("Front,Back\nA,1\na,2\n", encoding="utf-8")
    with pytest.raises(InputError, match="Rows 2 and 3"):
        app.compute(form(dup), date(2026, 12, 1))
    (tmp_path / "d progress.csv").write_text("Date,Card,Grade\n2026-12-01,A,Perfect\n", encoding="utf-8")
    with pytest.raises(InputError, match="Row 2 of d progress.csv"):
        app.compute(form(deck), date(2026, 12, 1))
