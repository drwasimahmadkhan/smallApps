from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

NOW = datetime(2026, 12, 16, 17, 0)  # Wednesday; the week is Mon 14 to Sun 20 Dec

LOG = """Date,Time,Project,Entry,Minutes,Note
14-12-2026,09:00,Website,Start,,
14-12-2026,11:30,Website,Stop,,
14-12-2026,23:15,Bug fix,Start,,
15-12-2026,00:45,Bug fix,Stop,,
15-12-2026,,website,Logged,1:45,meeting
13-12-2026,,Website,Logged,120,last week
16-12-2026,14:00,Accounts,Start,,
"""


def form(path, **kw):
    v = {"book": str(path), "action": core.SHOW, "project": "", "hours": "", "date": "", "time": "", "note": "",
         "period": "This week", "from": "", "to": "", "group": "Project", "rate": ""}
    v.update(kw)
    return v


def log(tmp_path, body=LOG):
    p = tmp_path / "time.csv"
    p.write_text(body, encoding="utf-8")
    return p


def test_week_report_worked_by_hand(tmp_path):
    r = core.run(form(log(tmp_path), rate="1,500"), NOW)
    items = dict(r.items)
    # Website 2:30 + 1:45 = 4:15; Accounts running 14:00 -> 17:00 = 3:00; Bug fix 23:15 -> 00:45 = 1:30.
    # 13 Dec is a Sunday of the week before, so its 2 hours are left out.
    assert items["Total time"] == "8:45 (8.75 hours)"
    assert items["Timer running"] == "Accounts since 16-Dec-2026 14:00 (3:00 so far)"
    assert items["Days with work"] == "3"
    assert items["Amount at the rate"] == "Rs 13,125"            # 8.75 h x 1,500
    assert r.rows[0] == ["Website", 2, "4:15", "4.25", "48.6%", "Rs 6,375"]   # 255 / 525 = 48.57%
    assert [row[0] for row in r.rows] == ["Website", "Accounts", "Bug fix"]


def test_midnight_split_and_day_grouping(tmp_path):
    r = core.run(form(log(tmp_path), group="Day"), NOW)
    # 14 Dec: 2:30 + 0:45 before midnight; 15 Dec: 0:45 after midnight + 1:45 logged; 16 Dec: 3:00 so far.
    assert [row[:1] + row[2:3] for row in r.rows] == [["14-Dec-2026", "3:15"], ["15-Dec-2026", "2:30"],
                                                      ["16-Dec-2026", "3:00"]]
    r = core.run(form(log(tmp_path), period="From and To dates below", **{"from": "15-12-2026", "to": "15-12-2026"},
                      group="Day and project"), NOW)
    assert r.rows == [["15-Dec-2026", "Bug fix", 1, "0:45", "0.75", "30.0%"],
                      ["15-Dec-2026", "Website", 1, "1:45", "1.75", "70.0%"]]


def test_start_switch_stop_and_manual_entry(tmp_path):
    p = tmp_path / "new log.csv"
    core.run(form(p, action=core.BEGIN, project="Client A"), datetime(2026, 12, 16, 9, 5, 42))
    r = core.run(form(p, action=core.BEGIN, project="Client B", time="10:20"), datetime(2026, 12, 16, 11, 0))
    assert r.note.startswith("Stopped Client A (1:15). Started Client B at 10:20.")
    r = core.run(form(p, action=core.END), datetime(2026, 12, 16, 12, 50))
    assert r.note.startswith("Stopped Client B after 2:30.")
    r = core.run(form(p, action=core.LOG, project="client a", hours="1h 30m", period="Today"), NOW)
    assert dict(r.items)["Total time"] == "5:15 (5.25 hours)"
    assert [row[:3] for row in r.rows] == [["Client A", 2, "2:45"], ["Client B", 1, "2:30"]]
    assert p.read_text(encoding="utf-8-sig").splitlines() == [
        "Date,Time,Project,Entry,Minutes,Note", "16-Dec-2026,09:05,Client A,Start,,",
        "16-Dec-2026,10:20,Client A,Stop,,", "16-Dec-2026,10:20,Client B,Start,,",
        "16-Dec-2026,12:50,Client B,Stop,,", "16-Dec-2026,,client a,Logged,90,"]
    assert core.duration("1.5", "x") == 90 and core.duration("0:05", "x") == 5 and core.duration("45 min", "x") == 45


def test_bad_input_is_refused(tmp_path):
    p = log(tmp_path)
    with pytest.raises(InputError, match="already running"):
        core.run(form(p, action=core.BEGIN, project="accounts"), NOW)
    with pytest.raises(InputError, match="before the timer started"):
        core.run(form(p, action=core.END, time="13:00"), NOW)
    with pytest.raises(InputError, match="in the future"):
        core.run(form(p, action=core.END, time="18:00"), NOW)
    with pytest.raises(InputError, match="more than 24 hours"):
        core.run(form(p, action=core.LOG, project="X", hours="25"), NOW)
    with pytest.raises(InputError, match="valid number"):
        core.run(form(p, action=core.LOG, project="X", hours="abc"), NOW)
    with pytest.raises(InputError, match="Rate"):
        core.run(form(p, rate="-5"), NOW)
    with pytest.raises(InputError, match="From date is after"):
        core.run(form(p, period="From and To dates below", **{"from": "20-12-2026", "to": "1-12-2026"}), NOW)
    # a forgotten timer: more than a day later it must be stopped at a typed time
    with pytest.raises(InputError, match="more than 24 hours"):
        core.run(form(p, action=core.END), datetime(2026, 12, 18, 9, 0))
    r = core.run(form(p, action=core.END, date="16-12-2026", time="18:30"), datetime(2026, 12, 18, 9, 0))
    assert r.note.startswith("Stopped Accounts after 4:30.")
    with pytest.raises(InputError, match="No timer is running"):
        core.run(form(p, action=core.END), NOW)
    p.write_text("Date,Time,Project,Entry,Minutes,Note\n16-12-2026,10:00,A,Stop,,\n", encoding="utf-8")
    with pytest.raises(InputError, match="Row 2 of the book: a Stop with no timer"):
        core.run(form(p), NOW)


def test_spec_matches_catalog():
    assert app.SPEC["name"] == "Time Tracker (desktop)" and app.SPEC["tagline"] == "Track time per project"
