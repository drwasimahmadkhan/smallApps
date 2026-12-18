from datetime import datetime
from pathlib import Path

import numpy as np
import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


class FakeCamera:
    """A camera that gives a grey 64x48 picture (or nothing), and counts how often it is turned on and off."""
    opened = released = 0

    def __init__(self, index, size, frame="grey"):
        FakeCamera.opened += 1
        self.frame = frame

    def read(self):
        if self.frame is None:
            return None
        return np.full((48, 64, 3), 128, np.uint8)

    def release(self):
        FakeCamera.released += 1


def fresh():
    FakeCamera.opened = FakeCamera.released = 0


def st_for(folder, **kw):
    base = dict(folder=str(folder), camera="0", countdown="5", count="3", interval="10",
                resolution=core.RESOLUTIONS[0], fmt=core.FORMATS[0], mirror=True, stamp=False, prefix="Class 9")
    base.update(kw)
    return core.read_settings(**base)


def tick(mono, sec=0):
    return Tick.at(datetime(2026, 12, 18, 14, 5, sec), mono=mono)


def test_settings_and_schedule():
    st = core.read_settings(".", "1", "5", "3", "10", "1280×720", core.FORMATS[1], prefix="Class: 9/B")
    assert (st.camera, st.countdown, st.count, st.interval, st.size, st.ext, st.prefix) == \
        (1, 5, 3, 10, (1280, 720), ".png", "Class 9B")
    assert core.shot_times(100.0, st) == [105.0, 115.0, 125.0]
    assert core.photo_name(st, datetime(2026, 12, 18, 9, 4, 5), 2) == "Class 9B 2026-12-18 09-04-05 002.png"
    one = core.read_settings(".", "0", "0", "1", "not used for one photo", core.RESOLUTIONS[0], core.FORMATS[0])
    assert one.interval == 0 and core.photo_name(one, datetime(2026, 1, 2, 3, 4, 5), 1) == "Webcam 2026-01-02 03-04-05.jpg"


def test_bad_settings_are_refused():
    with pytest.raises(InputError, match="Choose the folder"):
        core.read_settings("", "0", "5", "1", "10", core.RESOLUTIONS[0], core.FORMATS[0])
    with pytest.raises(InputError, match="at most 60"):
        core.read_settings(".", "0", "90", "1", "10", core.RESOLUTIONS[0], core.FORMATS[0])
    with pytest.raises(InputError, match="whole number"):
        core.read_settings(".", "0", "5", "2.5", "10", core.RESOLUTIONS[0], core.FORMATS[0])
    with pytest.raises(InputError, match="at least 1"):
        core.read_settings(".", "0", "5", "3", "0", core.RESOLUTIONS[0], core.FORMATS[0])
    with pytest.raises(InputError, match="more than a week"):
        core.read_settings(".", "0", "5", "1000", "3600", core.RESOLUTIONS[0], core.FORMATS[0])
    with pytest.raises(InputError, match="Choose the folder"):
        app.make_view({"folder": "", "camera": "0", "countdown": "5", "count": "1", "interval": "10",
                       "resolution": core.RESOLUTIONS[0], "format": core.FORMATS[0]})


def test_countdown_then_a_series_of_photos(tmp_path):
    fresh()
    folder = tmp_path / "تصاویر"           # an Urdu folder name: photos are written without OpenCV's own file code
    folder.mkdir()
    view = core.SnapshotView(st_for(folder), open_camera=FakeCamera, watch_window=False)
    assert view.render(tick(99)).big == "Ready" and FakeCamera.opened == 0      # nothing until Start
    assert view.press("start", tick(100)) == "Camera on. Get ready…" and FakeCamera.opened == 1
    assert view.render(tick(100)).big == "5" and view.render(tick(102.5)).tone == "warn"   # 2.5 s left -> "3"
    assert view.render(tick(102.5)).big == "3"
    d = view.render(tick(105.1, sec=5))
    assert d.chime and d.sub.startswith("Photo 2 of 3") and d.big == "10"
    view.render(tick(115.0, sec=15))
    d = view.render(tick(125.0, sec=25))
    assert d.big == "Saved" and d.tone == "done" and "Done: 3 photos saved" in d.lines[0]
    names = sorted(p.name for p in folder.iterdir())
    assert names == ["Class 9 2026-12-18 14-05-05 001.jpg", "Class 9 2026-12-18 14-05-15 002.jpg",
                     "Class 9 2026-12-18 14-05-25 003.jpg"]
    assert (folder / names[0]).read_bytes()[:2] == b"\xff\xd8"                  # a real JPEG
    assert (FakeCamera.opened, FakeCamera.released) == (1, 1)                   # off again when done


