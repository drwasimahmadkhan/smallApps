"""
Slide extractor engine.

Pulls every distinct still image out of a slideshow-style video.

How it works (two passes over the video, built on OpenCV + its bundled FFmpeg):

Pass 1 - analysis
  * Frames are sampled (about 10 per second) and shrunk to a small, slightly
    blurred thumbnail.  Each sample is compared with the sample ~0.25 s earlier.
    If they are nearly identical the sample is "still"; cuts, fades, slides and
    zooms are not.
  * A run of still samples that lasts at least `min_seconds` becomes a
    candidate image.  Inside the run the frame closest to the run's median is
    chosen (ties broken by sharpness), so half-faded or blurry frames at the
    edges of a run are never picked.

Clean-up
  * Neighbouring candidates that are really the same picture are merged.
  * "Blend" frames left over from very slow cross-fades or fades through black
    are detected (frame = a*prev + (1-a)*next) and dropped.
  * Blank screens (solid black/white) can be skipped.
  * Repeated images anywhere in the video can be removed; the sharpest copy wins.

Pass 2 - export
  * The video is read again and only the chosen frames are decoded at full
    resolution and saved (PNG lossless or high quality JPG).
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import threading
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, List, Optional

import cv2
import numpy as np

ProgressFn = Callable[[float, str], None]

THUMB_W = 96          # analysis thumbnail width (px)
SHARP_W = 320         # width used to score sharpness
STILL_WINDOW_S = 0.25 # compare each sample with the one this many seconds earlier


@dataclass
class Settings:
    sensitivity: int = 5            # 1 (only big changes) .. 10 (tiny changes count)
    min_seconds: float = 0.3        # an image must stay on screen at least this long
    remove_duplicates: bool = True  # drop images that appear again later
    skip_blank: bool = True         # drop solid black / white / single-colour screens
    image_format: str = "png"       # "png" or "jpg"
    jpg_quality: int = 95
    analysis_fps: float = 10.0

    @property
    def threshold(self) -> float:
        """Mean absolute difference (0-255) that counts as 'a different picture'."""
        s = min(10, max(1, int(self.sensitivity)))
        return 12.0 * (0.75 ** (s - 1))   # s=1 -> 12.0, s=5 -> 3.8, s=10 -> 0.9


@dataclass
class Candidate:
    frame_index: int
    start_s: float
    end_s: float
    thumb: np.ndarray          # float32 median thumbnail of the run
    sharpness: float
    keep: bool = True
    note: str = ""

    @property
    def duration(self) -> float:
        return self.end_s - self.start_s


@dataclass
class Result:
    saved_files: List[str] = field(default_factory=list)
    candidates: List[Candidate] = field(default_factory=list)
    dropped: dict = field(default_factory=dict)
    video_seconds: float = 0.0
    cancelled: bool = False


class Cancelled(Exception):
    pass


class WriteError(Exception):
    """An image could not be saved (disk full, folder gone, no permission...)."""

    def __init__(self, path: str, error: OSError):
        super().__init__(str(error))
        self.path, self.error = path, error


# --------------------------------------------------------------------------- #
# Video opening helpers (Windows paths with Urdu/Unicode characters etc.)
# --------------------------------------------------------------------------- #

def _short_path_windows(path: str) -> Optional[str]:
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        fn = ctypes.windll.kernel32.GetShortPathNameW
        fn.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
        fn.restype = wintypes.DWORD
        buf = ctypes.create_unicode_buffer(32768)
        if fn(path, buf, 32768):
            return buf.value
    except Exception:
        pass
    return None


class _VideoSource:
    """Opens a video even when its path has non-ASCII characters."""

    def __init__(self, path: str):
        self.path = path
        self._tmp: Optional[str] = None
        self.open_path = self._resolve()

    def _try(self, p: str) -> bool:
        cap = cv2.VideoCapture(p)
        ok = cap.isOpened()
        cap.release()
        return ok

    def _resolve(self) -> str:
        if not os.path.isfile(self.path):
            raise FileNotFoundError(f"Video file not found: {self.path}")
        if self._try(self.path):
            return self.path
        sp = _short_path_windows(self.path)
        if sp and self._try(sp):
            return sp
        # last resort: copy to an ASCII-only temp path
        ext = os.path.splitext(self.path)[1] or ".mp4"
        fd, tmp = tempfile.mkstemp(suffix=ext, prefix="v2i_")
        os.close(fd)
        self._tmp = tmp
        try:
            shutil.copyfile(self.path, tmp)
            if self._try(tmp):
                return tmp
        except BaseException:
            self.close()  # the caller never gets this object, so the temporary copy must go now
            raise
        self.close()
        raise RuntimeError("This video could not be opened. Is it a normal video file "
                           "(mp4, avi, mkv, mov, wmv, webm)?")

    def capture(self) -> cv2.VideoCapture:
        return cv2.VideoCapture(self.open_path)

    def close(self):
        if self._tmp and os.path.exists(self._tmp):
            try:
                os.remove(self._tmp)
            except OSError:
                pass


def _imwrite_unicode(path: str, img: np.ndarray, fmt: str, quality: int) -> None:
    """cv2.imwrite cannot handle non-ASCII paths on Windows; encode then write."""
    if fmt == "jpg":
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, int(quality)])
    else:
        ok, buf = cv2.imencode(".png", img, [cv2.IMWRITE_PNG_COMPRESSION, 3])
    if not ok:
        raise RuntimeError("Could not encode image")
    # Written through a .part file, so a full disk never leaves a half image behind.
    tmp = path + ".part"
    try:
        with open(tmp, "wb") as f:
            f.write(buf.tobytes())
        os.replace(tmp, path)
    except OSError as e:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise WriteError(path, e) from e


def _make_folder(out_dir: str) -> None:
    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError as e:
        raise WriteError(out_dir, e) from e


def clock(seconds: float) -> str:
    """mm:ss.ss for the table, rounded first so 59.996 s shows as 01:00.00 (not 00:60.00)."""
    cs = int(round(max(0.0, seconds) * 100))
    m, rest = divmod(cs, 6000)
    return f"{m:02d}:{rest // 100:02d}.{rest % 100:02d}"


# --------------------------------------------------------------------------- #
# Small image maths
# --------------------------------------------------------------------------- #

def _thumb(frame: np.ndarray) -> np.ndarray:
    h, w = frame.shape[:2]
    th = max(8, int(round(THUMB_W * h / max(1, w))))
    small = cv2.resize(frame, (THUMB_W, th), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    return gray.astype(np.float32)


def _sharpness(frame: np.ndarray) -> float:
    h, w = frame.shape[:2]
    sh = max(8, int(round(SHARP_W * h / max(1, w))))
    g = cv2.cvtColor(cv2.resize(frame, (SHARP_W, sh), interpolation=cv2.INTER_AREA),
                     cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(g, cv2.CV_32F).var())


def _diff(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.mean(np.abs(a - b)))


def _is_blend(c: np.ndarray, a: np.ndarray, b: np.ndarray, noise: float) -> bool:
    """True if c looks like a cross-fade mix of a and b (c ~= t*a + (1-t)*b)."""
    ab = a - b
    denom = float(np.sum(ab * ab))
    if denom < 1e-6:
        return False
    t = float(np.sum((c - b) * ab)) / denom
    if not (0.08 < t < 0.92):
        return False
    resid = float(np.mean(np.abs(c - (t * a + (1 - t) * b))))
    # must be explained by the mix far better than by either picture alone
    return resid < max(noise, 0.25 * min(_diff(c, a), _diff(c, b)))


def _is_dimmed(c: np.ndarray, a: np.ndarray, noise: float) -> bool:
    """True if c looks like a faded-to-black version of a (c ~= t*a)."""
    denom = float(np.sum(a * a))
    if denom < 1e-6:
        return False
    t = float(np.sum(c * a)) / denom
    if not (0.08 < t < 0.92):
        return False
    resid = float(np.mean(np.abs(c - t * a)))
    return resid < max(noise, 0.25 * _diff(c, a))


def _is_blank(t: np.ndarray) -> bool:
    return float(np.std(t)) < 3.0


# --------------------------------------------------------------------------- #
# Main entry point
# --------------------------------------------------------------------------- #

def extract_images(video_path: str,
                   out_dir: str,
                   settings: Optional[Settings] = None,
                   progress: Optional[ProgressFn] = None,
                   cancel_event: Optional[threading.Event] = None) -> Result:
    settings = settings or Settings()
    progress = progress or (lambda f, m: None)
    thr = settings.threshold
    noise = max(0.6, thr * 0.35)

    def check_cancel():
        if cancel_event is not None and cancel_event.is_set():
            raise Cancelled()

    src = _VideoSource(video_path)
    result = Result()
    try:
        cap = src.capture()
        fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
        if not fps or fps != fps or fps > 1000:
            fps = 25.0
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        step = max(1, int(round(fps / max(0.5, settings.analysis_fps))))
        sample_dt = step / fps
        k = max(1, int(round(STILL_WINDOW_S / sample_dt)))
        min_samples = max(2, int(np.ceil(settings.min_seconds / sample_dt)))

        # ---------------- pass 1: analysis ----------------
        progress(0.0, "Analysing video...")
        history: deque = deque(maxlen=k + 1)     # recent thumbnails
        run: list = []                            # (idx, t, thumb, sharp) of current still run
        candidates: List[Candidate] = []

        def close_run():
            if len(run) >= min_samples:
                thumbs = np.stack([r[2] for r in run])
                med = np.median(thumbs, axis=0)
                d = np.array([_diff(t, med) for t in thumbs])
                ok = d <= d.min() + 0.5
                sharp = np.array([r[3] for r in run])
                sharp_ok = np.where(ok, sharp, -1.0)
                best = int(np.argmax(sharp_ok))
                candidates.append(Candidate(frame_index=run[best][0],
                                            start_s=run[0][1], end_s=run[-1][1] + sample_dt,
                                            thumb=med.astype(np.float32),
                                            sharpness=float(sharp[best])))
            run.clear()

        idx = -1
        while True:
            if not cap.grab():
                break
            idx += 1
            if idx % step:
                continue
            ok, frame = cap.retrieve()
            if not ok or frame is None:
                continue
            t_s = idx / fps
            th = _thumb(frame)
            history.append(th)
            still = len(history) > k and _diff(th, history[0]) < thr
            if still and run and _diff(th, run[0][2]) >= thr * 1.5:
                # slow drift (pan/zoom/very slow fade) - start over
                close_run()
            if still:
                run.append((idx, t_s, th, _sharpness(frame)))
            else:
                close_run()
            if (idx // step) % 25 == 0:
                check_cancel()
                frac = (idx / total) if total else 0.0
                progress(min(0.85, 0.85 * frac),
                         f"Analysing... {t_s:,.0f}s  |  {len(candidates)} images found so far")
        close_run()
        cap.release()
        result.video_seconds = (idx + 1) / fps if idx >= 0 else 0.0

        # account for the k-sample delay before a run is recognised as still
        for c in candidates:
            c.start_s = max(0.0, c.start_s - k * sample_dt)

        # ---------------- clean-up ----------------
        dropped = {"merged": 0, "transition": 0, "blank": 0, "repeat": 0}

        # 1) merge neighbours that are the same picture
        merged: List[Candidate] = []
        for c in candidates:
            if merged and _diff(c.thumb, merged[-1].thumb) < thr:
                prev = merged[-1]
                if c.sharpness > prev.sharpness:
                    prev.frame_index, prev.sharpness = c.frame_index, c.sharpness
                prev.end_s = c.end_s
                dropped["merged"] += 1
            else:
                merged.append(c)

        # 2) blank screens
        if settings.skip_blank:
            kept = []
            for c in merged:
                if _is_blank(c.thumb):
                    dropped["blank"] += 1
                else:
                    kept.append(c)
            merged = kept

        # 3) leftover cross-fade / fade-to-black frames
        changed = True
        while changed and len(merged) >= 2:
            changed = False
            for i, c in enumerate(merged):
                a = merged[i - 1].thumb if i > 0 else None
                b = merged[i + 1].thumb if i + 1 < len(merged) else None
                trans = False
                if a is not None and b is not None and _is_blend(c.thumb, a, b, noise):
                    trans = True
                elif a is not None and _is_dimmed(c.thumb, a, noise) and c.duration < 2.0:
                    trans = True
                elif b is not None and _is_dimmed(c.thumb, b, noise) and c.duration < 2.0:
                    trans = True
                if trans:
                    del merged[i]
                    dropped["transition"] += 1
                    changed = True
                    break

        # 4) repeated images anywhere in the video
        final: List[Candidate] = []
        if settings.remove_duplicates:
            for c in merged:
                twin = next((f for f in final if _diff(c.thumb, f.thumb) < thr), None)
                if twin is None:
                    final.append(c)
                else:
                    dropped["repeat"] += 1
                    if c.sharpness > twin.sharpness * 1.05:
                        twin.frame_index, twin.sharpness = c.frame_index, c.sharpness
        else:
            final = merged

        result.candidates = final
        result.dropped = dropped
        check_cancel()

        # ---------------- pass 2: export ----------------
        wanted = {c.frame_index: n for n, c in enumerate(final, 1)}
        if not wanted:  # no empty folder is left behind
            progress(1.0, "No images found. Try a higher sensitivity or a smaller minimum time.")
            return result
        _make_folder(out_dir)

        digits = max(3, len(str(len(final))))
        ext = "jpg" if settings.image_format.lower() in ("jpg", "jpeg") else "png"
        saved = {}
        cap = src.capture()
        last = max(wanted)
        idx = -1
        while idx < last:
            if not cap.grab():
                break
            idx += 1
            if idx in wanted:
                ok, frame = cap.retrieve()
                if not ok or frame is None:
                    continue
                n = wanted[idx]
                c = final[n - 1]
                m, s = divmod(int(c.start_s), 60)
                name = f"image_{n:0{digits}d}_at_{m:02d}m{s:02d}s.{ext}"
                path = os.path.join(out_dir, name)
                _imwrite_unicode(path, frame, ext, settings.jpg_quality)
                saved[n] = path
                progress(0.85 + 0.15 * len(saved) / len(wanted),
                         f"Saving image {len(saved)} of {len(wanted)}")
            if idx % 50 == 0:
                check_cancel()
        cap.release()
        result.saved_files = [saved[n] for n in sorted(saved)]
        progress(1.0, f"Done: {len(result.saved_files)} images saved.")
        return result
    except Cancelled:
        result.cancelled = True
        progress(0.0, "Cancelled.")
        return result
    finally:
        src.close()


# --------------------------------------------------------------------------- #
# Simple mode: one frame every N seconds
# --------------------------------------------------------------------------- #

MAX_FRAMES = 10000


def extract_every(video_path: str, out_dir: str, every_s: float, image_format: str = "png",
                  jpg_quality: int = 95, progress: Optional[ProgressFn] = None,
                  cancel_event: Optional[threading.Event] = None) -> Result:
    """Save the first frame at or after 0 s, every_s, 2*every_s, ... to the end of the video."""
    if not every_s or every_s <= 0:
        raise ValueError("the interval must be greater than 0")
    progress = progress or (lambda f, m: None)
    src = _VideoSource(video_path)
    result = Result()
    try:
        cap = src.capture()
        fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
        if not fps or fps != fps or fps > 1000:
            fps = 25.0
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if total and total / fps / every_s > MAX_FRAMES:
            raise ValueError(f"that would save about {int(total / fps / every_s):,} images; "
                             f"choose a longer interval (at most {MAX_FRAMES:,} images)")
        ext = "jpg" if image_format.lower() in ("jpg", "jpeg") else "png"
        n, idx, next_t = 0, -1, 0.0
        while True:
            if not cap.grab():
                break
            idx += 1
            t_s = idx / fps
            if t_s + 1e-6 < next_t:
                continue
            ok, frame = cap.retrieve()
            if not ok or frame is None:
                continue
            n += 1
            if n > MAX_FRAMES:
                break
            if n == 1:
                _make_folder(out_dir)
            while next_t <= t_s + 1e-6:
                next_t += every_s
            m, sec = divmod(int(t_s), 60)
            path = os.path.join(out_dir, f"image_{n:04d}_at_{m:02d}m{sec:02d}s.{ext}")
            _imwrite_unicode(path, frame, ext, jpg_quality)
            result.saved_files.append(path)
            result.candidates.append(Candidate(frame_index=idx, start_s=t_s, end_s=t_s, thumb=np.zeros(1, np.float32),
                                               sharpness=0.0))
            if cancel_event is not None and cancel_event.is_set():
                raise Cancelled()
            progress(min(0.99, idx / total) if total else 0.5, f"Saved {n} images")
        cap.release()
        result.video_seconds = (idx + 1) / fps if idx >= 0 else 0.0
        progress(1.0, f"Done: {len(result.saved_files)} images saved.")
        return result
    except Cancelled:
        result.cancelled = True
        return result
    finally:
        src.close()
