from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_nested_empty_and_junk(tmp_path):
    (tmp_path / "a" / "b" / "c").mkdir(parents=True)
    (tmp_path / "keep").mkdir()
    (tmp_path / "keep" / "file.txt").write_text("x")
    (tmp_path / "junk").mkdir()
    (tmp_path / "junk" / "Thumbs.db").write_text("x")
    found = {p.relative_to(tmp_path).as_posix() for p in core.find_empty(tmp_path)}
    assert found == {"a", "a/b", "a/b/c", "junk"}
    assert {p.name for p in core.find_empty(tmp_path, ignore_junk=False)} == {"a", "b", "c"}


def test_remove(tmp_path):
    (tmp_path / "a" / "b").mkdir(parents=True)
    (tmp_path / "x").mkdir()
    (tmp_path / "x" / "desktop.ini").write_text("x")
    r = app.compute({"folder": str(tmp_path), "junk": True, "remove": True})
    assert r.items[0] == ("Folders removed", "3")
    assert list(tmp_path.iterdir()) == []


def test_root_never_removed(tmp_path):
    assert core.find_empty(tmp_path) == []
