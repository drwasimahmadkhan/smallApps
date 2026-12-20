"""Stamp a text or logo watermark on many photos.

The watermark is sized as a share of each photo's width, so it looks the same on a
small phone picture and a large camera photo. Opacity lets the photo show through.
"""
from __future__ import annotations

from smallapps_win.images import open_image
from smallapps_win.spec import fail

KINDS = ["Text", "Logo image"]
POSITIONS = ["Bottom right", "Bottom left", "Top right", "Top left", "Centre", "Tiled across the photo"]
COLOURS = {
    "White with a dark outline": ((255, 255, 255), (0, 0, 0)),
    "Black with a light outline": ((0, 0, 0), (255, 255, 255)),
    "White": ((255, 255, 255), None),
    "Black": ((0, 0, 0), None),
}
MAX_TEXT = 200


def to_8bit(img):
    """16/32-bit grayscale scaled to 8-bit (a plain convert clips everything above 255 to white)."""
    if img.mode in ("I;16", "I;16L", "I;16B", "I;16N", "I"):
        return img.convert("I").point(lambda v: v * (255 / 65535)).convert("L")
    return img


def place(W: int, H: int, w: int, h: int, position: str, margin: int) -> tuple[int, int]:
    """Top-left corner for a w×h mark on a W×H photo, `margin` pixels from the edges."""
    right, bottom = W - w - margin, H - h - margin
    return {
        "Bottom right": (right, bottom),
        "Bottom left": (margin, bottom),
        "Top right": (right, margin),
        "Top left": (margin, margin),
    }.get(position, ((W - w) // 2, (H - h) // 2))


def tile_spots(W: int, H: int, w: int, h: int) -> list[tuple[int, int]]:
    """Brick pattern covering the photo: gaps of half a mark, every other row shifted by half."""
    gx, gy = max(1, w // 2), max(1, h)
    spots = []
    y, row = gy // 2, 0
    while y < H:
        x = (gx // 2) - ((w + gx) // 2 if row % 2 else 0)
        while x < W:
            if x + w > 0:
                spots.append((x, y))
            x += w + gx
        y += h + gy
        row += 1
    return spots


def font(size: int):
    from PIL import ImageFont

    for name in ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def text_mark(text: str, width: int, max_height: int, colour: str):
    """RGBA image of the text, about `width` pixels wide (smaller if it would be too tall)."""
    from PIL import Image, ImageDraw

    fill, outline = COLOURS[colour]
    probe = font(100)
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    l, t, r, b = d.textbbox((0, 0), text, font=probe)
    if r - l <= 0:
        raise ValueError("the watermark text has no visible characters")
    size = max(6, min(int(100 * width / (r - l)), int(100 * max_height / max(1, b - t))))
    f = font(size)
    stroke = max(1, size // 18) if outline else 0
    l, t, r, b = d.textbbox((0, 0), text, font=f, stroke_width=stroke)
    mark = Image.new("RGBA", (max(1, r - l), max(1, b - t)), (0, 0, 0, 0))
    ImageDraw.Draw(mark).text((-l, -t), text, font=f, fill=fill + (255,), stroke_width=stroke,
                              stroke_fill=(outline + (255,)) if outline else None)
    return mark


def logo_mark(logo, width: int, max_height: int):
    from PIL import Image

    logo = to_8bit(logo).convert("RGBA")
    w = width
    h = max(1, int(logo.height * w / logo.width + 0.5))
    if h > max_height:
        h = max_height
        w = max(1, int(logo.width * h / logo.height + 0.5))
    return logo.resize((max(1, w), h), Image.Resampling.LANCZOS)


def fade(mark, opacity: int):
    if opacity >= 100:
        return mark
    a = mark.getchannel("A").point(lambda v: int(v * opacity / 100 + 0.5))
    mark = mark.copy()
    mark.putalpha(a)
    return mark


def watermark_image(img, *, kind: str, text: str = "", logo=None, position: str = POSITIONS[0],
                    size_pct: float = 25, opacity: int = 60, margin_pct: float = 3,
                    colour: str = "White with a dark outline"):
    from PIL import Image

    img = to_8bit(img)
    had_alpha = "A" in img.getbands() or (img.mode == "P" and "transparency" in img.info)
    base = img.convert("RGBA")
    W, H = base.size
    width = max(1, int(W * size_pct / 100 + 0.5))
    max_h = max(1, int(H * 0.5))
    mark = text_mark(text, width, max_h, colour) if kind == KINDS[0] else logo_mark(logo, width, max_h)
    mark = fade(mark, opacity)
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    if position == POSITIONS[-1]:
        spots = tile_spots(W, H, mark.width, mark.height)
    else:
        spots = [place(W, H, mark.width, mark.height, position, int(W * margin_pct / 100 + 0.5))]
    for x, y in spots:
        sx, sy = max(0, -x), max(0, -y)  # a mark hanging over the left or top edge is cut there
        if sx < mark.width and sy < mark.height:
            layer.alpha_composite(mark, (max(0, x), max(0, y)), (sx, sy))
    out = Image.alpha_composite(base, layer)
    return out if had_alpha else out.convert("RGB")


def load_logo(path):
    try:
        return open_image(path)
    except ValueError as e:
        fail(f"The logo could not be opened: {e}.")


def stamp(path, **kw):
    img = open_image(path)
    exif = img.getexif()
    exif.pop(0x0112, None)  # already turned upright
    return watermark_image(img, **kw), (exif.tobytes() if len(exif) else None)
