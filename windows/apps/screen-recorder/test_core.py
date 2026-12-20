import threading
from datetime import datetime
from pathlib import Path

import cv2
import pytest
from PIL import Image

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

MAIN = (0, 0, 1920, 1080)
BOTH = (-1920, 0, 1920, 1080)      # a second screen to the left of the main one


class FakeTime:
    """A clock that only moves when the screen is grabbed (grab_cost) or the recorder waits."""

    def __init__(self, grab_cost=0.0):
        self.t, self.grab_cost, self.grabs = 0.0, grab_cost, 0

    def clock(self):
        return self.t

    def wait(self, dt):
        self.t += dt

    def grab(self, box):
        self.grabs += 1
        self.t += self.grab_cost
        shade = (self.grabs * 40) % 256
        return Image.new("RGB", (box[2] - box[0], box[3] - box[1]), (shade, 0, 255 - shade))


def st_for(folder, **kw):
    base = dict(folder=str(folder), area=core.AREAS[0], region="", size=core.SIZES[1], fps="10", minutes="30")
    base.update(kw)
    return core.read_settings(**base)


def test_settings_sizes_and_areas(tmp_path):
    st = st_for(tmp_path, area=core.AREAS[2], region="-1900, 100, 1280 x 720", fps="15")
    assert st.region == (-1900, 100, 1280, 720) and st.long_side == 1280 and st.fps == 15 and st.max_seconds == 1800
    assert core.capture_box(st, MAIN, BOTH) == (-1900, 100, -620, 820)
    assert core.output_size(2560, 1440, 1920) == (1920, 1080)
    assert core.output_size(1366, 768, 1280) == (1280, 718)      # 768 x 1280 / 1366 = 719.6 -> 719 -> even 718
    assert core.output_size(1080, 1920, 1280) == (720, 1280)     # an upright screen keeps its shape
    assert core.output_size(1023, 767, 1920) == (1022, 766)      # never bigger; sizes made even
    assert [core.frames_due(t, 10) for t in (-1, 0, 0.099, 0.1, 1.0)] == [0, 1, 1, 2, 11]


def test_wrong_settings_are_refused(tmp_path):
    with pytest.raises(InputError, match="Choose the folder"):
        st_for("")
    with pytest.raises(InputError, match="at most 30"):
        st_for(tmp_path, fps="60")
    with pytest.raises(InputError, match="left, top, width, height"):
        st_for(tmp_path, area=core.AREAS[2], region="10, 10, 300")
    with pytest.raises(InputError, match="Width must be at least 64"):
        st_for(tmp_path, area=core.AREAS[2], region="0, 0, 10, 300")
    with pytest.raises(InputError, match="goes off the screens"):
        core.capture_box(st_for(tmp_path, area=core.AREAS[2], region="1000, 500, 1280, 720"), MAIN, BOTH)
    with pytest.raises(InputError, match="Choose the folder"):
        app.make_view({"folder": "", "area": core.AREAS[0], "size": core.SIZES[0], "fps": "10", "minutes": "5"})


