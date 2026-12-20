"""Crop photos to an exact passport / visa photo size, ready to upload or print.

The crop keeps the photo's proportions (nothing is stretched) and is saved at the exact pixel
size for the chosen print size and DPI, for example 35×45 mm at 300 DPI = 413×531 pixels.
There is no face detection: the zoom and the up/down position choose the part to keep, so
check the head size against the rule shown for each size before you print or upload.
"""
from __future__ import annotations

import io

from smallapps_win.images import flatten, open_image

MM_PER_INCH = 25.4
# width mm, height mm, head-size rule (chin to top of head)
SIZES = {
    "35×45 mm (Pakistan, UK, Schengen, India passport)": (35, 45,
                                                          "head 29–36 mm by country (UK 29–34, Schengen 32–36)"),
    "2×2 in / 51×51 mm (USA passport and visa, India visa)": (50.8, 50.8, "head 25–35 mm (1 to 1⅜ in)"),
    "50×70 mm (Canada passport)": (50, 70, "head 31–36 mm"),
    "33×48 mm (China visa)": (33, 48, "head 28–33 mm"),
}
QUALITIES = [95, 90, 85, 80, 75, 70, 65, 60, 55, 50, 45, 40, 35, 30]


def to_8bit(img):
    if img.mode in ("I;16", "I;16L", "I;16B", "I;16N", "I"):
        return img.convert("I").point(lambda v: v * (255 / 65535)).convert("L")
    return img


def px(mm: float, dpi: int) -> int:
    return int(mm * dpi / MM_PER_INCH + 0.5)


def crop_box(W: int, H: int, w: float, h: float, zoom: float = 100, vpos: float = 50) -> tuple[int, int, int, int]:
    """Box of shape w:h inside a W×H photo. zoom 100 = the largest such box, 200 = half as wide.
    vpos 0 keeps the top of the photo, 50 the middle, 100 the bottom; the box is centred across."""
    if W * h > H * w:  # photo wider than the shape: full height
        cw, ch = H * w / h, H
    else:
        cw, ch = W, W * h / w
    cw, ch = cw * 100 / zoom, ch * 100 / zoom
    cw, ch = max(1, min(W, int(cw + 0.5))), max(1, min(H, int(ch + 0.5)))
    x = (W - cw) // 2
    y = int((H - ch) * vpos / 100 + 0.5)
    return x, y, x + cw, y + ch


def make(img, size: tuple[float, float], dpi: int, zoom: float, vpos: float):
    """(photo at the exact pixel size, True if it had to be enlarged)."""
    from PIL import Image

    img = flatten(to_8bit(img))
    out_px = (px(size[0], dpi), px(size[1], dpi))
    box = crop_box(img.width, img.height, size[0], size[1], zoom, vpos)
    crop = img.crop(box)
    return crop.resize(out_px, Image.Resampling.LANCZOS), crop.width < out_px[0]


def jpeg_bytes(img, dpi: int, max_kb: int) -> tuple[bytes, int]:
    """JPEG data at the best quality that fits max_kb (0 = no limit). Returns (data, quality)."""
    data, q = b"", QUALITIES[0]
    for q in QUALITIES:
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=q, optimize=True, dpi=(dpi, dpi))
        data = buf.getvalue()
        if not max_kb or len(data) <= max_kb * 1024:
            return data, q
    return data, q


def load(path):
    return open_image(path)
