from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_categories():
    assert core.category(Path("a.JPG")) == "Images"
    assert core.category(Path("b.docx")) == "Documents"
    assert core.category(Path("c.unknownext")) == "Other"


def test_organize_with_name_clash(tmp_path):
    for n in ("photo.jpg", "notes.txt", "song.mp3", "weird.xyz"):
        (tmp_path / n).write_text(n)
    (tmp_path / "Images").mkdir()
    (tmp_path / "Images" / "photo.jpg").write_text("old")
    r = app.compute({"folder": str(tmp_path), "other": True, "apply": True})
    assert r.items[0] == ("Files moved", "4")
    assert (tmp_path / "Images" / "photo (1).jpg").read_text() == "photo.jpg"
    assert (tmp_path / "Images" / "photo.jpg").read_text() == "old"
    assert (tmp_path / "Other" / "weird.xyz").exists()


def test_preview_changes_nothing(tmp_path):
    (tmp_path / "a.pdf").write_text("x")
    app.compute({"folder": str(tmp_path), "other": False, "apply": False})
    assert (tmp_path / "a.pdf").exists()
