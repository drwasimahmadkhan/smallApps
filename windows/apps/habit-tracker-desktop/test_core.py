from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)   # a Wednesday

LOG = """Date,Habit,Entry,Note
01-12-2026,Walk,Done,
02-12-2026,Walk,Done,
03-12-2026,Walk,Done,
04-12-2026,Walk,Done,
05-12-2026,Walk,Done,
10-12-2026,Walk,Done,
13-12-2026,Walk,Done,
14-12-2026,Walk,Done,
15-12-2026,Walk,Done,
16-12-2026,Walk,Done,
14-12-2026,Read Quran,Done,
15-12-2026,read quran,Done,
12-12-2026,No sugar,Done,
11-12-2026,Old habit,Done,
12-12-2026,Old habit,Stopped,
"""


def form(path, **kw):
    v = {"book": str(path), "action": core.SHOW, "habit": "", "date": "", "new": False, "note": "", "grid": "7"}
    v.update(kw)
    return v


def log(tmp_path):
    p = tmp_path / "habits.csv"
    p.write_text(LOG, encoding="utf-8")
    return p


def test_streaks_worked_by_hand(tmp_path):
    r = core.run(form(log(tmp_path)), TODAY)
    rows = {row[0]: row for row in r.rows}
    # Walk: 13, 14, 15, 16 in a row -> 4 now; best is 1-5 Dec = 5; 10 days in the last 30 (first mark 1 Dec,
    # so the window is 16 days): 10/16 = 62%.
    assert rows["Walk"][1:6] == ["4 days", "5 days", "10/16 (62%)", 10, "16-Dec-2026"]
    # Read Quran: 14 and 15 Dec, not yet today -> streak 2, still alive, "do it today".
    assert rows["Read Quran"][1] == "2 days (do it today)"
    # No sugar: last done 12 Dec -> streak broken.
    assert rows["No sugar"][1] == "0 days"
    items = dict(r.items)
    assert items["Done today"] == "1 of 3 habits"
    assert items["Longest streak now"] == "4 days (Walk)"
    assert items["Keep them going today"] == "Read Quran"
    assert items["Best streak ever"] == "5 days (Walk)"
    assert "Old habit" in r.note and "Old habit" not in rows
    # grid of the last 7 days, Thu 10 to Wed 16 Dec
    assert r.columns[6:] == ["Thu 10", "Fri 11", "Sat 12", "Sun 13", "Mon 14", "Tue 15", "Wed 16"]
    assert rows["Walk"][6:] == ["\u2713", "\u00b7", "\u00b7", "\u2713", "\u2713", "\u2713", "\u2713"]


def test_mark_backfill_and_undo(tmp_path):
    p = log(tmp_path)
    r = core.run(form(p, action=core.MARK, habit="read QURAN"), TODAY)
    assert r.note.startswith("Marked Read Quran done on 16-Dec-2026; streak now 3 days.")
    # filling in the missed 6-9 Dec joins Walk's two runs: 1 to 16 Dec except 11 and 12 -> streak 4, best 10
    for d in ("06-12-2026", "07-12-2026", "08-12-2026", "09-12-2026"):
        r = core.run(form(p, action=core.MARK, habit="Walk", date=d), TODAY)
    assert {row[0]: row[2] for row in r.rows}["Walk"] == "10 days"
    r = core.run(form(p, action=core.UNMARK, habit="walk", date="16-12-2026"), TODAY)
    assert r.note.startswith("Took back Walk on 16-Dec-2026; streak now 3 days.")
    assert p.read_text(encoding="utf-8").splitlines()[-1] == "16-Dec-2026,Walk,Undo,"
    r = core.run(form(p, action=core.STOP, habit="No sugar"), TODAY)
    assert [row[0] for row in r.rows] == ["Read Quran", "Walk"]
    # a stopped habit starts again when it is marked done
    r = core.run(form(p, action=core.MARK, habit="Old habit"), TODAY)
    assert "Old habit" in [row[0] for row in r.rows]


def test_new_log_and_close_names(tmp_path):
    p = tmp_path / "new.csv"
    r = core.run(form(p, action=core.MARK, habit="Drink 8 glasses", grid="3"), TODAY)
    assert r.rows == [["Drink 8 glasses", "1 day", "1 day", "1/1 (100%)", 1, "16-Dec-2026", "\u00b7", "\u00b7",
                       "\u2713"]]
    with pytest.raises(InputError, match="Did you mean Drink 8 glasses"):
        core.run(form(p, action=core.MARK, habit="Drink 8 glass", date="15-12-2026"), TODAY)
    r = core.run(form(p, action=core.MARK, habit="Drink 8 glass", date="15-12-2026", new=True), TODAY)
    assert len(r.rows) == 2


def test_bad_input_is_refused(tmp_path):
    p = log(tmp_path)
    with pytest.raises(InputError, match="already marked done"):
        core.run(form(p, action=core.MARK, habit="walk"), TODAY)
    with pytest.raises(InputError, match="in the future"):
        core.run(form(p, action=core.MARK, habit="Walk", date="17-12-2026"), TODAY)
    with pytest.raises(InputError, match="nothing to undo"):
        core.run(form(p, action=core.UNMARK, habit="Walk", date="11-12-2026"), TODAY)
    with pytest.raises(InputError, match="Enter the habit"):
        core.run(form(p, action=core.MARK), TODAY)
    with pytest.raises(InputError, match="not a date"):
        core.run(form(p, action=core.MARK, habit="Walk", date="31-02-2026"), TODAY)
    with pytest.raises(InputError, match="Days in the grid"):
        core.run(form(p, grid="40"), TODAY)
    with pytest.raises(InputError, match="no habit log"):
        core.run(form(tmp_path / "none.csv"), TODAY)
    p.write_text("Date,Habit,Entry,Note\n16-12-2026,Walk,Done,\n16-12-2026,Walk,Done,\n", encoding="utf-8")
    with pytest.raises(InputError, match="Row 3 of the book"):
        core.run(form(p), TODAY)


def test_spec_matches_catalog():
    assert app.SPEC["name"] == "Habit Tracker (desktop)" and app.SPEC["tagline"] == "Daily habits with streaks"
