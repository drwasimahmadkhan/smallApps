"""Screen Recorder: record the screen (or part of it) to an MP4 video, without sound, with Pillow's screen
grab and OpenCV's video writer. A capped frame rate and picture size keep files and CPU use reasonable, and
the always-on-top window shows a red RECORDING notice the whole time. Timing, sizes and the recording loop
are pure and tested with a fake screen and a fake clock."""
from __future__ import annotations

import atexit
import math
import os
import re
import shutil
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from smallapps_win.files import move_no_replace, remove_partial, unique_path, write_error_message
from smallapps_win.live import Display, LiveView, Tick, clock
from smallapps_win.spec import InputError, Result, fail, human_size, number

AREAS = ["Main screen", "All screens", "Part of the screen"]
SIZES = ["Full HD (long side up to 1920)", "HD (long side up to 1280)", "Small (long side up to 960)"]
MAX_FPS = 30
MAX_MINUTES = 120
NO_SOUND = "Sound is not recorded (screen picture only)."
ORPHAN_SECONDS = 5.0   # the recorder window stopped updating (it was closed): stop and save


@dataclass
class Settings:
    folder: Path
    area: str
    region: tuple[int, int, int, int] | None    # x, y, width, height for 'Part of the screen'
    long_side: int
    fps: int
    max_seconds: float
    cursor: bool = True
    prefix: str = "Screen"


def clean_prefix(text: str) -> str:
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", str(text or "")).strip().rstrip(". ")
    return s[:60] or "Screen"


def parse_region(text: str) -> tuple[int, int, int, int]:
    """'100, 200, 1280, 720' (left, top, width, height in screen pixels) -> a tuple."""
    parts = [p for p in re.split(r"[\s,;x×]+", str(text or "").strip()) if p]
    if len(parts) != 4:
        fail("Type the part of the screen as left, top, width, height, like 0, 0, 1280, 720.")
    x = number(parts[0], "Left", integer=True, minimum=-20000, maximum=20000)
    y = number(parts[1], "Top", integer=True, minimum=-20000, maximum=20000)
    w = number(parts[2], "Width", integer=True, minimum=64, maximum=20000)
    h = number(parts[3], "Height", integer=True, minimum=64, maximum=20000)
    return x, y, w, h


def read_settings(folder: str, area: str, region: str, size: str, fps, minutes, cursor=True,
                  prefix: str = "Screen") -> Settings:
    v = (folder or "").strip().strip('"')
    if not v:
        fail("Choose the folder where recordings are saved.")
    if not Path(v).is_dir():
        fail(f"Folder not found: {v}")
    if area not in AREAS:
        fail("Choose what to record.")
    if size not in SIZES:
        fail("Choose the video size.")
    f = number(fps, "Frames per second", integer=True, minimum=1, maximum=MAX_FPS)
    m = number(minutes, "Stop by itself after (minutes)", minimum=1, maximum=MAX_MINUTES)
    box = parse_region(region) if area == AREAS[2] else None
    long_side = int(re.search(r"(\d{3,4})\)", size).group(1))
    return Settings(Path(v), area, box, long_side, f, m * 60, bool(cursor), clean_prefix(prefix))


def capture_box(st: Settings, main: tuple[int, int, int, int], everything: tuple[int, int, int, int]) -> tuple:
    """(left, top, right, bottom) to grab. `main` and `everything` are the main screen's and all screens'
    rectangles as (left, top, right, bottom). A part of the screen must lie on the screens."""
    if st.area == AREAS[0]:
        return main
    if st.area == AREAS[1]:
        return everything
    x, y, w, h = st.region
    l, t, r, b = everything
    if x < l or y < t or x + w > r or y + h > b:
        fail(f"That part ({x}, {y}, {w}×{h}) goes off the screens, which cover {l}, {t} to {r}, {b}.")
    return x, y, x + w, y + h