def test_long_gaps_turn_the_camera_off_and_missed_photos_are_counted(tmp_path):
    fresh()
    view = core.SnapshotView(st_for(tmp_path, count="5", interval="60", countdown="0"), open_camera=FakeCamera,
                             watch_window=False)
    view.press("start", tick(0))
    view.render(tick(0))                         # photo 1 at 0 s, then the camera is turned off for the gap
    assert FakeCamera.opened == 1 and FakeCamera.released == 1
    d = view.render(tick(200))                   # the PC slept: photos at 60 and 120 s were missed, 180 is due
    assert view.taken == 2 and view.missed == 2 and FakeCamera.opened == 2
    assert d.sub.startswith("Photo 5 of 5") and "off until the next photo" in d.sub
    assert view.press("stop", tick(201)) == "Stopped after 2 photos. The camera is off."
    assert len(list(tmp_path.iterdir())) == 2


def test_closing_the_window_turns_the_camera_off(tmp_path):
    fresh()
    view = core.SnapshotView(st_for(tmp_path, count="10", interval="5"), open_camera=FakeCamera, watch_window=False)
    view.press("start", tick(0))
    view.heartbeat = 100.0                        # the window last updated at 100 s (steady clock)
    assert not view.check_orphan(102.9) and FakeCamera.released == 0
    assert view.check_orphan(103.1)               # more than 3 s without an update: the window is gone
    assert not view.running and FakeCamera.released == 1 and "camera is off" in view.message


def test_camera_problems_are_explained(tmp_path):
    fresh()
    view = core.SnapshotView(st_for(tmp_path, count="1", countdown="0"),
                             open_camera=lambda i, s: FakeCamera(i, s, frame=None),
                             watch_window=False)
    view.press("start", tick(0))
    d = view.render(tick(0))
    assert d.big == "Camera problem" and d.tone == "alert" and "Privacy & security > Camera" in d.lines[0]
    assert FakeCamera.released == 1 and not list(tmp_path.iterdir())
    res = core.check_camera("0", "1920×1080", open_camera=FakeCamera)
    assert dict(res.items)["Picture size"] == "64×48" and "does not offer 1920×1080" in res.note
    assert dict(res.items)["Brightness"] == "128 of 255 (looks fine)"
    with pytest.raises(InputError, match="at most 9"):
        core.check_camera("12", core.RESOLUTIONS[0], open_camera=FakeCamera)


def test_mirror_and_time_stamp(tmp_path):
    frame = np.zeros((120, 160, 3), np.uint8)
    frame[:, :80] = 255                                   # left half white
    st = st_for(tmp_path, mirror=True, stamp=False)
    out = core.finish_frame(frame, st, datetime(2026, 12, 18))
    assert out[60, 10].tolist() == [0, 0, 0] and out[60, 150].tolist() == [255, 255, 255]
    stamped = core.finish_frame(np.zeros((120, 160, 3), np.uint8), st_for(tmp_path, mirror=False, stamp=True),
                                datetime(2026, 12, 18, 9, 30))
    assert stamped[100:, :].max() == 255 and stamped[:40, :].max() == 0     # text only in the bottom corner
    p = core.save_photo(stamped, tmp_path / "x.png")
    q = core.save_photo(stamped, tmp_path / "x.png")
    assert (p.name, q.name) == ("x.png", "x (2).png")
