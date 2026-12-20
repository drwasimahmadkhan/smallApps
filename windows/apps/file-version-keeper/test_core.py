from datetime import datetime, timedelta
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

T = datetime(2026, 12, 17, 14, 5, 9)


def v(file, **kw):
    d = {"file": str(file), "action": core.SAVE, "folder": "", "keep": "0", "prune": False, "which": "1",
         "in_place": False}
    d.update(kw)
    return d


def test_save_only_when_changed(tmp_path):
    f = tmp_path / "Budget.xlsx"
    f.write_bytes(b"v1")
    r = app.compute(v(f), T)
    vdir = tmp_path / "Budget.xlsx versions"
    assert [p.name for p in vdir.iterdir()] == ["Budget 2026-12-17 14-05-09.xlsx"]
    assert r.note == "Saved Budget 2026-12-17 14-05-09.xlsx."
    r = app.compute(v(f), T + timedelta(minutes=1))               # nothing changed: no second copy
    assert r.items[0] == ("Versions kept", "1")
    assert r.note.startswith("The file has not changed since the newest version")
    f.write_bytes(b"version two")
    r = app.compute(v(f), T + timedelta(hours=2))
    assert r.items[0] == ("Versions kept", "2")
    assert r.items[1] == ("Newest version", "2026-12-17 16:05:09")
    assert r.rows[0] == [1, "2026-12-17 16:05:09", "11 B", "yes", "Budget 2026-12-17 16-05-09.xlsx"]
    assert r.rows[1][3] == ""                                     # the old version differs from the file now


def test_two_saves_in_one_second_both_kept_in_order(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("one")
    app.compute(v(f), T)
    f.write_text("two")
    r = app.compute(v(f), T)
    assert [row[4] for row in r.rows] == ["a 2026-12-17 14-05-09 (2).txt", "a 2026-12-17 14-05-09.txt"]


def test_delete_only_older_versions_this_app_made(tmp_path):
    f = tmp_path / "plan.docx"
    vdir = tmp_path / "plan.docx versions"
    for i in range(3):
        f.write_text(f"draft {i}")
        app.compute(v(f), T + timedelta(days=i))
    (vdir / "my notes.txt").write_text("keep me")
    (vdir / "plan final.docx").write_text("not a version name")
    r = app.compute(v(f, action=core.LIST, keep="2"))
    assert r.items[0] == ("Versions kept", "3") and "1 version(s) are older" in r.note   # listing deletes nothing
    f.write_text("draft 3")
    r = app.compute(v(f, keep="2", prune=True), T + timedelta(days=5))
    assert r.items[0] == ("Versions kept", "2")
    assert sorted(p.name for p in vdir.iterdir()) == ["my notes.txt", "plan 2026-12-19 14-05-09.docx",
                                                      "plan 2026-12-22 14-05-09.docx", "plan final.docx"]


def test_restore_as_copy_and_in_place(tmp_path):
    f = tmp_path / "notes.txt"
    f.write_text("monday")
    app.compute(v(f), T)
    f.write_text("tuesday")
    app.compute(v(f), T + timedelta(days=1))
    f.write_text("wednesday (not saved yet)")
    r = app.compute(v(f, action=core.RESTORE, which="2"), T + timedelta(days=2))
    copy = tmp_path / "notes (restored 2026-12-17 14-05-09).txt"
    assert copy.read_text() == "monday" and f.read_text() == "wednesday (not saved yet)"
    r = app.compute(v(f, action=core.RESTORE, which="2", in_place=True), T + timedelta(days=2))
    assert f.read_text() == "monday"
    assert r.items[0] == ("Versions kept", "3")                  # Wednesday's text was kept first
    newest = tmp_path / "notes.txt versions" / "notes 2026-12-19 14-05-09.txt"
    assert newest.read_text() == "wednesday (not saved yet)"
    assert "first saved as notes 2026-12-19 14-05-09.txt" in r.note


def test_bad_input_is_refused(tmp_path):
    f = tmp_path / "x.txt"
    f.write_text("x")
    with pytest.raises(InputError, match="Choose the file"):
        app.compute(v(" "))
    with pytest.raises(InputError, match="File not found"):
        app.compute(v(tmp_path / "missing.txt"))
    with pytest.raises(InputError, match="no versions of this file yet"):
        app.compute(v(f, action=core.RESTORE))
    app.compute(v(f), T)
    with pytest.raises(InputError, match="only 1 versions"):
        app.compute(v(f, action=core.RESTORE, which="9"))
    with pytest.raises(InputError, match="valid number"):
        app.compute(v(f, action=core.RESTORE, which="latest one"))
    with pytest.raises(InputError, match="at least 0"):
        app.compute(v(f, keep="-1"))
    with pytest.raises(InputError, match="separate folder"):
        app.compute(v(f, folder=str(tmp_path)))
    with pytest.raises(InputError, match="what to do"):
        app.compute(v(f, action="Erase"))
