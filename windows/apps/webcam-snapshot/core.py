"""Webcam Snapshot: take one photo or a timed series with the webcam after a visible countdown, and save
them in a folder the user picks. The camera is opened only after Start is pressed and is released when the
photos are done or Stop is pressed. Scheduling, names and saving are pure and tested with a fake camera."""
from __future__ import annotations

import math
import os
import re
import sys
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from smallapps_win.files import move_no_replace, remove_partial, unique_path, write_error_message
from smallapps_win.live import Display, LiveView, Tick, clock
from smallapps_win.spec import InputError, Result, fail, number

RESOLUTIONS = ["Camera default", "640×480", "1280×720", "1920×1080"]
FORMATS = ["JPG (smaller files)", "PNG (lossless)"]
MAX_PHOTOS = 1000
ORPHAN_SECONDS = 3.0          # the window stopped updating (it was closed): stop and turn the camera off
KEEP_OPEN_BELOW = 30          # seconds between photos: below this the camera stays on for the whole series
CAMERA_HINT = ("Close other apps that may be using the camera (Teams, Zoom, WhatsApp, the Camera app), check "
               "that Settings > Privacy & security > Camera lets desktop apps use it, and try another camera "
               "number if the PC has more than one.")


@dataclass
class Settings:
    folder: Path
    camera: int
    countdown: float
    count: int
    interval: float
    size: tuple[int, int] | None
    ext: str
    mirror: bool = True
    stamp: bool = False
    prefix: str = "Webcam"


def clean_prefix(text: str) -> str:
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", str(text or "")).strip().rstrip(". ")
    return s[:60] or "Webcam"


def read_settings(folder: str, camera, countdown, count, interval, resolution: str, fmt: str, mirror=True,
                  stamp=False, prefix: str = "Webcam") -> Settings:
    v = (folder or "").strip().strip('"')
    if not v:
        fail("Choose the folder where photos are saved.")
    if not Path(v).is_dir():
        fail(f"Folder not found: {v}")
    cam = number(camera, "Camera number", integer=True, minimum=0, maximum=9)
    cd = number(countdown, "Countdown (seconds)", minimum=0, maximum=60)
    n = number(count, "Number of photos", integer=True, minimum=1, maximum=MAX_PHOTOS)
    every = number(interval, "Seconds between photos", minimum=1, maximum=24 * 3600) if n > 1 else 0.0
    if resolution not in RESOLUTIONS:
        fail("Choose the picture size.")
    if fmt not in FORMATS:
        fail("Choose JPG or PNG.")
    size = None if resolution == RESOLUTIONS[0] else tuple(int(x) for x in resolution.split("×"))
    if n > 1 and cd + every * (n - 1) > 7 * 24 * 3600:
        fail("That series would run for more than a week. Take fewer photos or shorten the gap.")
    return Settings(Path(v), cam, cd, n, every, size, ".jpg" if fmt == FORMATS[0] else ".png", bool(mirror),
                    bool(stamp), clean_prefix(prefix))


def shot_times(start: float, st: Settings) -> list[float]:
    """Steady-clock times of each photo: after the countdown, then every `interval` seconds."""
    return [start + st.countdown + i * st.interval for i in range(st.count)]


def photo_name(st: Settings, when: datetime, n: int) -> str:
    tail = f" {n:0{max(3, len(str(st.count)))}d}" if st.count > 1 else ""
    return f"{st.prefix} {when:%Y-%m-%d %H-%M-%S}{tail}{st.ext}"


def brightness(frame) -> float:
    import numpy as np
    return float(np.asarray(frame, dtype=np.float32).mean()) if frame is not None and frame.size else 0.0


def check_frame(frame) -> None:
    if frame is None or getattr(frame, "size", 0) == 0 or getattr(frame, "ndim", 0) not in (2, 3):
        fail("The camera gave no picture. " + CAMERA_HINT)


def finish_frame(frame, st: Settings, when: datetime):
    """Mirror (as a selfie camera shows you) and stamp the date and time in the corner if asked."""
    import cv2
    if frame.ndim == 2:
        frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
    if st.mirror:
        frame = cv2.flip(frame, 1)
    if st.stamp:
        frame = frame.copy()
        text = when.strftime("%Y-%m-%d %H:%M:%S")
        h = frame.shape[0]
        scale = max(0.5, h / 720)
        org = (int(12 * scale), h - int(14 * scale))
        cv2.putText(frame, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), int(4 * scale) + 1, cv2.LINE_AA)
        cv2.putText(frame, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (255, 255, 255), max(1, int(2 * scale)),
                    cv2.LINE_AA)
    return frame


