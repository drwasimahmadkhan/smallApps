from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def make(tmp_path, *names):
    for n in names:
        (tmp_path / n).write_text(n)


def test_counter_and_template(tmp_path):
    make(tmp_path, "b.JPG", "a.jpg")
    rows = core.plan(tmp_path, "*", "holiday-{n:3}", 1, "", "", "keep", False)
    assert [(p.name, nn) for p, nn, _ in rows] == [("a.jpg", "holiday-001.jpg"), ("b.JPG", "holiday-002.JPG")]


def test_find_replace_regex_and_case(tmp_path):
    make(tmp_path, "IMG_001 copy.png")
    rows = core.plan(tmp_path, "*.png", "{name}", 1, r"\s*copy$", "", "lower", True)
    assert rows[0][1] == "img_001.png"


def test_conflicts_detected(tmp_path):
    make(tmp_path, "a.txt", "b.txt")
    rows = core.plan(tmp_path, "*", "same", 1, "", "", "keep", False)
    assert rows[1][2].startswith("same new name")
    with pytest.raises(InputError):
        core.apply(rows)


def test_invalid_characters(tmp_path):
    make(tmp_path, "a.txt")
    rows = core.plan(tmp_path, "*", "x?y", 1, "", "", "keep", False)
    assert "not allow" in rows[0][2]


def test_swap_and_undo(tmp_path):
    make(tmp_path, "1.txt", "2.txt")
    rows = [(tmp_path / "1.txt", "2.txt", ""), (tmp_path / "2.txt", "1.txt", "")]
    log = tmp_path / "log.csv"
    assert core.apply(rows, log) == 2
    assert (tmp_path / "1.txt").read_text() == "2.txt"
    core.undo(tmp_path, log)
    assert (tmp_path / "1.txt").read_text() == "1.txt"


def test_app_preview_then_rename_then_undo(tmp_path):
    make(tmp_path, "x.txt", "y.txt")
    base = {"folder": str(tmp_path), "pattern": "*.txt", "template": "doc-{n}", "start": "1", "find": "",
            "replace": "", "regex": False, "case": "keep"}
    r = app.compute({**base, "mode": "Preview"})
    assert r.items[0] == ("Files to rename", "2")
    assert (tmp_path / "x.txt").exists()
    app.compute({**base, "mode": "Rename files"})
    assert sorted(p.name for p in tmp_path.glob("*.txt")) == ["doc-1.txt", "doc-2.txt"]
    app.compute({**base, "mode": "Undo last rename"})
    assert sorted(p.name for p in tmp_path.glob("*.txt")) == ["x.txt", "y.txt"]


def test_pattern_list_skips_log_and_subfolders(tmp_path):
    make(tmp_path, "a.JPG", "b.png", "c.txt", "rename-log.csv")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "d.jpg").write_text("d")
    names = [p.name for p in core.list_files(tmp_path, "*.jpg; *.png")]
    assert names == ["a.JPG", "b.png"]  # case-insensitive, two patterns, no sub-folder files
    assert "rename-log.csv" not in [p.name for p in core.list_files(tmp_path, "*")]


def test_existing_file_and_reserved_names_flagged(tmp_path):
    make(tmp_path, "a.txt", "keep.txt")
    rows = core.plan(tmp_path, "a.txt", "keep", 1, "", "", "keep", False)
    assert rows[0][2] == "a file with this name already exists"
    rows = core.plan(tmp_path, "a.txt", "con", 1, "", "", "keep", False)
    assert "reserved" in rows[0][2]
    rows = core.plan(tmp_path, "a.txt", "x" * 300, 1, "", "", "keep", False)
    assert "longer than" in rows[0][2]


def test_counter_start_and_date_token(tmp_path):
    import os
    make(tmp_path, "scan.pdf")
    ts = 1700000000  # 2023-11-14 22:13:20 UTC; use the local date the app sees
    os.utime(tmp_path / "scan.pdf", (ts, ts))
    from datetime import datetime
    day = datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
    rows = core.plan(tmp_path, "*", "{date}_{n:2}_{name}.{ext}", 7, "", "", "upper", False)
    assert rows[0][1] == f"{day}_07_SCAN.PDF"


def test_bad_inputs_are_refused(tmp_path):
    base = {"folder": str(tmp_path), "pattern": "*", "template": "{name}", "start": "1", "find": "",
            "replace": "", "regex": False, "case": "keep", "mode": "Preview"}
    with pytest.raises(InputError, match="Choose a folder"):
        app.compute({**base, "folder": "  "})
    with pytest.raises(InputError, match="not found"):
        app.compute({**base, "folder": str(tmp_path / "nope")})
    make(tmp_path, "a.txt")
    with pytest.raises(InputError, match="at least 0"):
        app.compute({**base, "start": "-1"})
    with pytest.raises(InputError, match="regular expression"):
        app.compute({**base, "find": "(", "regex": True})
    with pytest.raises(InputError, match="No rename log"):
        app.compute({**base, "mode": "Undo last rename"})
