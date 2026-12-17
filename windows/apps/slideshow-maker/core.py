"""Slideshow Maker core: turn photos into a video slideshow (MP4 or AVI) with fades and a gentle zoom.

Timeline: each photo is shown on its own for "seconds per photo"; between two photos there is a crossfade of
"fade seconds" (added between them, not taken out of either). So the video lasts
    photos x seconds + (photos - 1) x fade seconds,
and has seconds x fps frames per photo plus fade x fps frames per crossfade (each rounded, halves up).

Photos are turned upright by their EXIF orientation, then fitted inside the frame with bars (nothing cut off)
or made to fill the frame (edges cropped). The video is written with OpenCV: MP4 uses the "mp4v" (MPEG-4
Part 2) codec, AVI uses Motion-JPEG. There is no sound: OpenCV cannot add an audio track.
"""
from __future__ import annotations

import math
import os
import shutil
import tempfile
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np

from smallapps_win.files import move_no_replace, remove_partial, unique_path, write_error_message
from smallapps_win.spec import fail, number

SIZES = {"1280 x 720 (HD, widescreen)": (1280, 720), "1920 x 1080 (Full HD)": (1920, 1080),
         "1080 x 1080 (square, for WhatsApp and Instagram)": (1080, 1080),
         "1080 x 1920 (phone, upright)": (1080, 1920), "854 x 480 (small file)": (854, 480)}
FIT, FILL = "Show the whole photo (bars at the sides)", "Fill the frame (edges cut off)"
FITS = [FIT, FILL]
ORDERS = ["As listed", "By file name", "By date taken (oldest first)"]
FORMATS = {"MP4": (".mp4", "mp4v"), "AVI": (".avi", "MJPG")}
MAX_PHOTOS = 1000
MAX_SECONDS = 60 * 60          # one hour of video
ZOOM = 0.08                    # the gentle zoom grows the picture by 8 % over its time on screen


@dataclass
class Plan:
    size: tuple[int, int]
    fps: int
    hold: int                  # frames each photo is shown alone
    fade: int                  # frames of each crossfade
    fit: str
    zoom: bool
    background: tuple[int, int, int] = (0, 0, 0)   # RGB of the bars

    def frames(self, n: int) -> int:
        return n * self.hold + max(0, n - 1) * self.fade


def half_up(x: float) -> int:
    """12.5 -> 13 (Python's round() would give 12)."""
    return int(math.floor(x + 0.5 + 1e-9))


def plan(v: dict, count: int) -> Plan:
    size = SIZES.get(v.get("size") or "")
    if not size:
        fail("Choose the video size.")
    fps = number(v.get("fps"), "Frames per second", minimum=10, maximum=60, integer=True)
    secs = number(v.get("seconds"), "Seconds per photo", minimum=0.5, maximum=60)
    fade = number(v.get("fade"), "Fade seconds", minimum=0, maximum=5)
    if fade > secs:
        fail("The fade cannot be longer than the time each photo is shown.")
    fit = v.get("fit") or FIT
    if fit not in FITS:
        fail("Choose how photos fill the frame.")
    p = Plan(size, int(fps), max(1, half_up(secs * fps)), half_up(fade * fps), fit, bool(v.get("zoom")))
    total = p.frames(count) / p.fps
    if total > MAX_SECONDS:
        fail(f"That slideshow would run {total / 60:.0f} minutes. Keep it under {MAX_SECONDS // 60} minutes "
             "(fewer photos or fewer seconds each).")
    return p


def taken(path: Path) -> datetime:
    """Date taken from EXIF, else the file's modified time."""
    from PIL import Image

    try:
        with Image.open(path) as im:
            ex = im.getexif()
            raw = ex.get_ifd(0x8769).get(0x9003) or ex.get(0x0132)
        if raw:
            return datetime.strptime(str(raw).strip()[:19], "%Y:%m:%d %H:%M:%S")
    except (OSError, ValueError, SyntaxError):
        pass
    return datetime.fromtimestamp(path.stat().st_mtime)


def fitted(img, size: tuple[int, int], fit: str, background=(0, 0, 0), scale: float = 1.0) -> np.ndarray:
    """The photo as a BGR frame of exactly `size` (width, height)."""
    import cv2

    from smallapps_win.images import flatten

    rgb = np.asarray(flatten(img))
    W, H = size
    h, w = rgb.shape[:2]
    k = (min if fit == FIT else max)(W / w, H / h) * scale
    nw, nh = max(1, round(w * k)), max(1, round(h * k))
    pic = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    frame = np.empty((H, W, 3), np.uint8)
    frame[:] = background
    # place the centre of the picture at the centre of the frame, cropping what falls outside
    x0, y0 = (W - nw) // 2, (H - nh) // 2
    sx, sy = max(0, -x0), max(0, -y0)
    dx, dy = max(0, x0), max(0, y0)
    cw, ch = min(nw - sx, W - dx), min(nh - sy, H - dy)
    frame[dy:dy + ch, dx:dx + cw] = pic[sy:sy + ch, sx:sx + cw]
    return frame[:, :, ::-1].copy()      # RGB -> BGR for OpenCV


