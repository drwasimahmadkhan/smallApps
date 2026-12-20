from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

RED, GREEN, BLUE = (220, 20, 20), (20, 200, 20), (20, 20, 220)


def read_frames(path):
    import cv2

    cap = cv2.VideoCapture(str(path))
    out = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        out.append(f[:, :, ::-1])     # BGR -> RGB
    cap.release()
    return out


def near(px, rgb, tol=30):
    return all(abs(int(a) - b) <= tol for a, b in zip(px, rgb))


def form(**kw):
    v = {"files": "", "folder": "", "subfolders": False, "order": "As listed", "seconds": 1, "fade": 0.4,
         "zoom": False, "size": "854 x 480 (small file)", "fit": core.FIT, "fps": 25, "format": "MP4", "out": ""}
    v.update(kw)
    return v


def test_frame_count_and_colours_with_crossfades(tmp_path):
    imgs = [Image.new("RGB", (160, 90), c) for c in (RED, GREEN, BLUE)]
    p = core.plan(form(), 3)
    # by hand: 1 s x 25 = 25 frames per photo, 0.4 s x 25 = 10 frames per fade: 3 x 25 + 2 x 10 = 95
    assert (p.hold, p.fade, p.frames(3)) == (25, 10, 95)
    out, n = core.write_video(imgs, p, tmp_path / "show.mp4")
    f = read_frames(out)
    assert n == 95 and len(f) == 95
    assert near(f[12][240, 427], RED) and near(f[47][240, 427], GREEN) and near(f[82][240, 427], BLUE)
    mid = f[25 + 5][240, 427]                     # frame 6 of 10 in the red->green fade: about 55 % green
    assert near(mid, (round(220 * 5 / 11 + 20 * 6 / 11), round(20 * 5 / 11 + 200 * 6 / 11), 20), tol=25)


def test_fit_fill_and_zoom():
    tall = Image.new("RGB", (100, 300), GREEN)
    fit = core.fitted(tall, (320, 180), core.FIT)
    assert fit.shape == (180, 320, 3)
    assert tuple(fit[90, 5]) == (0, 0, 0) and tuple(fit[90, 160][::-1]) == GREEN   # black bars, photo in the middle
    assert tuple(fit[90, 130][::-1]) == GREEN and tuple(fit[90, 125]) == (0, 0, 0)  # 60 px wide photo at x 130-189
    fill = core.fitted(tall, (320, 180), core.FILL)
    assert tuple(fill[90, 5][::-1]) == GREEN and tuple(fill[0, 0][::-1]) == GREEN   # no bars
    half = Image.new("RGB", (320, 180), RED)
    half.paste(BLUE, (0, 0, 160, 180))
    p = core.Plan((320, 180), 25, 25, 0, core.FIT, True)
    s = core.Slide(half, p, 25)
    first, last = s.at(0), s.at(25)
    assert first.shape == last.shape == (180, 320, 3)
    assert near(first[90, 4][::-1], BLUE) and near(first[90, 315][::-1], RED)
    # zoomed in by 8 %: the blue/red border stays in the middle, the edges move out of view
    assert near(last[90, 150][::-1], BLUE) and near(last[90, 170][::-1], RED)


def test_app_makes_avi_never_overwrites_and_orders_by_date(tmp_path):
    from smallapps_win.images import make_test_image

    a = make_test_image(tmp_path / "b.jpg", (120, 80), BLUE, taken="2024:01:02 10:00:00")
    b = make_test_image(tmp_path / "a.jpg", (120, 80), RED, taken="2023:05:06 07:08:09")
    r = app.compute(form(files=f"{a};{b}", order="By date taken (oldest first)", seconds=0.5, fade=0,
                         format="AVI"))
    out = Path(dict(r.items)["Saved as"])
    assert out.name == "Slideshow.avi" and [row[1] for row in r.rows] == ["a.jpg", "b.jpg"]
    f = read_frames(out)
    assert len(f) == 26 and near(f[3][240, 427], RED) and near(f[20][240, 427], BLUE)
    assert dict(r.items)["Video length"] == "0:01.0"
    r = app.compute(form(files=f"{a};{b}", seconds=0.5, fade=0, format="AVI"))
    assert Path(dict(r.items)["Saved as"]).name == "Slideshow (2).avi"
    urdu = tmp_path / "\u062a\u0635\u0627\u0648\u06cc\u0631"        # a folder name OpenCV cannot open on Windows
    urdu.mkdir()
    r = app.compute(form(files=str(a), seconds=0.5, fade=0, out=str(urdu / "eid")))
    assert (urdu / "eid.mp4").stat().st_size > 0 and not list(urdu.glob("*.part"))


def test_bad_input_is_refused(tmp_path):
    from smallapps_win.images import make_test_image

    a = make_test_image(tmp_path / "a.png")
    with pytest.raises(InputError, match="longer than the time"):
        app.compute(form(files=str(a), seconds=1, fade=2))
    with pytest.raises(InputError, match="at least 0.5"):
        app.compute(form(files=str(a), seconds=0))
    with pytest.raises(InputError, match="valid number"):
        app.compute(form(files=str(a), seconds="four"))
    with pytest.raises(InputError, match="video size"):
        app.compute(form(files=str(a), size="8K"))
    with pytest.raises(InputError, match="minutes"):
        core.plan(form(seconds=60, fade=0), 100)
    (tmp_path / "bad.jpg").write_bytes(b"nope")
    with pytest.raises(InputError, match="None of the photos"):
        app.compute(form(files=str(tmp_path / "bad.jpg")))
    assert not list(tmp_path.glob("*.mp4"))
