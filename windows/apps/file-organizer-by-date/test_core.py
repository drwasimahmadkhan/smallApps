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
    assert core.file_date(p).year == 2019
    assert core.file_date(p, use_exif=False).year == datetime.now().year


def test_copy_keeps_original(tmp_path):
    touch(tmp_path / "a.txt", 2022, 6, 1)
    dest = tmp_path / "out"
    app.compute({"folder": str(tmp_path), "dest": str(dest), "layout": "Year", "exif": False,
                 "recursive": False, "copy": True, "apply": True})
    assert (tmp_path / "a.txt").exists() and (dest / "2022" / "a.txt").exists()
