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


def _exif_image(path, tags_sub=None, tags_main=None):
    from PIL import Image

    ex = Image.Exif()
    for k, val in (tags_main or {}).items():
        ex[k] = val
    for k, val in (tags_sub or {}).items():
        ex.get_ifd(0x8769)[k] = val
    Image.new("RGB", (20, 20), (9, 9, 9)).save(path, exif=ex.tobytes())
    return path


def test_date_fields_in_order_and_clockless_cameras(tmp_path):
    # No DateTimeOriginal: the digitised date is used and named; a camera with no clock (0000:00:00) has no date.
    a = _exif_image(tmp_path / "a.jpg", {0x9004: "2022:01:02 03:04:05"})
    b = _exif_image(tmp_path / "b.jpg", {0x9003: "0000:00:00 00:00:00"}, {0x0132: "2021:06:07 08:09:10"})
    c = _exif_image(tmp_path / "c.jpg", {0x9003: "0000:00:00 00:00:00"})
    moves = {o.name: (n.name if n else None, why) for o, n, why in core.plan([a, b, c], "2024-05-06 07.08.09",
                                                                            core.NO_DATE[0])}
    assert moves["a.jpg"] == ("2022-01-02 03.04.05.jpg", "date digitised")
    assert moves["b.jpg"] == ("2021-06-07 08.09.10.jpg", "EXIF date (may be an edit date)")
    assert moves["c.jpg"] == (None, "no date taken")


def test_every_failure_is_reported_and_nothing_replaced(tmp_path):
    make_test_image(tmp_path / "IMG_1.jpg", exif_orientation=1, taken="2025:03:04 05:06:07")
    make_test_image(tmp_path / "IMG_2.jpg", exif_orientation=1, taken="2025:03:04 05:06:08")
    moves = core.plan(sorted(tmp_path.glob("*.jpg")), "2024-05-06 07.08.09", core.NO_DATE[0])
    (tmp_path / "2025-03-04 05.06.08.jpg").write_bytes(b"someone else's file")   # appears after the preview
    errors = {}
    assert core.apply(moves, tmp_path / "log.txt", errors) == (1, 1)
    assert errors == {tmp_path / "IMG_2.jpg": "2025-03-04 05.06.08.jpg already exists"}
    assert (tmp_path / "2025-03-04 05.06.08.jpg").read_bytes() == b"someone else's file"
    assert (tmp_path / "IMG_2.jpg").exists()
    assert (tmp_path / "log.txt").read_text(encoding="utf-8").count("\n") == 1   # only the real rename


def test_linked_folders_are_not_followed(tmp_path):
    import os

    outside = tmp_path / "outside"
    outside.mkdir()
    make_test_image(outside / "far.jpg", exif_orientation=1)
    inside = tmp_path / "photos"
    inside.mkdir()
    make_test_image(inside / "near.jpg", exif_orientation=1)
    try:
        os.symlink(outside, inside / "link", target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("cannot make a folder link here")
    r = app.compute(base(inside, recursive=True, apply=True))
    assert dict(r.items)["Photos renamed"] == "1"
    assert (outside / "far.jpg").exists()          # the photo behind the link was not touched
