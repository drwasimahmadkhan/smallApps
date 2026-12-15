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
