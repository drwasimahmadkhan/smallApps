"""Resize many images at once."""
from __future__ import annotations

from smallapps_win.spec import fail

MAX_PIXELS = 150_000_000  # about 12,000 x 12,500; bigger results would exhaust memory

MODES = ["Fit inside width × height", "Fill width × height (crop edges)", "Set width (keep shape)",
         "Set height (keep shape)", "Percent of original"]


def new_size(w: int, h: int, mode: str, tw: int, th: int, pct: float, upscale: bool) -> tuple[int, int]:
    if mode == MODES[0]:
        s = min(tw / w, th / h)
    elif mode == MODES[1]:
        return (tw, th)
    elif mode == MODES[2]:
        s = tw / w
    elif mode == MODES[3]:
        s = th / h
    elif mode == MODES[4]:
        s = pct / 100
    else:
        fail(f"Unknown mode {mode}")
    if not upscale:
        s = min(s, 1)
    nw, nh = max(1, round(w * s)), max(1, round(h * s))
    if nw * nh > MAX_PIXELS:
        raise ValueError(f"the result ({nw}×{nh}) would be too large")
    return nw, nh


def resize(img, mode: str, tw: int, th: int, pct: float, upscale: bool):
    from PIL import Image, ImageOps

    if mode == MODES[1]:
        if tw * th > MAX_PIXELS:
            raise ValueError(f"the result ({tw}×{th}) would be too large")
        if not upscale and (img.width < tw or img.height < th):
            s = min(img.width / tw, img.height / th)  # keep the ratio, just smaller
            tw, th = max(1, round(tw * s)), max(1, round(th * s))
        return ImageOps.fit(img, (tw, th), Image.Resampling.LANCZOS)
    size = new_size(img.width, img.height, mode, tw, th, pct, upscale)
    if size == img.size:
        return img.copy()
    if img.mode in ("P", "1"):  # resample in full color so edges stay smooth
        img = img.convert("RGBA" if img.mode == "P" and "transparency" in img.info else "RGB")
    return img.resize(size, Image.Resampling.LANCZOS, reducing_gap=3.0)


def to_8bit(img):
    """16/32-bit grayscale scaled down to 8-bit for JPG/WebP/BMP (a plain convert clips it to white)."""
    if img.mode in ("I;16", "I;16L", "I;16B", "I;16N", "I"):
        return img.convert("I").point(lambda v: v * (255 / 65535)).convert("L")
    return img
