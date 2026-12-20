from datetime import datetime, timedelta
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

BASE = datetime(2026, 12, 18, 9, 0)
STD = core.settings("25", "5", "15", "4")


def tick(sec):
    return Tick.at(BASE + timedelta(seconds=sec), mono=sec)


def test_session_plan_worked_by_hand():
    # 25 min focus, 5 min breaks, a 15 min break after every 4th focus; 5 pomodoros from 09:00
    r = core.plan("09:00", "5", *STD, BASE)
    assert [row[1:4] for row in r.rows] == [
        ["09:00", "09:25", "Focus"], ["09:25", "09:30", "Short break"], ["09:30", "09:55", "Focus"],
        ["09:55", "10:00", "Short break"], ["10:00", "10:25", "Focus"], ["10:25", "10:30", "Short break"],
        ["10:30", "10:55", "Focus"], ["10:55", "11:10", "Long break"], ["11:10", "11:35", "Focus"]]
    it = dict(r.items)
    assert it["Finish at"] == "11:35"
    assert it["Pomodoros"] == "5 (2 h 5 min of focus)"
    assert it["Breaks"] == "30 min (4 breaks)"
    assert it["Whole session"] == "2 h 35 min"
    night = core.plan("11:00 pm", "2", *core.settings("50", "10", "0", "0"), BASE)
    assert night.rows[1][1:3] == ["23:50", "00:00 (+1 day)"]
    assert dict(night.items)["Finish at"] == "00:50 (next day)"


def test_live_timer_counts_logs_and_waits(tmp_path):
    log = tmp_path / "pomodoros.csv"
    view = core.make_view({"focus": "25", "short": "5", "long": "15", "every": "4", "task": "Report",
                           "log": str(log), "auto_breaks": True, "auto_focus": False})
    d = view.render(tick(0))
    assert (d.big, d.sub) == ("25:00", "Focus 1 of 4 - press Start")
    view.press("start", tick(0))
    assert view.render(tick(60)).big == "24:00"
    assert view.render(tick(1441)).tone == "warn"              # the last minute of a focus block
    d = view.render(tick(1500))                                 # 25 min later: focus done, the break starts itself
    assert (d.big, d.tone, d.chime) == ("05:00", "done", True)
    assert d.lines[0] == "Pomodoros done: 1  ·  task: Report"
    assert log.read_text(encoding="utf-8-sig").splitlines() == ["Date,Start,End,Minutes,Task",
                                                                 "2026-12-18,09:00,09:25,25,Report"]
    d = view.render(tick(1800.5))                               # break over: the next focus waits for Start
    assert (d.big, d.sub, d.chime) == ("25:00", "Focus 2 of 4 - press Start", True)
    view.press("start", tick(2000))
    d = view.render(tick(2000 + 1500 + 300))                    # found finished 5 min late (PC asleep)
    assert d.lines[0].startswith("Pomodoros done: 1") and "not counted" in d.lines[-1]
    assert d.sub == "Short break: stand up, rest your eyes - press Start"
    assert len(log.read_text(encoding="utf-8-sig").splitlines()) == 2
    assert view.press("skip", tick(4000)) == "Break skipped."


def test_log_summary_by_day_and_task(tmp_path):
    log = tmp_path / "log.csv"
    log.write_text("Date,Start,End,Minutes,Task\n2026-12-16,09:00,09:25,25,Report\n2026-12-16,09:30,09:55,25,Email\n"
                   "2026-12-17,10:00,10:25,25,Report\n2026-12-17,10:30,11:20,50,Report\nbad,x,y,25,Report\n"
                   "2026-12-18,09:00,09:25,abc,Report\n", encoding="utf-8")
    r = core.summary(str(log), "", "", core.SHOW[1])
    assert r.rows == [["2026-12-16 Wed", 2, "50", "50 min"], ["2026-12-17 Thu", 2, "75", "1 h 15 min"]]
    it = dict(r.items)
    assert (it["Pomodoros"], it["Focus time"], it["Average per day"], it["Best day"]) == \
        ("4", "2 h 5 min", "2.0", "2026-12-17 (2)")
    assert "row 6, 7" in r.note
    by_task = core.summary(str(log), "", "", core.SHOW[2])
    assert by_task.rows == [["Report", 3, "100", "1 h 40 min"], ["Email", 1, "25", "25 min"]]
    assert dict(core.summary(str(log), "17-12-2026", "", core.SHOW[1]).items)["Pomodoros"] == "2"


def test_log_keeps_formula_like_task_names_safe(tmp_path):
    log = tmp_path / "log.csv"
    core.append_log(log, core.LOG_COLUMNS, [["2026-12-18", "09:00", "09:25", "25", "=SUM(A1)"]])
    core.append_log(log, core.LOG_COLUMNS, [["2026-12-18", "09:30", "09:55", "25", "Urdu: سبق"]])
    assert "'=SUM(A1)" in log.read_text(encoding="utf-8-sig")
    assert [d["Task"] for _, d in core.read_log(log, core.LOG_COLUMNS)] == ["=SUM(A1)", "Urdu: سبق"]
    other = tmp_path / "other.csv"
    other.write_text("Name,Phone\nAli,0300\n", encoding="utf-8")
    with pytest.raises(InputError, match="no \"Date\" column"):
        core.append_log(other, core.LOG_COLUMNS, [["2026-12-18", "09:00", "09:25", "25", "x"]])
    assert other.read_text(encoding="utf-8") == "Name,Phone\nAli,0300\n"


def test_bad_input_is_refused():
    with pytest.raises(InputError, match="valid number for Focus minutes"):
        core.settings("twenty", "5", "15", "4")
    with pytest.raises(InputError, match="long break's minutes"):
        core.settings("25", "5", "0", "4")
    with pytest.raises(InputError, match="at least as long"):
        core.settings("25", "10", "5", "4")
    with pytest.raises(InputError, match="at least 1"):
        core.plan("09:00", "0", *STD, BASE)
    with pytest.raises(InputError, match="Excel file"):
        app.SPEC["live"]({"focus": "25", "short": "5", "long": "15", "every": "4", "log": "C:/x/log.xlsx"})
    with pytest.raises(InputError, match="before the From date"):
        core.run({"focus": "25", "short": "5", "long": "15", "every": "4", "show": core.SHOW[1],
                  "log": __file__.replace("test_core.py", "nothere.csv"), "from": "2026-12-10", "to": "2026-12-01"}, BASE)
