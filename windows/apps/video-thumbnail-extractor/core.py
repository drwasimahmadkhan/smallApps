"""Save one still frame (a thumbnail or poster image) from each of many videos.

The moment can be a time (90, 1:30, 0:01:30.5) or a share of each video's length (10%), so
one setting works for short clips and long films. Very dark frames (fades, black openings)
can be skipped by looking a little further on.
"""
from __future__ import annotations

import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

from smallapps_win.spec import fail

VIDEO_EXT = (".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm", ".m4v", ".flv", ".mpg", ".mpeg", ".3gp", ".ts")
DARK = 16           # average brightness (0-255) below which a frame counts as dark
DARK_TRIES = 8      # look this many steps further for a brighter frame
MAX_COPY = 4 * 1024 ** 3  # unreadable-name fallback copies at most 4 GB


def parse_when(text: str) -> tuple[str, float]:
    """'10%' -> ('percent', 10); '90', '1:30', '0:01:30.5' -> ('seconds', 90.0 / 90.0 / 90.5)."""
    s = (text or "").strip().replace(" ", "")
    if not s:
        fail("Enter when to take the frame, for example 10% or 0:30.")
    m = re.fullmatch(r"(\d+(?:\.\d+)?)%", s)
    if m:
        p = float(m.group(1))
        if p > 100:
            fail("The percentage must be between 0% and 100%.")
        return "percent", p
    m = re.fullmatch(r"(?:(\d+):)?(?:(\d+):)?(\d+(?:\.\d+)?)", s)
    if not m:
        fail(f'"{text}" is not a time. Use seconds (90), minutes:seconds (1:30) or a percentage (10%).')
    a, b, sec = m.groups()
    h, mi = (int(a), int(b)) if b is not None else (0, int(a) if a else 0)
    if (a or b) and float(sec) >= 60:
        fail(f'"{text}": seconds must be below 60 when minutes are given.')
    total = (h * 60 + mi) * 60 + float(sec)
    if total > 48 * 3600:
        fail("The time can be at most 48 hours.")
    return "seconds", total


def target_frame(kind: str, value: float, fps: float, frames: int) -> tuple[int, bool]:
    """(frame index, True if the time was past the end and the last frame is used instead)."""
    if kind == "percent":
        idx = int(frames * value / 100) if frames > 0 else 0
    else:
        idx = int(value * fps + 1e-6)
    if frames > 0 and idx > frames - 1:
        return frames - 1, kind == "seconds"
    return idx, False


def _short_path(path: str) -> str | None:
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        fn = ctypes.windll.kernel32.GetShortPathNameW
        fn.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
        fn.restype = wintypes.DWORD
        buf = ctypes.create_unicode_buffer(32768)
        return buf.value if fn(path, buf, 32768) else None
    except Exception:  # noqa: BLE001 - only a fallback
        return None


def open_video(path: Path):
    """(VideoCapture, temporary copy or None). Names with Urdu or other non-English letters are
    opened through the Windows short name, or a temporary copy if that is not available."""
    import cv2

    for candidate in (str(path), _short_path(str(path))):
        if candidate:
            cap = cv2.VideoCapture(candidate)
            if cap.isOpened():
                return cap, None
            cap.release()
    if path.stat().st_size <= MAX_COPY and not str(path).isascii():
        fd, tmp = tempfile.mkstemp(suffix=path.suffix, prefix="thumb_")
        os.close(fd)
        shutil.copyfile(path, tmp)
        cap = cv2.VideoCapture(tmp)
        if cap.isOpened():
            return cap, tmp
        cap.release()
        os.remove(tmp)
    raise ValueError("could not be opened as a video (damaged, or a format this app cannot read)")


def _read(cap, idx: int):
    import cv2

    cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
    ok, frame = cap.read()
    return frame if ok and frame is not None else None


def grab(path: Path, kind: str, value: float, skip_dark: bool):
    """(RGB PIL image, time in seconds, video length in seconds, note)."""
    import cv2
    from PIL import Image

    cap, tmp = open_video(path)
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
        if not fps or fps != fps or fps > 1000:
            fps = 25.0
        frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        length = frames / fps if frames > 0 else 0.0
        idx, past_end = target_frame(kind, value, fps, frames)
        notes = [f"the video is only {length:.1f} s long; used its last frame"] if past_end else []
        if frames <= 0 and kind == "percent":
            notes.append("the video does not report its length; used the first frame")
        frame = _read(cap, idx)
        if frame is None and idx > 0:  # some files report more frames than they hold
            idx, frame = 0, _read(cap, 0)
            notes.append("could not jump to that moment; used the first frame")
        if frame is None:
            raise ValueError("no picture could be read from this video")
        if skip_dark and frame.mean() < DARK:
            step = max(1, int(fps)) if frames <= 0 else max(1, min(int(fps), frames // (DARK_TRIES * 2) or 1))
            for k in range(1, DARK_TRIES + 1):
                j = idx + k * step
                if frames > 0 and j >= frames:
                    break
                f2 = _read(cap, j)
                if f2 is None:
                    break
                if f2.mean() >= DARK:
                    notes.append(f"skipped a dark frame; moved on {(j - idx) / fps:.1f} s")
                    idx, frame = j, f2
                    break
            else:
                notes.append("every frame tried was dark")
        img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        return img, idx / fps, length, "; ".join(notes)
    except cv2.error as e:
        raise ValueError(f"the video could not be decoded ({str(e).strip().splitlines()[-1][:80]})") from e
    finally:
        cap.release()
        if tmp:
            try:
                os.remove(tmp)
            except OSError:
                pass


def find_videos(files: list[Path], folder: str, recursive: bool) -> list[Path]:
    out = []
    for p in files:
        if p.suffix.lower() not in VIDEO_EXT:
            fail(f"{p.name} is not a video file ({', '.join(e.lstrip('.') for e in VIDEO_EXT)}).")
        out.append(p)
    f = (folder or "").strip().strip('"')
    if f:
        d = Path(f)
        if not d.is_dir():
            fail(f"Folder not found: {d}")
        it = d.rglob("*") if recursive else d.iterdir()
        out += sorted((p for p in it if p.is_file() and p.suffix.lower() in VIDEO_EXT), key=lambda p: str(p).lower())
    seen, uniq = set(), []
    for p in out:
        k = str(p.resolve()).lower()
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    return uniq


def clock(seconds: float) -> str:
    m, s = divmod(seconds, 60)
    h, m = divmod(int(m), 60)
    return f"{h}:{m:02d}:{s:04.1f}" if h else f"{m}:{s:04.1f}"
