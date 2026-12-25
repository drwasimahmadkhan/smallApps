from datetime import datetime, timedelta
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

T0 = datetime(2026, 12, 18, 10, 0, 0)
CHROME, WORD = core.Sample("chrome.exe", "Inbox"), core.Sample("WINWORD.EXE", "Report.docx")


def at(m):
    return T0 + timedelta(seconds=m)


def test_time_goes_to_the_app_in_front_and_away_time_is_moved():
    tr = core.Tracker(*core.settings("5", "1"), titles=False)       # check every 5 s, away after 1 min
    tr.step(0, at(0), CHROME)
    tr.step(5, at(5), CHROME)
    for m in range(10, 100, 5):                                    # Word from 10 s; last key press at 40 s
        tr.step(m, at(m), WORD, idle_secs=max(0, m - 40))
    tr.step(100, at(100), WORD, idle_secs=60)                      # 60 s untouched: the last 60 s were away
    tr.step(105, at(105), WORD, idle_secs=65)
    tr.step(110, at(110), CHROME, idle_secs=0)
    tr.step(1000, at(1000), CHROME)                                 # 890 s gap: the PC slept
    tr.stop()
    assert tr.take_rows() == [["2026-12-18", "10:00:00", "10:00:10", "10", "chrome.exe", ""],
                              ["2026-12-18", "10:00:10", "10:00:40", "30", "WINWORD.EXE", ""],
                              ["2026-12-18", "10:00:40", "10:01:50", "70", core.AWAY, ""],
                              ["2026-12-18", "10:01:50", "10:01:55", "5", "chrome.exe", ""]]
    assert (tr.totals["chrome.exe"], tr.totals["WINWORD.EXE"], tr.totals[core.AWAY]) == (15, 30, 70)
    assert tr.not_counted == 885
    long = core.Tracker(5, 0, False)
    for m in range(0, 605, 5):
        long.step(m, at(m), WORD)
    long.stop()
    assert [r[1:4] for r in long.take_rows()] == [["10:00:00", "10:05:00", "300"], ["10:05:00", "10:10:00", "300"]]


def test_recording_window_writes_the_log(tmp_path):
    log = tmp_path / "usage.csv"
    shown = iter([CHROME, CHROME, core.Sample("=cmd.exe", "=HYPERLINK(\"x\")"), CHROME])
    view = core.make_view({"poll": "5", "idle": "0", "titles": True, "log": str(log)},
                          probe=lambda: next(shown), idle_probe=lambda: 0.0)
    assert view.render(Tick.at(at(0), mono=0)).sub == "Press Start recording"
    view.press("start", Tick.at(at(0), mono=0))
    view.render(Tick.at(at(3), mono=3))                             # not yet 5 s: no new look
    d = view.render(Tick.at(at(5), mono=5))
    assert (d.big, d.sub) == ("00:05", "Recording · now: chrome.exe")
    view.render(Tick.at(at(10), mono=10))
    view.press("pause", Tick.at(at(12), mono=12))
    lines = log.read_text(encoding="utf-8-sig").splitlines()
    assert lines == ["Date,Start,End,Seconds,App,Window title", "2026-12-18,10:00:00,10:00:10,10,chrome.exe,Inbox",
                     "2026-12-18,10:00:10,10:00:12,2,'=cmd.exe,\"'=HYPERLINK(\"\"x\"\")\""]
    assert [d["App"] for _, d in core.read_log(log, core.LOG_COLUMNS)] == ["chrome.exe", "=cmd.exe"]
    saved = view.state()
    assert saved == {"poll": 5, "idle": 0, "titles": True, "log": str(log)}
    again = core.make_view({"poll": "10", "idle": "5"})
    again.restore(saved, from_form=False)
    assert (again.tracker.poll, again.tracker.titles, again.log) == (5, True, log)


