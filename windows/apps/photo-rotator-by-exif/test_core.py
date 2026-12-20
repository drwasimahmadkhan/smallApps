from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_fix_only_sideways(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "side.jpg", (120, 80), exif_orientation=6)
    make_test_image(tmp_path / "ok.jpg", (120, 80))
    r = app.compute({"files": "", "folder": str(tmp_path), "recursive": False, "quality": "95", "out": ""})
    assert r.items[0][1] == "1 of 2"
    fixed = Image.open(tmp_path / "upright" / "side.jpg")
    assert fixed.size == (80, 120) and fixed.getexif().get(0x0112) == 1 and fixed.getexif().get(0x0110) == "TestCam"
    assert not (tmp_path / "upright" / "ok.jpg").exists()


def test_nothing_to_do(tmp_path):
    make_test_image(tmp_path / "ok.png")
    r = app.compute({"files": "", "folder": str(tmp_path), "recursive": False, "quality": "95", "out": ""})
    assert "already upright" in r.note and not (tmp_path / "upright").exists()
    assert r.items[1] == ("Already upright", "1")


def test_every_orientation_by_hand(tmp_path):
    """A 3x2 picture with a red top-left pixel; check where that pixel lands for each tag."""
    from PIL import Image

    expect = {  # tag: (new size, position of the red pixel)
        2: ((3, 2), (2, 0)), 3: ((3, 2), (2, 1)), 4: ((3, 2), (0, 1)), 5: ((2, 3), (0, 0)),
        6: ((2, 3), (1, 0)), 7: ((2, 3), (1, 2)), 8: ((2, 3), (0, 2)),
    }
    (tmp_path / "out").mkdir()
    for tag, (size, red) in expect.items():
        img = Image.new("RGB", (3, 2), "white")
        img.putpixel((0, 0), (255, 0, 0))
        ex = Image.Exif()
        ex[0x0112] = tag
        src = tmp_path / f"o{tag}.png"
        img.save(src, exif=ex.tobytes())
        assert core.orientation(src) == tag
        out = Image.open(core.fix(src, tmp_path / "out", 95)).convert("RGB")
        assert out.size == size and out.getpixel(red) == (255, 0, 0), tag


def test_odd_tags_and_bad_inputs(tmp_path):
    from PIL import Image

    ex = Image.Exif()
    ex[0x0112] = 9  # not a valid orientation
    Image.new("RGB", (4, 4)).save(tmp_path / "odd.png", exif=ex.tobytes())
    assert core.orientation(tmp_path / "odd.png") == 1
    (tmp_path / "bad.jpg").write_bytes(b"x")
    with pytest.raises(ValueError):
        core.orientation(tmp_path / "bad.jpg")
    base = {"files": "", "folder": str(tmp_path), "recursive": False, "quality": "95", "out": ""}
    with pytest.raises(InputError, match="at least 50"):
        app.compute({**base, "quality": "10"})
    (tmp_path / "f.txt").write_text("x")
    with pytest.raises(InputError, match="is a file"):
        app.compute({**base, "out": str(tmp_path / "f.txt")})


def test_rerun_with_subfolders_and_unreadable_files(tmp_path):
    from PIL import Image

    for d in ("day1", "day2"):
        (tmp_path / d).mkdir()
        make_test_image(tmp_path / d / "IMG_1.jpg", (120, 80), exif_orientation=8)
    base = {"files": "", "folder": str(tmp_path), "recursive": True, "quality": "95", "out": ""}
    r = app.compute(base)
    assert r.items[0] == ("Photos fixed", "2 of 2")
    assert [row[0] for row in r.rows] == [str(Path("day1") / "IMG_1.jpg"), str(Path("day2") / "IMG_1.jpg")]
    assert [row[2] for row in r.rows] == ["IMG_1.jpg", "IMG_1 (2).jpg"]  # same names never overwrite
    assert Image.open(tmp_path / "upright" / "IMG_1 (2).jpg").size == (80, 120)
    again = app.compute(base)  # the copies in "upright" are not picked up as more photos
    assert again.items[0] == ("Photos fixed", "2 of 2") and (tmp_path / "upright (2)").is_dir()

    junk = tmp_path / "junk"
    junk.mkdir()
    (junk / "broken.jpg").write_bytes(b"not a picture")
    r = app.compute({**base, "folder": str(junk), "recursive": False})
    assert r.items[2] == ("Could not be read", "1")
    assert "could be read as a picture" in r.note and "already upright" not in r.note
    assert r.rows[0][1].startswith("Skipped")


def test_a_failed_save_skips_one_photo_not_the_batch(tmp_path, monkeypatch):
    # save_image reports a failed save with InputError (not ValueError); the other photos are still fixed
    from smallapps_win.spec import fail

    make_test_image(tmp_path / "a.jpg", (120, 80), exif_orientation=6)
    make_test_image(tmp_path / "b.jpg", (120, 80), exif_orientation=8)
    real = core.save_image

    def flaky(img, path, *a, **k):
        if path.stem == "a":
            fail(f"Cannot write {path}: the disk is full. Free some space or choose another drive.")
        return real(img, path, *a, **k)

    monkeypatch.setattr(core, "save_image", flaky)
    r = app.compute({"files": "", "folder": str(tmp_path), "recursive": False, "quality": "95", "out": ""})
    assert r.items[0] == ("Photos fixed", "1 of 2") and r.items[3] == ("Could not be saved", "1")
    assert r.rows[0][0] == "a.jpg" and "Not saved" in r.rows[0][1] and "disk is full" in r.rows[0][1]
    assert r.rows[1] == ["b.jpg", "turned 90° left", "b.jpg"] and (tmp_path / "upright" / "b.jpg").is_file()
    assert r.note.startswith("1 fixed copy could not be saved")
