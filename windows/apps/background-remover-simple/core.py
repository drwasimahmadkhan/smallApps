"""Background Remover (simple) core: take a plain, even background out of photos (product shots, logos,
signatures, ID photos against a wall).

How it works, for each picture:
1. The background colour is the median colour of the outer border (2 % of the width or height, at least
   2 pixels). If the border pixels differ a lot from that colour the background is not plain, and the table
   says so (the result may then be poor).
2. Every pixel within the tolerance of that colour counts as background. Tolerance is a distance in RGB
   (0 = exactly the same colour, 100 = up to a quarter of the way from black to white in every channel).
3. With "only background that touches the edges" (the default), only areas of background colour connected to
   the border are removed, so a white shirt or the white of an eye inside the subject stays.
4. The edge can be softened by a few pixels so the cut-out does not look jagged.

This is colour keying, not AI: it cannot separate a person from a busy or patterned background.
Output is a PNG with transparency, or the background painted in a colour of your choice.
"""
from __future__ import annotations

import re

import numpy as np

from smallapps_win.spec import fail, number

TRANSPARENT = "Transparent (PNG)"
REPLACE = ["Transparent (PNG)", "White", "Light blue (ID photos)", "Custom colour below"]
NAMED = {"White": (255, 255, 255), "Light blue (ID photos)": (173, 216, 230)}
OUT_NAME = "No background"
MAX_PIXELS = 60_000_000


def hex_colour(value) -> tuple[int, int, int]:
    s = str(value or "").strip().lstrip("#")
    if re.fullmatch(r"[0-9a-fA-F]{3}", s):
        s = "".join(c * 2 for c in s)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", s):
        fail("Type the custom colour as a hex code like #FFFFFF (white) or #0000FF (blue).")
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def options(v: dict) -> dict:
    tol = number(v.get("tolerance"), "Tolerance", minimum=0, maximum=100)
    feather = number(v.get("feather"), "Soften edge", minimum=0, maximum=10, integer=True)
    fill = v.get("fill") or TRANSPARENT
    if fill not in REPLACE:
        fail("Choose what to put in place of the background.")
    colour = None
    if fill == "Custom colour below":
        colour = hex_colour(v.get("colour"))
    elif fill in NAMED:
        colour = NAMED[fill]
    return {"tolerance": tol, "feather": feather, "edges_only": bool(v.get("edges_only", True)), "colour": colour}


def border_pixels(rgb: np.ndarray) -> np.ndarray:
    h, w = rgb.shape[:2]
    bw = max(2, int(round(min(h, w) * 0.02)))
    bw = min(bw, max(1, min(h, w) // 2))
    return np.concatenate([rgb[:bw].reshape(-1, 3), rgb[-bw:].reshape(-1, 3),
                           rgb[:, :bw].reshape(-1, 3), rgb[:, -bw:].reshape(-1, 3)])


def remove(img, tolerance: float, edges_only: bool = True, feather: int = 1, colour=None):
    """(new image, background colour (r, g, b), share of pixels removed 0..1, warning or '')."""
    import cv2
    from PIL import Image

    from smallapps_win.images import to_8bit

    if img.width * img.height > MAX_PIXELS:
        raise ValueError("picture is too large (over 60 megapixels)")
    if img.width < 3 or img.height < 3:
        raise ValueError("picture is too small")
    img = to_8bit(img)  # 16-bit scans would otherwise turn white
    had_alpha = img.mode in ("RGBA", "LA", "PA") or (img.mode == "P" and "transparency" in img.info)
    rgba = np.array(img.convert("RGBA"), dtype=np.uint8)
    border = border_pixels(rgba[:, :, :3].astype(np.float32))
    bg = np.median(border, axis=0)
    spread = float(np.percentile(np.sqrt(((border - bg) ** 2).sum(axis=1)), 90))
    limit = tolerance / 100.0 * 64.0 * np.sqrt(3.0)   # 100 -> 64 levels in every channel
    dist2 = np.zeros(rgba.shape[:2], np.float32)       # squared distance, one channel at a time (less memory)
    for c in range(3):
        dist2 += (rgba[:, :, c].astype(np.float32) - np.float32(bg[c])) ** 2
    mask = (dist2 <= np.float32(limit * limit)).astype(np.uint8)
    if had_alpha:
        mask[rgba[:, :, 3] == 0] = 1                  # already transparent counts as background
    if edges_only:
        n, labels = cv2.connectedComponents(mask, connectivity=4)
        edge_labels = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
        edge_labels = edge_labels[edge_labels != 0]
        mask = np.isin(labels, edge_labels).astype(np.uint8) if len(edge_labels) else np.zeros_like(mask)
    removed = float(mask.mean())
    alpha = np.where(mask == 1, 0, 255).astype(np.float32)
    if feather:
        k = 2 * feather + 1
        soft = cv2.GaussianBlur(alpha, (k, k), feather / 2.0 + 0.3)
        alpha = np.minimum(alpha, soft)               # soften inwards only: background stays fully clear
    if had_alpha:
        alpha = np.minimum(alpha, rgba[:, :, 3].astype(np.float32))
    a8 = np.clip(np.rint(alpha), 0, 255).astype(np.uint8)
    warn = ""
    if spread > max(limit, 20.0):
        warn = "the border is not one plain colour, so some background may remain"
    elif removed < 0.01:
        warn = "almost nothing matched the background colour; try a higher tolerance"
    elif removed > 0.97:
        warn = "almost everything was removed; try a lower tolerance"
    if colour is None:
        rgba[:, :, 3] = a8
        out = Image.fromarray(rgba, "RGBA")
    else:
        a = (a8.astype(np.float32) / 255.0)[:, :, None]
        fill = np.array(colour, dtype=np.float32)[None, None, :]
        mixed = rgba[:, :, :3].astype(np.float32) * a + fill * (1 - a)
        out = Image.fromarray(np.clip(np.rint(mixed), 0, 255).astype(np.uint8), "RGB")
    if "icc_profile" in img.info:
        out.info["icc_profile"] = img.info["icc_profile"]
    if "dpi" in img.info:
        out.info["dpi"] = img.info["dpi"]
    return out, tuple(int(round(c)) for c in bg), removed, warn
