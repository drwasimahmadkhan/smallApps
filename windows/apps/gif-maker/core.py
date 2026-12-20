"""Make an animated GIF from a series of images (frames).

Every frame is fitted onto one canvas the size of the first frame (scaled down to the chosen
width), keeping its shape; uncovered edges are white. GIF stores delays in hundredths of a
second, so delays are rounded to 10 ms. Each frame gets its own 256-colour palette.
"""
from __future__ import annotations

import re
from pathlib import Path

from smallapps_win.images import flatten, open_image
from smallapps_win.spec import fail

ORDERS = ["By file name (frame2 before frame10)", "In the order picked"]
MAX_FRAMES = 1000
MAX_PIXEL_FRAMES = 150_000_000  # width × height × frames, keeps memory use reasonable
MAX_WIDTH = 2000


def natural_key(p: Path):
    """'frame10.png' sorts after 'frame2.png' (numbers compared as numbers, case ignored)."""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", p.name)] + [str(p).lower()]


def to_8bit(img):
    if img.mode in ("I;16", "I;16L", "I;16B", "I;16N", "I"):
        return img.convert("I").point(lambda v: v * (255 / 65535)).convert("L")
    return img


def canvas_size(w: int, h: int, max_width: int) -> tuple[int, int]:
    if max_width and w > max_width:
        return max_width, max(1, int(h * max_width / w + 0.5))
    return w, h


def fit(img, size: tuple[int, int]):
    """img scaled to fit inside size (never cropped), centred on white."""
    from PIL import Image

    img = flatten(to_8bit(img))
    W, H = size
    if img.size != size:
        s = min(W / img.width, H / img.height)
        w, h = max(1, int(img.width * s + 0.5)), max(1, int(img.height * s + 0.5))
        img = img.resize((w, h), Image.Resampling.LANCZOS)
        bg = Image.new("RGB", size, (255, 255, 255))
        bg.paste(img, ((W - w) // 2, (H - h) // 2))
        img = bg
    return img


def plan(count: int, size: tuple[int, int], bounce: bool) -> int:
    frames = count * 2 - 2 if bounce and count > 2 else count
    if frames > MAX_FRAMES:
        fail(f"That makes {frames} frames; {MAX_FRAMES} is the most one GIF can have here.")
    if size[0] * size[1] * frames > MAX_PIXEL_FRAMES:
        fail("The GIF would be too large. Choose a smaller width or fewer frames.")
    return frames


def make_gif(paths: list[Path], dest: Path, delay_ms: int, plays: int, max_width: int, bounce: bool):
    """Write the GIF. Returns (size, frame count, skipped [(name, reason)])."""
    from PIL import Image, ImageOps

    frames, skipped, size = [], [], None
    for p in paths:
        try:
            img = open_image(p, upright=False)
        except ValueError as e:
            skipped.append((p.name, str(e)))
            continue
        if getattr(img, "n_frames", 1) > 1:
            skipped.append((p.name, "already an animation (a GIF made earlier?)"))
            continue
        img = ImageOps.exif_transpose(img)  # phone photos the right way up
        if size is None:
            size = canvas_size(img.width, img.height, max_width)
            plan(len(paths), size, bounce)
        frames.append(fit(img, size).quantize(256, method=Image.Quantize.MEDIANCUT,
                                              dither=Image.Dither.FLOYDSTEINBERG))
    if len(frames) < 2:
        fail("A GIF needs at least 2 readable images." + (f" Unreadable: {', '.join(n for n, _ in skipped)}."
                                                         if skipped else ""))
    if bounce and len(frames) > 2:
        frames = frames + frames[-2:0:-1]
    kw = {"save_all": True, "append_images": frames[1:], "duration": delay_ms, "disposal": 1, "optimize": False}
    if plays == 0:
        kw["loop"] = 0          # forever
    elif plays > 1:
        kw["loop"] = plays - 1  # the GIF loop count is the number of repeats after the first play
    tmp = dest.with_name(dest.name + ".part")
    try:
        frames[0].save(tmp, "GIF", **kw)
        tmp.replace(dest)
    except OSError as e:
        tmp.unlink(missing_ok=True)
        fail(f"Cannot write {dest}: {e.strerror or e}. Choose another place.")
    return size, len(frames), skipped


def stored_frames(path: Path) -> int:
    """Frames in the saved file: identical frames in a row are stored once with their delays added."""
    from PIL import Image

    with Image.open(path) as im:
        return getattr(im, "n_frames", 1)
