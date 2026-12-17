from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

NOW = datetime(2026, 12, 16, 10, 0)  # a Wednesday


def form(path, **kw):
    v = {"book": str(path), "action": core.SHOW, "task": "", "due": "", "time": "", "repeat": core.ONCE,
         "remind": "1", "priority": "Normal", "note": ""}
    v.update(kw)
    return v


BOOK = """Date,Task,Entry,Due,Time,Repeat,Remind,Priority,Note
01-12-2026,Pay electricity bill,Added,14-12-2026,,Does not repeat,2,High,LESCO
05-12-2026,Call Ali,Added,16-12-2026,09:00,Does not repeat,0,Normal,
05-12-2026,Buy milk,Added,16-12-2026,18:00,Does not repeat,0,Low,
10-12-2026,Car service,Added,19-12-2026,,Does not repeat,3,Normal,
10-12-2026,Renew CNIC,Added,31-12-2026,,Does not repeat,7,Normal,
10-12-2026,Read a book,Added,,,Does not repeat,0,Low,
10-12-2026,Old task,Added,12-12-2026,,Does not repeat,0,Normal,
12-12-2026,Old task,Done,12-12-2026,,,,,
"""


def test_list_groups_worked_by_hand(tmp_path):
    p = tmp_path / "todo.csv"
    p.write_text(BOOK, encoding="utf-8")
    r = core.run(form(p), NOW)
    items = dict(r.items)
    # Bill due 14 Dec is 2 days late; Call Ali was due today at 09:00 and it is 10:00 now, so overdue too.
    assert items["Overdue"] == "2"
    assert items["Due today"] == "1"                 # Buy milk at 18:00
    # Car service due 19 Dec (3 days, remind 3 before) and CNIC due 31 Dec (15 days > 7) -> only car service.
    assert items["Reminders (due soon)"] == "1"
    assert items["Today"] == "4 tasks need you now"
    assert items["Open tasks"] == "6" and items["Done in the last 7 days"] == "1"
    assert [row[0] for row in r.rows] == ["Pay electricity bill", "Call Ali", "Buy milk", "Car service",
                                          "Renew CNIC", "Read a book"]
    assert [row[3] for row in r.rows[:5]] == ["Overdue by 2 days", "Overdue (was due at 09:00)", "Due today at 18:00",
                                              "Reminder: due in 3 days", "Due in 15 days"]


def test_add_done_move_remove_append_rows(tmp_path):
    p = tmp_path / "new list.csv"
    core.run(form(p, action=core.ADD, task="Submit report", due="tomorrow", time="5:30 pm", priority="High"), NOW)
    assert p.read_bytes().startswith(b"\xef\xbb\xbfDate,Task,Entry,Due,Time,Repeat,Remind,Priority,Note\r\n")
    r = core.run(form(p, action=core.MOVE, task="submit REPORT", due="20-12-2026"), NOW)
    assert r.rows[0][1] == "20-Dec-2026" and r.rows[0][3] == "Due in 4 days"
    assert r.rows[0][2] == "17:30"   # moving without a time keeps the old time
    r = core.run(form(p, action=core.MARK, task="Submit report"), NOW)
    assert r.rows == [] and dict(r.items)["Done in the last 7 days"] == "1"
    lines = p.read_text(encoding="utf-8-sig").splitlines()
    assert lines[1:] == ["16-Dec-2026,Submit report,Added,17-Dec-2026,17:30,Does not repeat,1,High,",
                         "16-Dec-2026,Submit report,Moved,20-Dec-2026,,,,,",
                         "16-Dec-2026,Submit report,Done,20-Dec-2026,,,,,"]
    # a task with no date is fine even though "Remind me" holds its default of 1
    r = core.run(form(p, action=core.ADD, task="Read Bang-e-Dra"), NOW)
    assert r.rows[-1][:4] == ["Read Bang-e-Dra", "", "", "No due date"]
    assert p.read_text(encoding="utf-8-sig").splitlines()[-1] == "16-Dec-2026,Read Bang-e-Dra,Added,,,Does not repeat,0,Normal,"
    core.run(form(p, action=core.REMOVE, task="Read Bang-e-Dra"), NOW)
    # the name is free again once the task is done
    core.run(form(p, action=core.ADD, task="Submit report", due="today"), NOW)
    r = core.run(form(p, action=core.REMOVE, task="Submit report"), NOW)
    assert dict(r.items)["Open tasks"] == "0"