def output_size(w: int, h: int, long_side: int) -> tuple[int, int]:
    """The video's size: the grabbed size made smaller (never bigger) so its long side fits, shape kept,
    both sides even (video codecs need that)."""
    if w <= 0 or h <= 0:
        fail("The screen size could not be read.")
    scale = min(1.0, long_side / max(w, h))
    return max(2, int(w * scale) // 2 * 2), max(2, int(h * scale) // 2 * 2)


def frames_due(elapsed: float, fps: int) -> int:
    """How many frames a video should hold after `elapsed` seconds: one at 0, then one every 1/fps."""
    return 0 if elapsed < 0 else math.floor(elapsed * fps + 1e-9) + 1


def to_frame(img, size: tuple[int, int], cursor: tuple[int, int] | None = None):
    """A Pillow screenshot -> an OpenCV BGR frame of `size`, with a ring drawn where the mouse pointer is
    (screen grabs do not include the pointer). `cursor` is relative to the grabbed area, in its pixels."""
    import cv2
    import numpy as np
    if img.mode != "RGB":
        img = img.convert("RGB")
    w0, h0 = img.size
    frame = cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR)
    if (w0, h0) != size:
        frame = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
    if cursor is not None:
        cx, cy = cursor
        if 0 <= cx < w0 and 0 <= cy < h0:
            sx, sy = size[0] / w0, size[1] / h0
            p = (int(cx * sx), int(cy * sy))
            r = max(6, int(10 * min(sx, sy) * max(1.0, size[0] / 1280)))
            cv2.circle(frame, p, r + 2, (0, 0, 0), 2, cv2.LINE_AA)
            cv2.circle(frame, p, r, (0, 215, 255), 3, cv2.LINE_AA)
    return frame


def open_writer(path: Path, fps: int, size: tuple[int, int]):
    import cv2
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), float(fps), size)
    if not w.isOpened():
        w.release()
        fail("The video file could not be started (OpenCV has no MP4 writer here, or the folder cannot be written).")
    return w


def work_path(final: Path, temp_dir: str | None = None) -> Path:
    """Where OpenCV writes while recording. OpenCV cannot open file names with letters outside English on
    Windows, so for such a folder or name the video is written in the temp folder and moved afterwards."""
    near = final.with_name(f"{final.stem}.recording-{os.getpid()}.mp4")
    if str(near).isascii():
        return unique_path(near)
    tmp = Path(temp_dir or tempfile.gettempdir())
    if not str(tmp).isascii():
        fail("The temp folder's path has letters OpenCV cannot use. Choose a save folder whose path uses only "
             "English letters and numbers.")
    return unique_path(tmp / f"smallapps-screen-{os.getpid()}.mp4")


def place(tmp: Path, final: Path) -> Path:
    """Move the finished video to its final name without replacing anything; across drives it is copied."""
    for _ in range(50):
        final = unique_path(final)
        try:
            move_no_replace(tmp, final)
            return final
        except FileExistsError:
            continue
        except OSError:
            part = unique_path(final.with_name(final.stem + ".copying.mp4"))
            try:
                shutil.copyfile(tmp, part)
                move_no_replace(part, final)
                remove_partial(tmp)
                return final
            except FileExistsError:
                remove_partial(part)
                continue
            except OSError as e:
                remove_partial(part)
                fail(write_error_message(final, e) + f" The recording is kept as {tmp}.")
    fail(f"Could not find a free name; the recording is kept as {tmp}.")


class Recorder:
    """The recording loop (run in a thread). Grabs the screen at the chosen rate and writes each frame; when
    the PC cannot keep up, the last frame is written again, so the video's length matches real time."""

    def __init__(self, path: Path, box: tuple, size: tuple[int, int], fps: int, max_seconds: float, grab,
                 cursor=None, writer_factory=open_writer, clock_fn=time.monotonic, final: Path | None = None,
                 orphan_seconds: float | None = None):
        self.path, self.box, self.size, self.fps, self.max_seconds = path, box, size, fps, max_seconds
        self.grab, self.cursor, self.writer_factory, self.clock = grab, cursor, writer_factory, clock_fn
        self.final, self.orphan_seconds = final, orphan_seconds
        self.frames = self.repeated = self.grab_errors = 0
        self.elapsed = 0.0
        self.error = ""
        self.hit_limit = self.orphaned = False
        self.saved_as: Path | None = None
        self.heartbeat = clock_fn()
        self.finished = threading.Event()

    def run(self, stop: threading.Event, wait=None) -> None:
        wait = wait or stop.wait
        writer = None
        try:
            writer = self.writer_factory(self.path, self.fps, self.size)
            t0 = self.clock()
            last, failing_since = None, None
            while not stop.is_set():
                now = self.clock() - t0
                if now >= self.max_seconds:
                    self.hit_limit = True
                    break
                if self.orphan_seconds is not None and self.clock() - self.heartbeat > self.orphan_seconds:
                    self.orphaned = True          # the window that shows RECORDING is gone: stop
                    break
                if self.frames < frames_due(now, self.fps):
                    frame = None
                    try:
                        img = self.grab(self.box)
                        pos = self.cursor() if self.cursor else None
                        rel = (pos[0] - self.box[0], pos[1] - self.box[1]) if pos else None
                        frame = to_frame(img, self.size, rel)
                        last, failing_since = frame, None
                    except Exception:            # a locked screen or a UAC prompt cannot be grabbed
                        self.grab_errors += 1
                        failing_since = now if failing_since is None else failing_since
                        if last is None and now - failing_since > 5:
                            raise InputError("The screen could not be read for 5 seconds (is the PC locked?).")
                        frame = last
                    if frame is not None:
                        writer.write(frame)
                        self.frames += 1
                        due = frames_due(min(self.clock() - t0, self.max_seconds - 1e-6), self.fps)
                        while self.frames < due:          # behind: repeat the frame to keep real time
                            writer.write(frame)
                            self.frames += 1
                            self.repeated += 1
                self.elapsed = self.clock() - t0
                if last is None and self.frames == 0 and failing_since is not None:
                    wait(0.2)                     # nothing to show yet: try the screen again shortly
                else:
                    wait(max(0.0, min(0.25, self.frames / self.fps - (self.clock() - t0))))
            self.elapsed = min(self.clock() - t0, self.max_seconds)
        except InputError as e:
            self.error = str(e)
        except Exception as e:
            self.error = f"Recording stopped: {e}"
        finally:
            if writer is not None:
                try:
                    writer.release()
                except Exception:
                    pass
            try:
                if self.error or self.frames == 0 or self.final is None:
                    if self.final is not None:
                        remove_partial(self.path)
                else:
                    self.saved_as = place(self.path, self.final)
            except InputError as e:
                self.error = str(e)
            finally:
                self.finished.set()