def save_photo(frame, path: Path) -> Path:
    """Encode in memory (works for any folder name, Urdu or long paths included), write a temporary file and
    move it to a name that is not taken."""
    import cv2
    ext = path.suffix.lower()
    params = [cv2.IMWRITE_JPEG_QUALITY, 92] if ext == ".jpg" else [cv2.IMWRITE_PNG_COMPRESSION, 3]
    ok, buf = cv2.imencode(ext, frame, params)
    if not ok:
        fail("The photo could not be encoded.")
    tmp = unique_path(path.with_name(f"{path.stem}.partial-{os.getpid()}{ext}"))
    try:
        try:
            tmp.write_bytes(buf.tobytes())
        except OSError as e:
            fail(write_error_message(path, e))
        for _ in range(50):
            final = unique_path(path)
            try:
                move_no_replace(tmp, final)
                return final
            except FileExistsError:
                continue
            except OSError as e:
                fail(write_error_message(final, e))
        fail(f"Could not find a free name for {path.name}.")
    finally:
        if tmp.exists():
            remove_partial(tmp)


class OpenCvCamera:
    """The webcam through OpenCV (DirectShow on Windows, which opens quickly and takes a picture size)."""

    def __init__(self, index: int, size: tuple[int, int] | None):
        import cv2
        self.cv2 = cv2
        api = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
        self.cap = cv2.VideoCapture(index, api)
        if not self.cap.isOpened():
            self.cap.release()
            fail(f"Camera {index} could not be opened. " + CAMERA_HINT)
        if size:
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, size[0])
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, size[1])
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        for _ in range(12):            # let exposure and white balance settle; the first frames are often dark
            ok, frame = self.cap.read()
            if ok and frame is not None and brightness(frame) > 20:
                break

    def read(self):
        for _ in range(3):             # drop frames waiting in the driver's queue, so the photo is from now
            self.cap.grab()
        ok, frame = self.cap.read()
        return frame if ok else None

    def release(self) -> None:
        self.cap.release()