def test_repeating_tasks_and_month_ends(tmp_path):
    p = tmp_path / "t.csv"
    # Monthly on the 31st: done on 31 Jan -> 28 Feb (2027 is not a leap year) -> 31 Mar, never drifting to the 28th.
    p.write_text("Date,Task,Entry,Due,Time,Repeat,Remind,Priority,Note\n"
                 "01-01-2027,Rent,Added,31-01-2027,,Monthly,0,High,\n"
                 "31-01-2027,Rent,Done,31-01-2027,,,,,\n", encoding="utf-8")
    t = core.load(p)["open"]["rent"]
    assert t["due"] == core.date(2027, 2, 28)
    with open(p, "a", encoding="utf-8") as f:
        f.write("28-02-2027,Rent,Done,28-02-2027,,,,,\n")
    assert core.load(p)["open"]["rent"]["due"] == core.date(2027, 3, 31)
    # A daily task left for 3 days and done on the 16th moves to the 17th, not to the 14th.
    q = tmp_path / "d.csv"
    core.run(form(q, action=core.ADD, task="Walk", due="today", repeat=core.DAILY), datetime(2026, 12, 13, 8, 0))
    r = core.run(form(q, action=core.MARK, task="walk"), NOW)
    assert r.rows[0][1] == "17-Dec-2026" and r.rows[0][4] == "Daily"
    assert r.note.startswith("Done: Walk. Next due 17-Dec-2026.")
    # Weekly done early (Wed for Fri): next is the Friday after.
    core.run(form(q, action=core.ADD, task="Jumma prep", due="18-12-2026", repeat=core.WEEKLY), NOW)
    core.run(form(q, action=core.MARK, task="Jumma prep"), NOW)
    assert core.load(q)["open"]["jumma prep"]["due"] == core.date(2026, 12, 25)


def test_bad_input_is_refused(tmp_path):
    p = tmp_path / "todo.csv"
    with pytest.raises(InputError, match="Enter the task"):
        core.run(form(p, action=core.ADD), NOW)
    with pytest.raises(InputError, match="already passed"):
        core.run(form(p, action=core.ADD, task="Old", due="01-12-2026"), NOW)
    with pytest.raises(InputError, match="not a time"):
        core.run(form(p, action=core.ADD, task="X", due="today", time="25:00"), NOW)
    with pytest.raises(InputError, match="needs a due date|Give a due date"):
        core.run(form(p, action=core.ADD, task="X", repeat=core.DAILY), NOW)
    with pytest.raises(InputError, match="valid number"):
        core.run(form(p, action=core.ADD, task="X", due="today", remind="two"), NOW)
    with pytest.raises(InputError, match="no task list"):
        core.run(form(p), NOW)
    core.run(form(p, action=core.ADD, task="Pay gas bill", due="today"), NOW)
    with pytest.raises(InputError, match="Did you mean Pay gas bill"):
        core.run(form(p, action=core.MARK, task="pay gas bil"), NOW)
    with pytest.raises(InputError, match="already on your list"):
        core.run(form(p, action=core.ADD, task="PAY GAS BILL", due="today"), NOW)
    with pytest.raises(InputError, match="formula"):
        core.run(form(p, action=core.ADD, task="=HYPERLINK(1)"), NOW)
    # a broken row in the file is named by its row number
    p.write_text("Date,Task,Entry,Due,Time,Repeat,Remind,Priority,Note\n16-12-2026,A,Done,,,,,,\n", encoding="utf-8")
    with pytest.raises(InputError, match="Row 2 of the book"):
        core.run(form(p), NOW)


def test_spec_matches_catalog():
    assert app.SPEC["name"] == "To-Do Desktop" and app.SPEC["tagline"] == "Simple tasks with reminders"
