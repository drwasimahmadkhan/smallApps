"""Resize many images at once."""
from __future__ import annotations

from smallapps_win.spec import fail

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
    return max(1, round(w * s)), max(1, round(h * s))


def resize(img, mode: str, tw: int, th: int, pct: float, upscale: bool):
    from PIL import Image, ImageOps

    if mode == MODES[1]:
        if not upscale and (img.width < tw or img.height < th):
            s = min(img.width / tw, img.height / th)  # keep the ratio, just smaller
            tw, th = max(1, round(tw * s)), max(1, round(th * s))
        return ImageOps.fit(img, (tw, th), Image.Resampling.LANCZOS)
    size = new_size(img.width, img.height, mode, tw, th, pct, upscale)
    if size == img.size:
        return img.copy()
    return img.resize(size, Image.Resampling.LANCZOS, reducing_gap=3.0)