class SnapshotView(LiveView):
    """Start → countdown → photo(s). The window shows the countdown in large type and each saved file."""
    title = "Webcam Snapshot"
    buttons = (("start", "Start"), ("stop", "Stop"))
    tick_ms = 200
    big_font = 64

    def __init__(self, st: Settings, open_camera=OpenCvCamera, save=save_photo, watch_window: bool = True):
        self.st, self.open_camera, self.save, self.watch_window = st, open_camera, save, watch_window
        self.lock = threading.RLock()
        self.heartbeat = 0.0
        self.cam = None
        self.times: list[float] = []
        self.taken, self.missed = 0, 0
        self.running = False
        self.saved: list[str] = []
        self.message = ""
        self.error = False

    def _release(self) -> None:
        if self.cam is not None:
            try:
                self.cam.release()
            finally:
                self.cam = None

    def press(self, button: str, t: Tick) -> str | None:
        if button == "start":
            if self.running:
                return "Already taking photos."
            self.cam = self.open_camera(self.st.camera, self.st.size)      # only now is the camera turned on
            self.times = shot_times(t.mono, self.st)
            self.taken, self.missed, self.running, self.message, self.error = 0, 0, True, "", False
            self.heartbeat = time.monotonic()
            if self.watch_window:
                threading.Thread(target=self._watch, daemon=True).start()
            return "Camera on. Get ready…"
        if button == "stop":
            with self.lock:
                return self._stop()
        return None

    def _stop(self) -> str:
        if not self.running:
            return "Nothing to stop."
        self.running = False
        self._release()
        return f"Stopped after {self.taken} photo{'s' if self.taken != 1 else ''}. The camera is off."

    def _watch(self) -> None:
        """Beside the window while photos are due: if the window stops updating (it was closed), stop the
        series and turn the camera off, so it is never left on without the window showing it."""
        while self.running:
            time.sleep(0.5)
            self.check_orphan(time.monotonic())

    def check_orphan(self, now: float) -> bool:
        with self.lock:
            if not self.running or now - self.heartbeat <= ORPHAN_SECONDS:
                return False
            self.running = False
            self._release()
            self.message = f"The window was closed, so the photos stopped after {self.taken}. The camera is off."
            return True

    def _shoot(self, when: datetime) -> str:
        if self.cam is None:
            self.cam = self.open_camera(self.st.camera, self.st.size)
        frame = self.cam.read()
        check_frame(frame)
        dark = brightness(frame) < 8
        frame = finish_frame(frame, self.st, when)
        path = self.save(frame, self.st.folder / photo_name(self.st, when, self.taken + 1))
        self.taken += 1
        self.saved = ([path.name + ("  (very dark: lens cover or privacy shutter closed?)" if dark else "")]
                      + self.saved)[:6]
        return path.name

    def render(self, t: Tick) -> Display:
        with self.lock:
            self.heartbeat = time.monotonic()
            return self._render(t)

    def _render(self, t: Tick) -> Display:
        chime = False
        if self.running:
            # a PC that slept past several photo times takes one now and counts the others as missed
            while self.taken + self.missed + 1 < len(self.times) and t.mono >= self.times[self.taken + self.missed + 1]:
                self.missed += 1
            idx = self.taken + self.missed
            if idx < len(self.times) and t.mono >= self.times[idx]:
                try:
                    self._shoot(t.local)
                    chime = True
                except InputError as e:
                    self.running = False
                    self.message, self.error = str(e), True
                idx = self.taken + self.missed
                if self.running and idx >= len(self.times):
                    self.running = False
                    self.message = f"Done: {self.taken} photo{'s' if self.taken != 1 else ''} saved. The camera is off."
                    if self.missed:
                        self.message += f" {self.missed} missed while the PC was asleep or busy."
                if not self.running:
                    self._release()
                elif self.cam is not None and self.st.interval >= KEEP_OPEN_BELOW:
                    self._release()          # long gaps: the camera (and its light) is off between photos
        lines = ([self.message] if self.message else []) + self.saved + [f"Folder: {self.st.folder}"]
        if self.running:
            idx = self.taken + self.missed
            left = self.times[idx] - t.mono
            sub = (f"Photo {idx + 1} of {self.st.count}" if self.st.count > 1 else "Photo") + \
                f" — camera {'on' if self.cam is not None else 'off until the next photo'}"
            big = str(math.ceil(left)) if left <= 10 else clock(math.ceil(left))
            return Display(big=big, sub=sub, lines=lines, tone="warn" if left <= 3 else "normal", chime=chime,
                           disabled={"start"})
        if self.error:
            return Display(big="Stopped" if self.taken else "Camera problem",
                           sub=f"{self.taken} photo{'s' if self.taken != 1 else ''} saved before the problem",
                           lines=lines, tone="alert", disabled={"stop"})
        if self.taken or self.saved:
            return Display(big="Saved", sub=f"{self.taken} photo{'s' if self.taken != 1 else ''} this time",
                           lines=lines, tone="done", chime=chime, disabled={"stop"})
        plan = (f"{self.st.count} photos, one every {clock(self.st.interval)}" if self.st.count > 1 else "One photo")
        return Display(big="Ready", sub=f"Press Start: {plan} after a {self.st.countdown:g}-second countdown. "
                       "The camera turns on only then.", lines=lines, disabled={"stop"})


def check_camera(index, size_choice: str, open_camera=OpenCvCamera) -> Result:
    """Turn the camera on, read one picture, report it, turn it off. Nothing is saved."""
    cam_no = number(index, "Camera number", integer=True, minimum=0, maximum=9)
    if size_choice not in RESOLUTIONS:
        fail("Choose the picture size.")
    size = None if size_choice == RESOLUTIONS[0] else tuple(int(x) for x in size_choice.split("×"))
    cam = open_camera(cam_no, size)
    try:
        frame = cam.read()
        check_frame(frame)
    finally:
        cam.release()
    h, w = frame.shape[:2]
    light = brightness(frame)
    verdict = ("too dark: is the lens covered or the privacy shutter closed?" if light < 8 else
               "very bright" if light > 245 else "looks fine")
    got = f"{w}×{h}"
    note = "Nothing was saved; the camera is off again."
    if size and (w, h) != size:
        note = f"The camera does not offer {size[0]}×{size[1]}, so it gives {got}. " + note
    return Result(items=[("Camera", f"{cam_no} works"), ("Picture size", got),
                         ("Brightness", f"{light:.0f} of 255 ({verdict})")], note=note)
