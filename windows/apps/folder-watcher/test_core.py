import csv
import os
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

T0 = datetime(2026, 12, 17, 9, 0, 0)


def clock(start=T0, step=10):
    t = [start - timedelta(seconds=step)]

    def now():
        t[0] += timedelta(seconds=step)
        return t[0]
    return now


def touch(p: Path, data: bytes, mtime: int):
    p.write_bytes(data)
    os.utime(p, ns=(mtime * 10**9, mtime * 10**9))


def read_log(p: Path):
    with open(p, newline="", encoding="utf-8-sig") as f:
        return list(csv.reader(f))


def test_first_check_notes_files_then_finds_changes(tmp_path):
    w = tmp_path / "watch"
    w.mkdir()
    touch(w / "a.txt", b"12345", 1_700_000_000)
    touch(w / "b.txt", b"xy", 1_700_000_000)
    log = tmp_path / "log.csv"
    first = core.run(w, log, True, [], 0, 10, clock(), lambda s: None)
    assert first.baseline.startswith("First check") and first.files_now == 2
    assert first.events[0].kind == core.STARTED and first.events[0].details == "2 files noted"
    touch(w / "a.txt", b"1234567890", 1_700_000_100)     # 5 -> 10 bytes
    (w / "b.txt").unlink()
    touch(w / "c.txt", b"new", 1_700_000_200)
    second = core.run(w, log, True, [], 0, 10, clock(T0 + timedelta(minutes=5)), lambda s: None)
    assert second.baseline == ""
    assert [(e.kind, e.file) for e in second.events] == [("Added", "c.txt"), ("Changed", "a.txt"), ("Removed", "b.txt")]
    assert second.events[1].details == "size 5 -> 10 bytes (+5)"
    rows = read_log(log)
    assert rows[0] == core.LOG_COLUMNS
    assert rows[2] == ["2026-12-17 09:05:00", "Added", "c.txt", "3", ""]
    assert len(rows) == 5                               # header, started, 3 changes


def test_rename_is_paired_and_watch_rounds_log_as_they_happen(tmp_path):
    w = tmp_path / "w"
    (w / "sub").mkdir(parents=True)
    touch(w / "report.docx", b"x" * 300, 1_700_000_000)
    log = tmp_path / "log.csv"
    core.run(w, log, True, [], 0, 10, clock(), lambda s: None)
    steps = []

    def sleep(seconds):                                  # the "user" works while the app waits
        steps.append(seconds)
        if len(steps) == 1:
            os.rename(w / "report.docx", w / "sub" / "report final.docx")
        if len(steps) == 2:
            touch(w / "photo.jpg", b"j" * 50, 1_700_000_500)

    out = core.run(w, log, True, [], 0.5, 10, clock(T0 + timedelta(hours=1)), sleep)
    assert steps == [10, 10, 10]                         # 30 seconds / every 10 = 3 checks after the first
    assert out.checks == 4
    sub = str(Path("sub") / "report final.docx")
    assert [(e.kind, e.file, e.details) for e in out.events] == [
        ("Renamed or moved", sub, "was report.docx"), ("Added", "photo.jpg", "")]
    assert [e.time for e in out.events] == ["2026-12-17 10:00:10", "2026-12-17 10:00:20"]
    assert len(read_log(log)) == 4                       # header, started, renamed, added


def test_ignored_names_log_file_and_links_are_skipped(tmp_path):
    w = tmp_path / "w"
    w.mkdir()
    log = w / "changes.csv"                              # the log may sit inside the watched folder
    core.run(w, log, True, core.patterns(core.DEFAULT_IGNORE), 0, 10, clock(), lambda s: None)
    (w / "~$budget.xlsx").write_text("lock")
    (w / "temp.TMP").write_text("t")
    (w / "kept.txt").write_text("k")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "far.txt").write_text("f")
    try:
        (w / "link").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pass
    out = core.run(w, log, True, core.patterns(core.DEFAULT_IGNORE), 0, 10, clock(), lambda s: None)
    assert [(e.kind, e.file) for e in out.events] == [("Added", "kept.txt")]
    assert out.files_now == 1


def test_changed_options_start_a_new_snapshot(tmp_path):
    w = tmp_path / "w"
    (w / "s").mkdir(parents=True)
    (w / "s" / "deep.txt").write_text("d")
    (w / "top.txt").write_text("t")
    log = tmp_path / "log.csv"
    core.run(w, log, True, [], 0, 10, clock(), lambda s: None)
    out = core.run(w, log, False, [], 0, 10, clock(), lambda s: None)   # subfolders untick: not "removed"
    assert out.baseline.startswith("The folder or the options changed")
    assert out.files_now == 1 and core.counts(out.events)[core.REMOVED] == 0


def test_app_result_lines(tmp_path):
    w = tmp_path / "w"
    w.mkdir()
    log = tmp_path / "log.csv"
    v = {"folder": str(w), "log": str(log), "recursive": True, "minutes": "0", "interval": "10", "ignore": ""}
    app.compute(v)
    (w / "one.txt").write_text("1")
    r = app.compute(v)
    assert r.items[0] == ("Changes found", "1") and r.items[1] == ("Added", "1")
    assert r.items[-1] == ("Files in the folder now", "1")


def test_bad_input_is_refused(tmp_path):
    w = tmp_path / "w"
    w.mkdir()
    base = {"folder": str(w), "log": str(tmp_path / "log.csv"), "recursive": True, "minutes": "0",
            "interval": "10", "ignore": ""}
    with pytest.raises(InputError, match="Choose the folder"):
        app.compute({**base, "folder": " "})
    with pytest.raises(InputError, match="not a .csv file"):
        app.compute({**base, "log": str(tmp_path / "log.xlsx")})
    with pytest.raises(InputError, match="valid number"):
        app.compute({**base, "minutes": "ten"})
    with pytest.raises(InputError, match="at least 2"):
        app.compute({**base, "interval": "1"})
    with pytest.raises(InputError, match="at most 720"):
        app.compute({**base, "minutes": "100000"})
    with pytest.raises(InputError, match="names only"):
        app.compute({**base, "ignore": "C:\\temp\\*.tmp"})
    other = tmp_path / "prices.csv"
    other.write_text("Item,Price\nTea,100\n")
    with pytest.raises(InputError, match="not a Folder Watcher log"):
        app.compute({**base, "log": str(other)})
    assert other.read_text() == "Item,Price\nTea,100\n"   # someone else's CSV is never written to
