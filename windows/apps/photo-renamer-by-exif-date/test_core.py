from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def base(tmp_path, **kw):
    d = {"files": "", "folder": str(tmp_path), "recursive": False, "pattern": "2024-05-06 07.08.09", "prefix": "",
         "no_date": core.NO_DATE[0], "apply": False}
    d.update(kw)
    return d


def test_preview_then_apply(tmp_path):
    make_test_image(tmp_path / "IMG_1.jpg", exif_orientation=1)
    make_test_image(tmp_path / "IMG_2.jpg", exif_orientation=1)  # same second: gets (2)
    make_test_image(tmp_path / "plain.png")
    r = app.compute(base(tmp_path))
    assert dict(r.items)["Photos to rename"] == "2" and "Preview" in r.note
    assert (tmp_path / "IMG_1.jpg").exists()
    r = app.compute(base(tmp_path, apply=True))
    names = sorted(p.name for p in tmp_path.iterdir() if not p.name.startswith("rename log"))
    assert names == ["2024-05-06 07.08.09 (2).jpg", "2024-05-06 07.08.09.jpg", "plain.png"]
    log = next(tmp_path.glob("rename log*.txt")).read_text(encoding="utf-8")
    assert "IMG_1.jpg;2024-05-06 07.08.09.jpg" in log
    assert app.compute(base(tmp_path)).items[0][1] == "0"


def test_modified_time_and_prefix(tmp_path):
    import os

    p = make_test_image(tmp_path / "x.png")
    os.utime(p, (1700000000, 1700000000))
    moves = core.plan([p], "2024-05-06", core.NO_DATE[1], "Trip ")
    import datetime as dt

    assert moves[0][1].name == "Trip " + dt.datetime.fromtimestamp(1700000000).strftime("%Y-%m-%d") + ".png"
    assert app.confirm({"apply": True}) and app.confirm({"apply": False}) is None
