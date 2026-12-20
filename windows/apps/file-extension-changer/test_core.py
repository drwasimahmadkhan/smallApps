from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def make(folder: Path, *names):
    for n in names:
        p = folder / n
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(n)


def base(folder, **kw):
    return {"folder": str(folder), "from_ext": "jpeg", "to_ext": "jpg", "recursive": False, "action": "Preview", **kw}


def test_preview_changes_nothing(tmp_path):
    make(tmp_path, "a.jpeg", "b.JPEG", "c.png", "notes.jpeg.txt")
    r = app.compute(base(tmp_path))
    assert r.items[0] == ("Files to rename", "2")  # a.jpeg, b.JPEG; not c.png or notes.jpeg.txt
    assert [row[1:3] for row in r.rows] == [["a.jpeg", "a.jpg"], ["b.JPEG", "b.jpg"]]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a.jpeg", "b.JPEG", "c.png", "notes.jpeg.txt"]


def test_change_then_undo_keeps_contents(tmp_path):
    make(tmp_path, "a.jpeg", "b.JPEG", "sub/c.jpeg")
    r = app.compute(base(tmp_path, recursive=True, action="Change extensions"))
    assert r.items[0] == ("Files renamed", "3")
    assert (tmp_path / "a.jpg").read_text() == "a.jpeg"
    assert (tmp_path / "sub" / "c.jpg").read_text() == "sub/c.jpeg"
    assert (tmp_path / core.LOG).exists()
    r = app.compute(base(tmp_path, action="Undo last change"))
    assert r.items[0] == ("Files restored", "3")
    assert sorted(p.name for p in tmp_path.iterdir() if p.is_file()) == ["a.jpeg", "b.JPEG"]
    assert (tmp_path / "sub" / "c.jpeg").exists() and not (tmp_path / core.LOG).exists()


def test_case_only_change_and_conflicts_never_overwrite(tmp_path):
    make(tmp_path, "x.JPG", "y.jpeg", "y.jpg")
    rows = core.plan(tmp_path, "JPG, jpeg", "jpg", False)
    status = {p.name: prob for p, nn, prob in rows}
    assert status["x.JPG"] == ""                      # .JPG -> .jpg is a case-only change
    assert status["y.jpeg"] == "skipped: y.jpg already exists"
    assert status["y.jpg"] == "unchanged"
    n, failed = core.apply(tmp_path, rows)
    assert n == 1 and failed == []
    assert sorted(p.name for p in tmp_path.iterdir() if p.name != core.LOG) == ["x.jpg", "y.jpeg", "y.jpg"]
    assert (tmp_path / "y.jpg").read_text() == "y.jpg"  # the existing file was not touched


def test_two_files_wanting_the_same_name(tmp_path):
    make(tmp_path, "r.htm", "r.html")
    rows = core.plan(tmp_path, "htm html", "txt", False)
    assert [prob for _, _, prob in rows] == ["", "skipped: r.htm gets the same new name"]


def test_no_extension_and_double_extension(tmp_path):
    make(tmp_path, "README", ".gitignore", "backup.tar.gz")
    rows = core.plan(tmp_path, "none", "txt", False)
    assert [(p.name, nn) for p, nn, _ in rows] == [("README", "README.txt")]  # .gitignore left alone
    rows = core.plan(tmp_path, "tar.gz", "tgz", False)
    assert [(p.name, nn) for p, nn, _ in rows] == [("backup.tar.gz", "backup.tgz")]


def test_bad_inputs_are_refused(tmp_path):
    make(tmp_path, "a.jpeg")
    with pytest.raises(InputError, match="Choose a folder"):
        app.compute(base(""))
    with pytest.raises(InputError, match="Enter the extensions"):
        app.compute(base(tmp_path, from_ext="  "))
    with pytest.raises(InputError, match="not a valid extension"):
        app.compute(base(tmp_path, to_ext="j/pg"))
    with pytest.raises(InputError, match="new extension"):
        app.compute(base(tmp_path, to_ext=""))
    with pytest.raises(InputError, match="No files"):
        app.compute(base(tmp_path, from_ext="png"))
    with pytest.raises(InputError, match="No extension change log"):
        app.compute(base(tmp_path, action="Undo last change"))
