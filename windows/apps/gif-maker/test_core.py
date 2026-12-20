from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

RED, GREEN, BLUE = (255, 0, 0), (0, 255, 0), (0, 0, 255)


def frames_of(path):
    from PIL import Image

    im = Image.open(path)
    out = []
    for i in range(im.n_frames):
        im.seek(i)
        out.append((im.convert("RGB").getpixel((im.width // 2, im.height // 2)), im.info.get("duration")))
    return im, out


def run(tmp_path, **kw):
    v = {"files": "", "folder": str(tmp_path / "f"), "order": core.ORDERS[0], "delay": "250", "plays": "0",
         "width": "0", "bounce": False, "out": str(tmp_path / "anim.gif")}
    v.update(kw)
    return app.compute(v)


def make_frames(tmp_path):
    (tmp_path / "f").mkdir()
    make_test_image(tmp_path / "f" / "frame10.png", (60, 40), BLUE)
    make_test_image(tmp_path / "f" / "frame2.png", (60, 40), GREEN)
    make_test_image(tmp_path / "f" / "frame1.png", (60, 40), RED)


def test_natural_order_and_timing(tmp_path):
    make_frames(tmp_path)
    r = run(tmp_path)
    im, frames = frames_of(tmp_path / "anim.gif")
    assert [c for c, _ in frames] == [RED, GREEN, BLUE]  # frame1, frame2, frame10 - not 1, 10, 2
    assert [d for _, d in frames] == [250, 250, 250]
    assert im.info["loop"] == 0 and im.size == (60, 40)
    assert dict(r.items)["One play lasts"] == "0.75 s (4 frames per second)"


def test_plays_bounce_and_width(tmp_path):
    make_frames(tmp_path)
    run(tmp_path, plays="1")
    im, _ = frames_of(tmp_path / "anim.gif")
    assert "loop" not in im.info  # no loop block: plays once
    run(tmp_path, plays="3", bounce=True, width="30", delay="104", out=str(tmp_path / "b.gif"))
    im, frames = frames_of(tmp_path / "b.gif")
    assert im.info["loop"] == 2  # 3 plays = first play + 2 repeats
    assert [c for c, _ in frames] == [RED, GREEN, BLUE, GREEN]  # forwards then back
    assert frames[0][1] == 100  # 104 ms rounded to GIF's 10 ms steps
    assert im.size == (30, 20)


def test_odd_sized_frame_is_letterboxed(tmp_path):
    make_frames(tmp_path)
    make_test_image(tmp_path / "f" / "frame11.png", (40, 40), RED)
    run(tmp_path)
    from PIL import Image

    im = Image.open(tmp_path / "anim.gif")
    im.seek(3)
    rgb = im.convert("RGB")
    assert rgb.getpixel((30, 20)) == RED and rgb.getpixel((3, 20)) == (255, 255, 255)  # 40×40 fitted into 60×40


def test_bad_inputs(tmp_path):
    make_frames(tmp_path)
    (tmp_path / "f" / "frame3.png").write_bytes(b"broken")
    with pytest.raises(InputError, match="at least 20"):
        run(tmp_path, delay="10")
    with pytest.raises(InputError, match="valid number"):
        run(tmp_path, delay="fast")
    with pytest.raises(InputError, match="at most 100"):
        run(tmp_path, plays="500")
    with pytest.raises(InputError, match="at least 2 images"):
        run(tmp_path, folder="", files=str(tmp_path / "f" / "frame1.png"))
    r = run(tmp_path)
    assert r.items[1] == ("Frames", "3") and ["frame3.png", "used"] not in r.rows
    assert any(row[0] == "frame3.png" and row[1].startswith("Skipped") for row in r.rows)
    r = run(tmp_path, out="")  # the GIF saved in the folder is not taken as a frame next time
    r = run(tmp_path, out="")
    assert r.items[0][1].endswith("animation (2).gif") and r.items[1] == ("Frames", "3")
    assert any(row[0] == "animation.gif" and "already an animation" in row[1] for row in r.rows)