def test_summary_by_app_and_by_day(tmp_path):
    log = tmp_path / "usage.csv"
    log.write_text("Date,Start,End,Seconds,App,Window title\n"
                   "2026-12-16,09:00:00,10:00:00,3600,chrome.exe,\n2026-12-16,10:00:00,10:30:00,1800,WINWORD.EXE,\n"
                   f"2026-12-16,10:30:00,10:45:00,900,{core.AWAY},\n2026-12-17,09:00:00,09:45:00,2700,WINWORD.EXE,\n"
                   "2026-12-17,09:45:00,10:00:00,900,chrome.exe,\noops,1,2,3,x,\n2026-12-17,10:00:00,10:00:30,-5,chrome.exe,\n",
                   encoding="utf-8")
    r = core.summary({"log": str(log), "group": "By app"})
    assert r.rows == [["chrome.exe", "1 h 15 min", "50.0%", 2], ["WINWORD.EXE", "1 h 15 min", "50.0%", 2],
                      [core.AWAY, "15 min", "-", 1]]
    it = dict(r.items)
    assert (it["Active time"], it["Away"], it["Days"], it["Average active time per day"]) == \
        ("2 h 30 min", "15 min", "2 (16 Dec to 17 Dec 2026)", "1 h 15 min")
    assert "spreadsheet row 7, 8" in r.note
    by_day = core.summary({"log": str(log), "group": "By day"})
    assert by_day.rows == [["2026-12-16 Wed", "1 h 30 min", "chrome.exe (1 h 00 min)", "15 min"],
                           ["2026-12-17 Thu", "1 h 00 min", "WINWORD.EXE (45 min)", "0 min"]]
    one = core.summary({"log": str(log), "group": "By app and day", "from": "17-12-2026", "to": "2026-12-17"})
    assert one.rows == [["2026-12-17", "WINWORD.EXE", "45 min"], ["2026-12-17", "chrome.exe", "15 min"]]


def test_log_columns_moved_in_excel_stay_under_their_headings(tmp_path):
    log = tmp_path / "usage.csv"
    log.write_text("App,Seconds,Date,Start,End,Window title,My note\nchrome.exe,60,2026-12-18,09:00:00,09:01:00,,ok\n",
                   encoding="utf-8")
    core.append_log(log, core.LOG_COLUMNS, [["2026-12-18", "09:01:00", "09:02:00", "60", "WINWORD.EXE", ""]])
    assert log.read_text(encoding="utf-8").splitlines()[-1] == "WINWORD.EXE,60,2026-12-18,09:01:00,09:02:00,,"
    assert [d["Seconds"] for _, d in core.read_log(log, core.LOG_COLUMNS)] == ["60", "60"]


def test_bad_settings_and_files_are_refused(tmp_path):
    with pytest.raises(InputError, match="at least 1"):
        core.settings("0", "5")
    with pytest.raises(InputError, match="valid number for Away"):
        core.settings("5", "five")
    with pytest.raises(InputError, match="not a .csv file"):
        app.SPEC["live"]({"poll": "5", "idle": "5", "log": str(tmp_path / "usage.txt")})
    with pytest.raises(InputError, match="no usage log"):
        core.summary({"log": str(tmp_path / "none.csv"), "group": "By app"})
    with pytest.raises(InputError, match="before the From date"):
        core.summary({"log": str(tmp_path / "none.csv"), "group": "By app", "from": "2026-12-10", "to": "2026-12-01"})


def test_away_time_is_moved_even_when_the_row_was_already_closed():
    # Word in front from 10:00:00, last key press at 100 s, "away" after 5 minutes = at 400 s. Rows are closed every
    # 300 s, so the untouched time is spread over two rows: 100-300 s and 300-400 s. By hand: Word 100 s, away 300 s.
    tr = core.Tracker(*core.settings("5", "5"), titles=False)
    for m in range(0, 401, 5):
        tr.step(m, at(m), WORD, idle_secs=max(0, m - 100))
        if m == 350:
            assert tr.take_rows() == []      # not written yet: it may turn out to be away time
    tr.stop()
    assert tr.take_rows() == [["2026-12-18", "10:00:00", "10:01:40", "100", "WINWORD.EXE", ""],
                              ["2026-12-18", "10:01:40", "10:05:00", "200", core.AWAY, ""],
                              ["2026-12-18", "10:05:00", "10:06:40", "100", core.AWAY, ""]]
    assert (tr.totals["WINWORD.EXE"], tr.totals[core.AWAY]) == (100, 300)


def test_a_row_is_written_as_soon_as_the_pc_is_touched_again():
    tr = core.Tracker(*core.settings("5", "5"), titles=False)
    for m in range(0, 351, 5):
        tr.step(m, at(m), WORD, idle_secs=max(0, m - 100))   # untouched for 250 s: reading, not away
    tr.step(355, at(355), WORD, idle_secs=0)
    assert tr.take_rows() == [["2026-12-18", "10:00:00", "10:05:00", "300", "WINWORD.EXE", ""]]
    assert tr.totals[core.AWAY] == 0
