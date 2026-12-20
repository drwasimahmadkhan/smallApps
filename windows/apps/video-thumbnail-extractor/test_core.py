from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

FPS, W, H = 10, 64, 48
COLOURS = [(0, 0, 0), (255, 0, 0), (0, 255, 0), (0, 0, 255)]  # RGB for seconds 0, 1, 2, 3


def make_video(path: Path) -> Path:
    """4-second clip: black, then red, green and blue for one second each."""
    import cv2
    import numpy as np

    vw = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), FPS, (W, H))
    for sec, (r, g, b) in enumerate(COLOURS):
        for _ in range(FPS):
            vw.write(np.full((H, W, 3), (b, g, r), np.uint8))
    vw.release()
    return path


def colour(img):
    r, g, b = img.convert("RGB").getpixel((img.width // 2, img.height // 2))
    return min(range(4), key=lambda i: sum(abs(x - y) for x, y in zip((r, g, b), COLOURS[i])))


def run(tmp_path, **kw):
    v = {"files": "", "folder": str(tmp_path / "v"), "recursive": False, "when": "1.5", "skip_dark": False,
         "width": "0", "format": "PNG", "out": str(tmp_path / "out")}
    v.update(kw)
    return app.compute(v)


def test_times_by_hand():
    assert core.parse_when("1:30") == ("seconds", 90)
    assert core.parse_when("0:01:30.5") == ("seconds", 90.5)
    assert core.parse_when("10%") == ("percent", 10)
    # 40 frames at 10 fps: 1.5 s -> frame 15, 50% -> frame 20, 9 s is past the end -> last frame 39
    assert core.target_frame("seconds", 1.5, 10, 40) == (15, False)
    assert core.target_frame("percent", 50, 10, 40) == (20, False)
    assert core.target_frame("seconds", 9, 10, 40) == (39, True)
    assert core.clock(90.5) == "1:30.5" and core.clock(3725) == "1:02:05.0"


def test_frames_from_videos(tmp_path):
    from PIL import Image

    (tmp_path / "v").mkdir()
    make_video(tmp_path / "v" / "clip.avi")
    r = run(tmp_path)
    assert r.items[0] == ("Thumbnails saved", "1 of 1")
    assert colour(Image.open(tmp_path / "out" / "clip.png")) == 1  # 1.5 s is in the red second
    assert r.rows[0][2] == "0:01.5"
    run(tmp_path, when="50%", out=str(tmp_path / "half"), width="32", format="JPG")
    half = Image.open(tmp_path / "half" / "clip.jpg")
    assert colour(half) == 2 and half.size == (32, 24)  # 50% of 4 s = 2 s: green; scaled to 32 px wide


def test_dark_start_and_past_end(tmp_path):
    from PIL import Image

    (tmp_path / "v").mkdir()
    make_video(tmp_path / "v" / "clip.avi")
    r = run(tmp_path, when="0", skip_dark=True)
    assert colour(Image.open(tmp_path / "out" / "clip.png")) == 1  # black opening skipped
    assert "skipped a dark frame" in r.rows[0][4]
    r = run(tmp_path, when="0:09", out=str(tmp_path / "end"))
    assert colour(Image.open(tmp_path / "end" / "clip.png")) == 3 and "only 4.0 s long" in r.rows[0][4]


def test_bad_inputs(tmp_path):
    (tmp_path / "v").mkdir()
    make_video(tmp_path / "v" / "clip.avi")
    (tmp_path / "v" / "broken.mp4").write_bytes(b"not a video at all")
    (tmp_path / "v" / "notes.txt").write_text("x")
    with pytest.raises(InputError, match="not a time"):
        run(tmp_path, when="soon")
    with pytest.raises(InputError, match="between 0% and 100%"):
        run(tmp_path, when="150%")
    with pytest.raises(InputError, match="not a video file"):
        run(tmp_path, folder="", files=str(tmp_path / "v" / "notes.txt"))
    with pytest.raises(InputError, match="Choose some videos"):
        run(tmp_path, folder="")
    r = run(tmp_path)
    assert r.items[0] == ("Thumbnails saved", "1 of 2")
    assert r.rows[0][0] == "broken.mp4" and r.rows[0][1].startswith("Skipped")
