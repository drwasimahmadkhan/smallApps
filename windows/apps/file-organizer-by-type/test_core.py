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
    assert (tmp_path / "Images" / "photo (2).jpg").read_text() == "photo.jpg"
    assert (tmp_path / "Images" / "photo.jpg").read_text() == "old"
    assert (tmp_path / "Other" / "weird.xyz").exists()


def test_preview_changes_nothing(tmp_path):
    (tmp_path / "a.pdf").write_text("x")
    app.compute({"folder": str(tmp_path), "other": False, "apply": False})
    assert (tmp_path / "a.pdf").exists()


def test_counts_skip_partial_downloads_and_other_off(tmp_path):
    for n in ("a.JPG", "b.png", "c.heic", "d.xlsx", "e.zip", "film.mkv.crdownload", "desktop.ini", "x.weird"):
        (tmp_path / n).write_text(n)
    r = app.compute({"folder": str(tmp_path), "other": False, "apply": False})
    assert r.items == [("Files to organize", "5"), ("Images", "3"), ("Spreadsheets", "1"), ("Archives", "1")]
    assert [row[0] for row in r.rows] == ["a.JPG", "b.png", "c.heic", "d.xlsx", "e.zip"]


def test_bad_folder(tmp_path):
    with pytest.raises(InputError, match="Choose a folder"):
        app.compute({"folder": "", "other": True, "apply": False})
    with pytest.raises(InputError, match="not found"):
        app.compute({"folder": str(tmp_path / "missing"), "other": True, "apply": False})


def test_category_folder_blocked_by_a_file(tmp_path):
    (tmp_path / "Images").write_text("I am a file, not a folder")
    (tmp_path / "p.jpg").write_text("p")
    (tmp_path / "n.txt").write_text("n")
    r = app.compute({"folder": str(tmp_path), "other": False, "apply": True})
    assert r.items[0] == ("Files moved", "1")
    assert (tmp_path / "p.jpg").exists() and (tmp_path / "Documents" / "n.txt").exists()
    assert "could not be moved" in r.note


def test_office_lock_files_links_and_unfinished_downloads_stay(tmp_path):
    import os

    for n in ("report.docx", "~$report.docx", "movie.mkv.opdownload", "song.mp3.!ut", "budget.xlsx"):
        (tmp_path / n).write_text(n)
    outside = tmp_path.parent / (tmp_path.name + "-outside.jpg")
    outside.write_text("not in this folder")
    linked = False
    try:
        os.symlink(outside, tmp_path / "linked.jpg")
        linked = True
    except (OSError, NotImplementedError):
        pass  # Windows without symlink rights: the rest of the test still runs
    r = app.compute({"folder": str(tmp_path), "other": True, "apply": True})
    assert r.items[0] == ("Files moved", "2")
    assert (tmp_path / "Documents" / "report.docx").exists() and (tmp_path / "Spreadsheets" / "budget.xlsx").exists()
    for n in ("~$report.docx", "movie.mkv.opdownload", "song.mp3.!ut"):
        assert (tmp_path / n).exists()
    if linked:
        assert (tmp_path / "linked.jpg").is_symlink() and not (tmp_path / "Images").exists()
    assert outside.read_text() == "not in this folder"