def test_recording_loop_keeps_real_time(tmp_path):
    ft = FakeTime()
    path = tmp_path / "a.mp4"
    rec = core.Recorder(path, (0, 0, 320, 240), (320, 240), 4, 2.0, ft.grab, clock_fn=ft.clock)
    rec.run(threading.Event(), wait=ft.wait)
    # 2 seconds at 4 frames a second = 8 frames, all grabbed; none repeated
    assert (rec.frames, rec.repeated, ft.grabs, rec.hit_limit, rec.error) == (8, 0, 8, True, "")
    cap = cv2.VideoCapture(str(path))
    assert int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) == 8 and int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) == 320
    cap.release()
    # a slow PC: each grab takes 0.5 s, so only 3 grabs fit in 2 s and the gaps are filled with repeats
    slow = FakeTime(grab_cost=0.5)
    rec2 = core.Recorder(tmp_path / "b.mp4", (0, 0, 160, 120), (160, 120), 4, 2.0, slow.grab, clock_fn=slow.clock)
    rec2.run(threading.Event(), wait=slow.wait)
    assert (rec2.frames, rec2.repeated, slow.grabs) == (8, 5, 3)
    # the window that shows RECORDING stopped updating (closed): the recording stops and is still saved
    gone = FakeTime()
    rec3 = core.Recorder(tmp_path / "c.part.mp4", (0, 0, 64, 64), (64, 64), 4, 60.0, gone.grab, clock_fn=gone.clock,
                         final=tmp_path / "closed.mp4", orphan_seconds=1.0)
    rec3.run(threading.Event(), wait=gone.wait)
    # frames at 0, 0.25 ... 1.0 s (5), then at 1.25 s the last sign of the window is more than 1 s old
    assert (rec3.orphaned, rec3.frames, rec3.saved_as) == (True, 5, tmp_path / "closed.mp4")
    assert not (tmp_path / "c.part.mp4").exists()


def test_the_window_records_and_saves_without_replacing(tmp_path):
    (tmp_path / "Screen 2026-12-18 14-05-33.mp4").write_bytes(b"older video")
    started = []
    grabs = {"n": 0}

    def grab(box):
        grabs["n"] += 1
        if grabs["n"] >= 3:
            view.stop_event.set()
        return Image.new("RGB", (box[2] - box[0], box[3] - box[1]), (0, 128, 0))

    view = core.RecordView(st_for(tmp_path, fps="30", size=core.SIZES[2]), rects=lambda: (MAIN, BOTH), grab=grab,
                           cursor=lambda: (960, 540), start_thread=started.append, orphan_seconds=None)
    t = Tick.at(datetime(2026, 12, 18, 14, 5, 33), mono=50.0)
    assert view.render(t).big == "Ready" and view.press("stop", t) == "Not recording."
    assert view.press("start", t) == "Recording 1920×1080 as 960×540 at 30 frames a second."
    d = view.render(t)
    assert d.big == "● REC 00:00" and d.tone == "alert" and core.NO_SOUND in d.lines
    started[0]()                                       # the recording thread, run here until the third grab
    msg = view.press("stop", t)
    assert msg == "Saved Screen 2026-12-18 14-05-33 (2).mp4."
    assert (tmp_path / "Screen 2026-12-18 14-05-33.mp4").read_bytes() == b"older video"
    names = sorted(p.name for p in tmp_path.iterdir())
    assert names == ["Screen 2026-12-18 14-05-33 (2).mp4", "Screen 2026-12-18 14-05-33.mp4"]
    assert view.render(t).tone == "done"


def test_pointer_ring_unicode_folders_and_the_plan(tmp_path):
    frame = core.to_frame(Image.new("RGB", (400, 200)), (200, 100), cursor=(200, 100))
    assert frame.shape == (100, 200, 3) and frame[50, 100].tolist() == [0, 0, 0]   # the ring, not a dot
    assert frame[50, 106:112].max() > 0                                          # ring at radius 6 to 8
    assert core.to_frame(Image.new("RGB", (40, 20)), (40, 20), cursor=(500, 500)).max() == 0   # off the area
    urdu = tmp_path / "ریکارڈنگ"
    urdu.mkdir()
    temp = tmp_path / "temp"
    temp.mkdir()
    w = core.work_path(urdu / "Screen 1.mp4", temp_dir=str(temp))
    assert w.parent == temp and w.name.startswith("smallapps-screen-")
    w.write_bytes(b"video")
    assert core.place(w, urdu / "Screen 1.mp4") == urdu / "Screen 1.mp4" and not w.exists()
    res = core.plan(st_for(tmp_path, area=core.AREAS[1], size=core.SIZES[0]), rects=lambda: (MAIN, BOTH))
    assert dict(res.items)["Video size"] == "1920×540 at 10 frames a second"     # 3840x1080 scaled to fit 1920