class Slide:
    """One photo, ready to be drawn at any moment of its time on screen."""

    def __init__(self, img, p: Plan, span: int):
        self.img, self.p, self.span = img, p, max(1, span)
        self.still = None if p.zoom else fitted(img, p.size, p.fit, p.background)
        if p.zoom:  # a larger copy to zoom into, so the zoom stays sharp
            self.big = fitted(img, (round(p.size[0] * (1 + ZOOM)), round(p.size[1] * (1 + ZOOM))), p.fit,
                              p.background)

    def at(self, j: int) -> np.ndarray:
        if self.still is not None:
            return self.still
        import cv2

        W, H = self.p.size
        s = 1 + ZOOM * min(1.0, j / self.span)            # 1.00 -> 1.08 over its time on screen
        bh, bw = self.big.shape[:2]
        cw, ch = bw / s, bh / s                           # the part of the larger copy that fills the frame
        x0, y0 = (bw - cw) / 2, (bh - ch) / 2
        m = np.array([[W / cw, 0, -x0 * W / cw], [0, H / ch, -y0 * H / ch]], dtype=np.float64)
        return cv2.warpAffine(self.big, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def frames(images: list, p: Plan):
    """Every frame of the slideshow, in order (a generator: only two photos are in memory at a time)."""
    n = len(images)
    span = p.hold + 2 * p.fade
    cur = Slide(images[0], p, span)
    for i in range(n):
        start = p.fade if i else 0          # frames of this photo already shown in the fade-in
        for k in range(p.hold):
            yield cur.at(start + k)
        if i == n - 1:
            break
        nxt = Slide(images[i + 1], p, span)
        for k in range(p.fade):
            a = (k + 1) / (p.fade + 1)       # never fully one or the other inside the fade
            yield np.rint(cur.at(start + p.hold + k) * (1 - a) + nxt.at(k) * a).astype(np.uint8)
        cur = nxt


def _ascii_dir(folder: Path) -> Path | None:
    """A folder OpenCV can write in: the chosen one if its path is plain ASCII, else its Windows short (8.3)
    name, else the temporary folder. OpenCV's video writer cannot open other paths on Windows."""
    if str(folder).isascii():
        return folder
    if os.name == "nt":
        try:
            import ctypes

            buf = ctypes.create_unicode_buffer(32768)
            if ctypes.windll.kernel32.GetShortPathNameW(str(folder), buf, 32768) and buf.value.isascii():
                return Path(buf.value)
        except Exception:  # noqa: BLE001
            pass
    tmp = Path(tempfile.gettempdir())
    return tmp if str(tmp).isascii() else None


def write_video(images: list, p: Plan, out: Path, fmt: str = "MP4", progress=None) -> tuple[Path, int]:
    """Write the video to `out` (never replacing a file). Returns (path, frames written)."""
    import cv2

    ext, codec = FORMATS[fmt]
    dest = unique_path(out)
    work = _ascii_dir(dest.parent)
    if work is None:
        fail("OpenCV cannot write videos to this folder's name on Windows. Choose a folder whose path has "
             "English letters only, such as C:\\Videos.")
    tmp = work / f"slideshow-{uuid.uuid4().hex[:12]}{ext}"
    writer = cv2.VideoWriter(str(tmp), cv2.VideoWriter_fourcc(*codec), float(p.fps), p.size)
    if not writer.isOpened():
        writer.release()
        remove_partial(tmp)
        fail(f"This computer's video library could not start a {fmt} file. Try the other format.")
    count = 0
    try:
        for f in frames(images, p):
            writer.write(f)
            count += 1
            if progress and count % 50 == 0:
                progress(count)
    except BaseException:
        writer.release()
        remove_partial(tmp)
        raise
    writer.release()
    try:
        cap = cv2.VideoCapture(str(tmp))
        ok = cap.isOpened() and cap.read()[0]
        cap.release()
        if not ok or tmp.stat().st_size == 0:
            fail("The video could not be written (the file came out empty). Try the other format or another folder.")
        if tmp.parent == dest.parent:
            move_no_replace(tmp, dest)
        else:  # written in the temporary folder: copy next to the chosen name, then put it in place
            part = unique_path(dest.with_name(dest.name + ".part"))
            shutil.copyfile(tmp, part)
            try:
                move_no_replace(part, dest)
            finally:
                remove_partial(part)
    except FileExistsError:
        fail(f"A file named {dest.name} appeared while the video was made. Run again.")
    except OSError as e:
        fail(write_error_message(dest, e))
    finally:
        remove_partial(tmp)
    return dest, count
