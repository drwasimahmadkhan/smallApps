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
    assert f"{tmp_path / 'IMG_1.jpg'};{tmp_path / '2024-05-06 07.08.09.jpg'}" in log
    assert app.compute(base(tmp_path)).items[0][1] == "0"


def test_modified_time_and_prefix(tmp_path):
    import os

    p = make_test_image(tmp_path / "x.png")
    os.utime(p, (1700000000, 1700000000))
    moves = core.plan([p], "2024-05-06", core.NO_DATE[1], "Trip ")
    import datetime as dt

    assert moves[0][1].name == "Trip " + dt.datetime.fromtimestamp(1700000000).strftime("%Y-%m-%d") + ".png"
    assert app.confirm({"apply": True}) and app.confirm({"apply": False}) is None


def test_prefix_gets_a_space_and_pattern_by_hand(tmp_path):
    make_test_image(tmp_path / "a.jpg", exif_orientation=1, taken="2023:12:31 23:59:58")
    r = app.compute(base(tmp_path, pattern="20240506_070809", prefix="Murree trip"))
    assert r.rows[0][1] == "Murree trip 20231231_235958.jpg"
    assert r.items == [("Photos to rename", "1"), ("Unchanged", "0"), ("Without a date taken", "0")]


def test_extension_case_only_change(tmp_path):
    make_test_image(tmp_path / "2024-05-06 07.08.09.JPG", exif_orientation=1)
    moves = core.plan([tmp_path / "2024-05-06 07.08.09.JPG"], "2024-05-06 07.08.09", core.NO_DATE[0])
    assert moves[0][1].name == "2024-05-06 07.08.09.jpg"  # not '... (2).jpg'
    assert core.apply(moves, tmp_path / "log.txt") == (1, 0)
    assert [p.name for p in tmp_path.glob("*.jpg")] == ["2024-05-06 07.08.09.jpg"]


def test_bad_prefix_and_no_images(tmp_path):
    make_test_image(tmp_path / "a.jpg")
    with pytest.raises(InputError, match="prefix cannot contain"):
        app.compute(base(tmp_path, prefix="trip/2024"))
    with pytest.raises(InputError, match="Choose some images"):
        app.compute(base(tmp_path, folder=""))
    with pytest.raises(InputError, match="pattern"):
        core.plan([tmp_path / "a.jpg"], "yyyy", core.NO_DATE[0])
