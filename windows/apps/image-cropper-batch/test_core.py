from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def run(tmp_path, **kw):
    v = {"files": "", "folder": str(tmp_path), "recursive": False, "ratio": next(iter(core.RATIOS)),
         "custom": "16:9", "anchor": "Centre", "width": "0", "out": str(tmp_path / "out")}
    v.update(kw)
    return app.compute(v)


def test_crop_boxes_by_hand():
    # 4000×3000 to a square: keep the full height, cut (4000-3000)/2 = 500 from each side
    assert core.crop_box(4000, 3000, 1, 1) == (500, 0, 3500, 3000)
    # 1000×1000 to 16:9: height 1000×9/16 = 562.5 -> 563, spare 437, centre top = 218
    assert core.crop_box(1000, 1000, 16, 9) == (0, 218, 1000, 781)
    assert core.crop_box(1000, 1000, 16, 9, "Top or left") == (0, 0, 1000, 563)
    assert core.crop_box(1000, 1000, 16, 9, "Bottom or right") == (0, 437, 1000, 1000)
    # already the right shape: unchanged
    assert core.crop_box(1910, 1000, *core.parse_ratio("1.91:1")) == (0, 0, 1910, 1000)
    assert core.parse_ratio("4 x 5") == (4, 5)


def test_batch_crop_and_resize(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "wide.jpg", (400, 300))
    make_test_image(tmp_path / "tall.png", (300, 400))
    r = run(tmp_path, width="150")
    assert r.items[0] == ("Images cropped", "2 of 2") and r.items[1] == ("Ratio", "1:1")
    assert Image.open(tmp_path / "out" / "wide.jpg").size == (150, 150)
    assert Image.open(tmp_path / "out" / "tall.png").size == (150, 150)
    r = run(tmp_path, ratio="9:16 portrait (Stories, Reels, TikTok)", width="1080", out=str(tmp_path / "o2"))
    # 400×300 -> 9:16 keeps height 300, width 300×9/16 = 168.75 -> 169; too small to make 1080 wide
    assert Image.open(tmp_path / "o2" / "wide.jpg").size == (169, 300)
    assert "not enlarged" in r.rows[1][4]


def test_phone_photo_is_cropped_upright(tmp_path):
    from PIL import Image

    # stored 120×80 with "rotate 90°" in EXIF: it looks 80×120 (portrait) on screen
    make_test_image(tmp_path / "phone.jpg", (120, 80), exif_orientation=6)
    run(tmp_path, ratio="2:3 portrait (4×6 photo print)")
    out = Image.open(tmp_path / "out" / "phone.jpg")
    assert out.size == (80, 120)  # already 2:3 once upright
    assert out.getexif().get(0x0112) is None
    assert out.getexif().get(0x0110) == "TestCam"  # camera details kept


def test_bad_inputs(tmp_path):
    make_test_image(tmp_path / "a.jpg")
    (tmp_path / "broken.jpg").write_bytes(b"not an image")
    with pytest.raises(InputError, match="width:height"):
        run(tmp_path, ratio="Custom (type below)", custom="wide")
    with pytest.raises(InputError, match="too extreme"):
        run(tmp_path, ratio="Custom (type below)", custom="100:1")
    with pytest.raises(InputError, match="greater than 0"):
        run(tmp_path, ratio="Custom (type below)", custom="0:1")
    with pytest.raises(InputError, match="whole number"):
        run(tmp_path, width="10.5")
    with pytest.raises(InputError, match="Choose some images"):
        run(tmp_path, folder="")
    r = run(tmp_path)
    assert r.items[0] == ("Images cropped", "1 of 2") and "Skipped" in r.rows[1][1]


def test_16_bit_scan_is_not_white():
    import numpy as np
    from PIL import Image

    deep = Image.fromarray(np.array([[0, 32896, 65535, 65535]], dtype=np.uint16))
    out, _ = core.crop_image(deep, 1, 1, "Centre")
    assert out.mode == "L" and list(out.tobytes()) == [128]  # middle pixel of 4×1 -> 1×1 square, centre x = 1


def test_a_failed_save_skips_one_image_not_the_batch(tmp_path, monkeypatch):
    # save_image reports a failed save (disk full, a file appeared meanwhile) with InputError, not ValueError
    from smallapps_win.spec import fail

    make_test_image(tmp_path / "a.jpg")
    make_test_image(tmp_path / "b.jpg")
    real = app.save_image

    def flaky(img, path, *a, **k):
        if path.stem == "a":
            fail(f"Cannot write {path}: the disk is full. Free some space or choose another drive.")
        return real(img, path, *a, **k)

    monkeypatch.setattr(app, "save_image", flaky)
    r = run(tmp_path)
    assert r.items[0] == ("Images cropped", "1 of 2")
    assert r.rows[0][0] == "a.jpg" and "Skipped" in r.rows[0][1] and "disk is full" in r.rows[0][1]
    assert r.rows[1][1] == "b.jpg" and (tmp_path / "out" / "b.jpg").is_file()