def _per_monitor_dpi(u):
    """Make this thread see real pixels on every screen, as Pillow's grab does; returns the old setting."""
    import ctypes
    try:
        u.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        u.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        return u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))   # PER_MONITOR_AWARE_V2 (Windows 10 1703+)
    except (AttributeError, OSError):
        return None


def screen_rects() -> tuple[tuple, tuple]:
    """(main screen, all screens) as (left, top, right, bottom) in real pixels."""
    if sys.platform == "win32":
        import ctypes
        u = ctypes.windll.user32
        old = _per_monitor_dpi(u)
        try:
            m = (0, 0, u.GetSystemMetrics(0), u.GetSystemMetrics(1))
            x, y = u.GetSystemMetrics(76), u.GetSystemMetrics(77)
            return m, (x, y, x + u.GetSystemMetrics(78), y + u.GetSystemMetrics(79))
        finally:
            if old:
                u.SetThreadDpiAwarenessContext(ctypes.c_void_p(old))
    from PIL import ImageGrab
    w, h = ImageGrab.grab().size
    return (0, 0, w, h), (0, 0, w, h)


def grab_screen(box: tuple):
    from PIL import ImageGrab
    return ImageGrab.grab(bbox=box, all_screens=True) if sys.platform == "win32" else ImageGrab.grab(bbox=box)


