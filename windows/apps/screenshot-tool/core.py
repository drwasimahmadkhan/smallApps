"""Screenshot Tool core: work out which part of the screen to capture, name the file by date and time, save it.

Everything here is pure (no screen needed), so it is tested on any computer. app.py does the Windows part:
reading the screen size, the window in front and the mouse pointer, and grabbing the pixels with Pillow.

Screen coordinates are physical pixels, as Windows uses them: (0, 0) is the top-left of the main screen, and a
second screen to the left or above has negative coordinates.
"""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from smallapps_win.files import need_folder, unique_path
from smallapps_win.spec import Result, fail, human_size, number

MAIN, ALL, WINDOW, REGION, POINTS = ("Whole main screen", "All screens", "Window in front",
                                     "Region (type the numbers)", "Between two mouse points")
MODES = [MAIN, ALL, WINDOW, REGION, POINTS]
FORMATS = {"PNG (sharp, bigger file)": ".png", "JPG (photo-like, smaller)": ".jpg"}
MAX_SIDE = 32768          # bigger than any real desktop (8 screens of 4K side by side is 30,720 wide)
MAX_DELAY = 60
_BAD_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def delay(value) -> int:
    return int(number(value if str(value).strip() else "0", "Delay (seconds)", integer=True, minimum=0,
                      maximum=MAX_DELAY))


def parse_region(text) -> tuple[int, int, int, int]:
    """'100, 200, 800, 600' (left, top, width, height) or '800x600+100+200' -> (left, top, width, height)."""
    s = str(text or "").strip()
    if not s:
        fail("Type the region as left, top, width, height, e.g. 0, 0, 800, 600.")
    m = re.fullmatch(r"(\d+)\s*[xX×]\s*(\d+)\s*([+-]\s*\d+)\s*([+-]\s*\d+)", s)
    if m:
        w, h, left, top = int(m[1]), int(m[2]), int(m[3].replace(" ", "")), int(m[4].replace(" ", ""))
    else:
        parts = [p for p in re.split(r"[,;\s]+", s) if p]
        if len(parts) != 4:
            fail(f'"{s}" is not a region. Type four numbers: left, top, width, height (e.g. 0, 0, 800, 600).')
        left, top, w, h = (int(number(p, n, integer=True)) for p, n in
                           zip(parts, ("Left", "Top", "Width", "Height")))
    if w < 1 or h < 1:
        fail("Width and height must be at least 1 pixel.")
    if w > MAX_SIDE or h > MAX_SIDE or abs(left) > MAX_SIDE or abs(top) > MAX_SIDE:
        fail(f"The region is too big: each number must be at most {MAX_SIDE:,}.")
    return left, top, w, h


def box_from_points(p1: tuple[int, int], p2: tuple[int, int]) -> tuple[int, int, int, int]:
    """Two opposite corners in any order -> (left, top, width, height). Both corner pixels are included."""
    (x1, y1), (x2, y2) = p1, p2
    left, top = min(x1, x2), min(y1, y2)
    w, h = abs(x2 - x1) + 1, abs(y2 - y1) + 1
    if w < 4 or h < 4:
        fail("The two mouse points were almost the same, so there was nothing to capture. Point at one corner, "
             "wait for the first beep, then move to the opposite corner before the second beep.")
    return left, top, w, h


def clip(box: tuple[int, int, int, int], screen: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    """The part of box (left, top, width, height) that is on the screen area (same form). Refused when none."""
    l, t, w, h = box
    sl, st, sw, sh = screen
    r, b = min(l + w, sl + sw), min(t + h, st + sh)
    l, t = max(l, sl), max(t, st)
    if r <= l or b <= t:
        fail(f"That region is off the screen. The screens cover left {sl} to {sl + sw - 1} and top {st} to "
             f"{st + sh - 1}.")
    return l, t, r - l, b - t


def bbox(box: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    """(left, top, width, height) -> (left, top, right, bottom) as Pillow's ImageGrab wants (right/bottom outside)."""
    l, t, w, h = box
    return l, t, l + w, t + h


def clean_prefix(value) -> str:
    p = " ".join(str(value or "").split()).strip()
    if not p:
        return "Screenshot"
    if _BAD_CHARS.search(p):
        fail('The file name start cannot contain < > : " / \\ | ? * (Windows does not allow them).')
    p = p.rstrip(". ")
    if not p or p.split(".")[0].upper() in _RESERVED:
        fail(f'"{value}" is a name Windows keeps for itself. Choose another file name start.')
    if len(p) > 80:
        fail("Keep the file name start under 80 characters.")
    return p


def file_name(prefix: str, when: datetime, ext: str) -> str:
    """'Screenshot 2026-12-17 22-05-09.png': sorts by date and time in Explorer; no ':' (not allowed in names)."""
    return f"{prefix} {when:%Y-%m-%d %H-%M-%S}{ext}"


def plan(v: dict) -> dict:
    """Check every input before anything is captured."""
    mode = v.get("mode")
    if mode not in MODES:
        fail("Choose what to capture.")
    fmt = v.get("format") or next(iter(FORMATS))
    if fmt not in FORMATS:
        fail("Choose PNG or JPG.")
    folder = need_folder(v.get("folder"), "folder to save screenshots in")
    out = {"mode": mode, "ext": FORMATS[fmt], "folder": folder, "prefix": clean_prefix(v.get("prefix")),
           "delay": delay(v.get("delay")), "region": None, "clipboard": bool(v.get("clipboard"))}
    if mode == REGION:
        out["region"] = parse_region(v.get("region"))
    if mode == POINTS and out["delay"] < 2:
        out["delay"] = 3  # time to move the mouse to each corner
    return out


def target(p: dict, screens: dict, window=None, points=None) -> tuple[int, int, int, int]:
    """The area to capture. screens: {'main': box, 'all': box}; window: box of the window in front;
    points: the two mouse corners."""
    mode = p["mode"]
    if mode == MAIN:
        return screens["main"]
    if mode == ALL:
        return screens["all"]
    if mode == WINDOW:
        if window is None:
            fail("No window was found in front. Click the window you want during the delay.")
        return clip(window, screens["all"])
    if mode == REGION:
        return clip(p["region"], screens["all"])
    return clip(box_from_points(*points), screens["all"])


def dib_bytes(img) -> bytes:
    """The picture as a Windows device-independent bitmap (what the clipboard's CF_DIB holds): a BMP file
    without its 14-byte file header."""
    import io

    buf = io.BytesIO()
    img.convert("RGB").save(buf, "BMP")
    data = buf.getvalue()
    if data[:2] != b"BM":
        raise ValueError("not a BMP")
    return data[14:]


def save(img, p: dict, box: tuple[int, int, int, int], when: datetime) -> tuple[Path, Result]:
    """Save the captured picture with a date-and-time name in the chosen folder; never replaces a file."""
    from smallapps_win.images import save_image

    path = unique_path(p["folder"] / file_name(p["prefix"], when, p["ext"]))
    save_image(img.convert("RGB"), path, quality=92, icc_profile=b"")
    size = path.stat().st_size
    l, t, w, h = box
    items = [("Saved", path.name), ("Folder", str(path.parent)), ("Size", f"{img.width} × {img.height} pixels"),
             ("Area", f"left {l}, top {t}, width {w}, height {h}"), ("File size", human_size(size)),
             ("Taken at", when.strftime("%Y-%m-%d %H:%M:%S"))]
    return path, Result(items=items)
