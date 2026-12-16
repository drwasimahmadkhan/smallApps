from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
import os
from datetime import datetime


def touch(p, y, m, d):
    p.write_text(p.name)
    t = datetime(y, m, d, 12).timestamp()
    os.utime(p, (t, t))


def test_layouts():
    dt = datetime(2024, 3, 9)
    assert core.folder_for(dt, "Year / Month") == "2024/03-March"
    assert core.folder_for(dt, "Year-Month (one level)") == "2024-03"
    assert core.folder_for(dt, "Year") == "2024"


def test_move_by_modified_date(tmp_path):
    touch(tmp_path / "a.txt", 2023, 1, 5)
    touch(tmp_path / "b.txt", 2024, 12, 31)
    r = app.compute({"folder": str(tmp_path), "dest": "", "layout": "Year / Month", "exif": True,
                     "recursive": False, "copy": False, "apply": True})
    assert r.items[0] == ("Files moved", "2")
    assert (tmp_path / "2023" / "01-January" / "a.txt").exists()
    assert (tmp_path / "2024" / "12-December" / "b.txt").exists()


def test_exif_date_wins(tmp_path):
    PIL = pytest.importorskip("PIL.Image")
    img = PIL.new("RGB", (4, 4))
    exif = PIL.Exif()
    exif[306] = "2019:07:04 10:00:00"
    p = tmp_path / "photo.jpg"
    img.save(p, exif=exif)
    t = datetime(2021, 2, 3, 12).timestamp()
    os.utime(p, (t, t))
    assert core.file_date(p) == datetime(2019, 7, 4, 10, 0, 0)
    assert core.file_date(p, use_exif=False) == datetime(2021, 2, 3, 12)


def test_copy_keeps_original(tmp_path):
    touch(tmp_path / "a.txt", 2022, 6, 1)
    dest = tmp_path / "out"
    app.compute({"folder": str(tmp_path), "dest": str(dest), "layout": "Year", "exif": False,
                 "recursive": False, "copy": True, "apply": True})
    assert (tmp_path / "a.txt").exists() and (dest / "2022" / "a.txt").exists()


BASE = {"dest": "", "layout": "Year-Month (one level)", "exif": True, "recursive": False, "copy": False}


def test_preview_lists_dates_and_range(tmp_path):
    touch(tmp_path / "a.txt", 2020, 2, 29)
    touch(tmp_path / "b.txt", 2020, 3, 1)
    touch(tmp_path / "c.txt", 2021, 3, 31)
    (tmp_path / "movie.mp4.crdownload").write_text("partial")
    r = app.compute({**BASE, "folder": str(tmp_path), "apply": False})
    assert r.items == [("Files found", "3"), ("Folders to create", "3"), ("Dates from photo 'date taken'", "0"),
                       ("Date range", "2020-02-29 to 2021-03-31")]
    assert [row[3] for row in r.rows] == ["2020-02", "2020-03", "2021-03"]
    assert (tmp_path / "a.txt").exists()


def test_recursive_rerun_and_name_clash(tmp_path):
    (tmp_path / "sub").mkdir()
    touch(tmp_path / "a.txt", 2022, 5, 1)
    touch(tmp_path / "sub" / "a.txt", 2022, 5, 2)
    v = {**BASE, "folder": str(tmp_path), "recursive": True, "apply": True}
    r = app.compute(v)
    assert r.items[0] == ("Files moved", "2")
    assert sorted(p.name for p in (tmp_path / "2022-05").iterdir()) == ["a (2).txt", "a.txt"]
    r = app.compute(v)  # running again moves nothing: files are already in place
    assert r.items[0] == ("Files moved", "0")


def test_bad_inputs(tmp_path):
    with pytest.raises(InputError, match="Choose a folder"):
        app.compute({**BASE, "folder": "", "apply": False})
    with pytest.raises(InputError, match="not found"):
        app.compute({**BASE, "folder": str(tmp_path / "missing"), "apply": False})
    (tmp_path / "file.txt").write_text("x")
    with pytest.raises(InputError, match="is a file"):
        app.compute({**BASE, "folder": str(tmp_path), "dest": str(tmp_path / "file.txt"), "apply": False})