def cursor_position():
    """Where the mouse pointer is, in real screen pixels (called on the recording thread)."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    _per_monitor_dpi(u)
    pt = wintypes.POINT()
    return (pt.x, pt.y) if u.GetCursorPos(ctypes.byref(pt)) else None


class RecordView(LiveView):
    """Start / Stop. While recording, the window (kept on top) shows a red RECORDING line and the time."""
    title = "Screen Recorder"
    buttons = (("start", "● Start recording"), ("stop", "■ Stop and save"))
    tick_ms = 250
    big_font = 48
    on_top = True

    def __init__(self, st: Settings, rects=screen_rects, grab=grab_screen, cursor=cursor_position,
                 writer_factory=open_writer, start_thread=None, temp_dir: str | None = None,
                 orphan_seconds: float | None = ORPHAN_SECONDS):
        self.st, self.rects, self.grab, self.cursor = st, rects, grab, cursor
        self.writer_factory, self.temp_dir, self.orphan_seconds = writer_factory, temp_dir, orphan_seconds
        self._exit_hook = False
        self.start_thread = start_thread or (lambda fn: threading.Thread(target=fn, daemon=True).start())
        self.rec: Recorder | None = None
        self.stop_event = threading.Event()
        self.saved: list[str] = []
        self.message = ""
        self.alert = False

    def press(self, button: str, t: Tick) -> str | None:
        if button == "start":
            if self.rec is not None:
                return "Already recording."
            main, everything = self.rects()
            box = capture_box(self.st, main, everything)
            size = output_size(box[2] - box[0], box[3] - box[1], self.st.long_side)
            final = self.st.folder / f"{self.st.prefix} {t.local:%Y-%m-%d %H-%M-%S}.mp4"
            path = work_path(unique_path(final), self.temp_dir)
            self.stop_event = threading.Event()
            self.rec = Recorder(path, box, size, self.st.fps, self.st.max_seconds, self.grab,
                                self.cursor if self.st.cursor else None, self.writer_factory, final=final,
                                orphan_seconds=self.orphan_seconds)
            rec, stop = self.rec, self.stop_event
            self.message, self.alert = "", False
            if not self._exit_hook:        # closing the app while recording still finishes the file
                atexit.register(self._on_exit)
                self._exit_hook = True
            self.start_thread(lambda: rec.run(stop))
            return f"Recording {box[2] - box[0]}×{box[3] - box[1]} as {size[0]}×{size[1]} at {self.st.fps} frames a second."
        if button == "stop":
            if self.rec is None:
                return "Not recording."
            self.stop_event.set()
            self.rec.finished.wait(15)
            return self._finish()
        return None

    def _on_exit(self) -> None:
        if self.rec is not None:
            self.stop_event.set()
            self.rec.finished.wait(15)

    def _finish(self) -> str:
        rec, self.rec = self.rec, None
        if not rec.finished.is_set():
            self.alert = True
            self.message = "The recording did not stop in time; it may be incomplete."
            return self.message
        if rec.error or rec.saved_as is None:
            self.alert = True
            self.message = (rec.error or "Nothing was recorded.") + (" No file was saved." if not rec.saved_as else "")
            return self.message
        final = rec.saved_as
        line = f"{final.name}  ({clock(rec.frames / rec.fps)}, {human_size(final.stat().st_size)})"
        self.saved = ([line] + self.saved)[:5]
        extra = []
        if rec.hit_limit:
            extra.append("Stopped at the time limit.")
        if rec.repeated > rec.frames * 0.2:
            extra.append(f"The PC could not keep up with {rec.fps} frames a second ({rec.repeated} frames were "
                         "repeated); choose fewer frames a second or a smaller size.")
        if rec.grab_errors:
            extra.append(f"The screen could not be read {rec.grab_errors} times (locked screen or a Windows "
                         "security prompt); those moments show the last picture.")
        self.message = " ".join([f"Saved {final.name}."] + extra)
        return self.message

    def render(self, t: Tick) -> Display:
        rec = self.rec
        if rec is not None and rec.finished.is_set():      # stopped by itself: time limit or an error
            try:
                self._finish()
            except InputError as e:
                self.message, self.alert = str(e), True
            rec = None
        if rec is not None:
            rec.heartbeat = time.monotonic()
            secs = rec.elapsed
            size = human_size(rec.path.stat().st_size) if rec.path.exists() else "0 B"
            return Display(big="● REC " + clock(secs), sub="RECORDING THE SCREEN — press Stop and save to finish",
                           tone="alert", disabled={"start"},
                           lines=[f"{rec.frames} frames, {size} so far · stops by itself at {clock(self.st.max_seconds)}",
                                  NO_SOUND, f"Saving to {self.st.folder}"])
        lines = ([self.message] if self.message else []) + self.saved
        if not self.saved and not self.message:
            lines = [NO_SOUND, "This window stays on top and shows RECORDING while it records; it appears in "
                     "the video if it is inside the recorded area.", f"Saving to {self.st.folder}"]
        tone = "alert" if self.alert else ("done" if self.saved else "normal")
        return Display(big="Saved" if self.saved and not self.alert else ("Stopped" if self.alert else "Ready"),
                       sub="Press Start recording", lines=lines, tone=tone, disabled={"stop"})


def plan(st: Settings, rects=screen_rects) -> Result:
    """The form's check: what would be recorded, at what size, and roughly how much disk a minute needs."""
    main, everything = rects()
    box = capture_box(st, main, everything)
    w, h = box[2] - box[0], box[3] - box[1]
    size = output_size(w, h, st.long_side)
    # OpenCV's MP4 writer, measured on text-heavy test screens, made 0.19 to 0.32 bits per pixel per frame
    # (about 21 MB a minute at 1280x720 and 28 MB at 1920x1080, 10 frames a second). A guide, not a promise.
    low = size[0] * size[1] * st.fps * 0.15 * 60 / 8
    high = size[0] * size[1] * st.fps * 0.35 * 60 / 8
    return Result(items=[("Area", f"{box[0]}, {box[1]} to {box[2]}, {box[3]} ({w}×{h} pixels)"),
                         ("Video size", f"{size[0]}×{size[1]} at {st.fps} frames a second"),
                         ("A minute takes roughly", f"{human_size(low)} to {human_size(high)} (a guide)"),
                         ("Stops by itself after", clock(st.max_seconds)), ("Sound", "not recorded")],
                  note="Open the recorder window and press Start recording. The video is MP4 (MPEG-4 Part 2), "
                       "which Windows' Media Player, VLC and most phones play. Files are fairly big; to send one in a chat "
                       "app, run it through Video Compressor, which makes a much smaller H.264 MP4.")
