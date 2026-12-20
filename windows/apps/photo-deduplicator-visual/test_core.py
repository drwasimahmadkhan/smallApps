import csv
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def scene(seed=0, size=(400, 300)):
    from PIL import Image, ImageDraw

    img = Image.new("RGB", size, (30, 60, 90))
    d = ImageDraw.Draw(img)
    if seed == 0:   # a house-like picture
        d.rectangle([60, 120, 220, 280], fill=(220, 200, 160))
        d.polygon([(40, 120), (140, 40), (240, 120)], fill=(150, 40, 40))
        d.rectangle([250, 60, 380, 90], fill=(250, 250, 250))
        for x in range(0, 400, 20):
            d.line([(x, 290), (x + 10, 299)], fill=(0, 0, 0), width=2)
    else:           # something quite different
        d.ellipse([20, 20, 380, 280], fill=(240, 240, 40))
        d.rectangle([150, 0, 170, 300], fill=(10, 10, 10))
    return img


def base(folder, **kw):
    v = {"folder": str(folder), "recursive": True, "bits": "10", "window": "0", "action": core.ACTIONS[0], "target": ""}
    v.update(kw)
    return v


def test_laplacian_variance_by_hand():
    # one bright pixel (4) in a 4x4 of zeros: inner Laplacian values -16, 4, 4, 0 -> mean -2,
    # variance ((-14)^2 + 6^2 + 6^2 + 2^2) / 4 = 272 / 4 = 68
    a = [[0, 0, 0, 0], [0, 4, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]
    assert core.laplacian_variance(a) == 68
    assert core.laplacian_variance([[7] * 5] * 5) == 0     # a flat picture has no edges
    assert core.hamming(0b1011, 0b0001) == 2
    assert core.hamming(0, 2 ** 64 - 1) == 64


def test_sets_do_not_chain():
    # A=000000, B=000111 (3 bits from A), C=111111 (6 from A, 3 from B). Allowing 4 bits, B joins A's set;
    # C is compared with A (the set's first photo), not with B, so a slowly changing series is not chained.
    mk = lambda name, h, sharp: core.Photo(Path(name), h, sharp, 10, 10, 100, None)  # noqa: E731
    sets = core.group([mk("a.jpg", 0b000000, 5.0), mk("b.jpg", 0b000111, 9.0), mk("c.jpg", 0b111111, 1.0)], 4)
    assert [[p.path.name for p in s] for s in sets] == [["b.jpg", "a.jpg"]]    # sharpest (b) first


def test_plain_frames_need_similar_brightness(tmp_path):
    from PIL import Image

    Image.new("RGB", (80, 60), (0, 0, 0)).save(tmp_path / "black.png")      # e.g. a pocket shot
    Image.new("RGB", (80, 60), (255, 255, 255)).save(tmp_path / "white.png")
    assert app.compute(base(tmp_path)).items[0] == ("Sets of similar photos", "0")
    Image.new("RGB", (80, 60), (4, 4, 4)).save(tmp_path / "black 2.png")
    r = app.compute(base(tmp_path))
    assert r.items[0] == ("Sets of similar photos", "1") and r.items[1] == ("Other photos in those sets", "1")


def test_burst_set_keeps_the_sharpest(tmp_path):
    from PIL import ImageFilter

    s = scene()
    s.save(tmp_path / "IMG_1.jpg", quality=92)
    s.filter(ImageFilter.GaussianBlur(3)).save(tmp_path / "IMG_2.jpg", quality=92)  # a shaken shot
    s.resize((200, 150)).save(tmp_path / "small copy.png")
    scene(1).save(tmp_path / "other.jpg")
    r = app.compute(base(tmp_path))
    assert r.items[0] == ("Sets of similar photos", "1")
    assert r.items[1] == ("Other photos in those sets", "2")
    assert r.items[3] == ("Photos compared", "4 of 4")
    assert r.rows[0][1] == "keep (sharpest)" and r.rows[0][-1].endswith("IMG_1.jpg")
    assert r.rows[0][2] == "100%"
    blurred = next(row for row in r.rows if row[-1].endswith("IMG_2.jpg"))
    assert int(blurred[2].rstrip("%")) < 50                 # far softer than the kept photo
    small = next(row for row in r.rows if row[-1].endswith("small copy.png"))
    assert int(small[2].rstrip("%")) < 100                  # a smaller copy never wins only by having fewer pixels
    assert not any(row[-1].endswith("other.jpg") for row in r.rows)


def test_move_then_rescan(tmp_path):
    from PIL import ImageFilter

    s = scene()
    s.save(tmp_path / "a.jpg")
    s.filter(ImageFilter.GaussianBlur(2)).save(tmp_path / "b.jpg")
    r = app.compute(base(tmp_path, action=core.ACTIONS[1]))
    moved = tmp_path / "_similar photos"
    assert (tmp_path / "a.jpg").exists() and (moved / "b.jpg").exists()
    with open(moved / core.LOG, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    assert rows[1] == ["b.jpg", str(tmp_path / "b.jpg"), str(tmp_path / "a.jpg")]
    assert r.rows[1][1] == "moved"
    again = app.compute(base(tmp_path))                     # the moved photos are not compared again
    assert again.items[0] == ("Sets of similar photos", "0")


def test_time_window_separates_retakes_minutes_apart(tmp_path):
    make_test_image(tmp_path / "x1.jpg", size=(64, 48), taken="2024:05:06 07:08:09")
    make_test_image(tmp_path / "x2.jpg", size=(64, 48), taken="2024:05:06 07:09:30")   # 81 seconds later
    assert app.compute(base(tmp_path, window="10")).items[0] == ("Sets of similar photos", "0")
    r = app.compute(base(tmp_path, window="100"))
    assert r.items[0] == ("Sets of similar photos", "1")
    assert r.rows[0][4] == "2024-05-06 07:08:09"


def test_unreadable_files_are_listed_not_fatal(tmp_path):
    scene().save(tmp_path / "good.jpg")
    (tmp_path / "broken.jpg").write_bytes(b"not a picture")
    r = app.compute(base(tmp_path))
    assert r.items[3] == ("Photos compared", "1 of 2")
    assert r.rows[-1][1].startswith("skipped: not a readable image")


def test_bad_input_is_refused(tmp_path):
    scene().save(tmp_path / "a.jpg")
    with pytest.raises(InputError, match="valid number"):
        app.compute(base(tmp_path, bits="ten"))
    with pytest.raises(InputError, match="at most 24"):
        app.compute(base(tmp_path, bits="30"))
    with pytest.raises(InputError, match="at least 0"):
        app.compute(base(tmp_path, window="-5"))
    with pytest.raises(InputError, match="Folder not found"):
        app.compute(base(tmp_path / "missing"))
    with pytest.raises(InputError, match="what to do"):
        app.compute(base(tmp_path, action="Delete them"))
    with pytest.raises(ValueError):
        core.phash_bits([[0] * 8] * 8)
