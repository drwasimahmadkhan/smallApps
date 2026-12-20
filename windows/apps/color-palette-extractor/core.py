"""Extract the main colours of an image."""
from __future__ import annotations

from smallapps_win.images import flatten, open_image


def to_8bit(img):
    """16/32-bit grayscale (scanners, medical and astro PNG/TIFF) scaled to 8-bit.

    A plain convert('RGB') clips every value above 255 to white, so a mid-grey 16-bit image came out white."""
    if img.mode in ("I;16", "I;16L", "I;16B", "I;16N", "I"):
        return img.convert("I").point(lambda v: v * (255 / 65535)).convert("L")
    return img


def _pixels(img, ignore_bw: bool) -> list[tuple[int, int, int]]:
    rgba = img.convert("RGBA")
    rgba.thumbnail((300, 300))
    data = rgba.get_flattened_data() if hasattr(rgba, "get_flattened_data") else rgba.getdata()
    out = []
    for r, g, b, a in data:
        if a <= 127:
            continue  # transparent
        if ignore_bw and (min(r, g, b) >= 245 or max(r, g, b) <= 10):
            continue  # plain white or black background
        out.append((r, g, b))
    return out


def palette(path, count: int, ignore_bw: bool = False) -> list[tuple[str, tuple[int, int, int], float]]:
    """[(hex, rgb, share %)], most common first. Transparent pixels are ignored.

    Colours are grouped with Pillow's median-cut quantizer; each colour is the average of its group."""
    from PIL import Image

    img = to_8bit(open_image(path))
    if "A" in img.getbands() or (img.mode == "P" and "transparency" in img.info) or ignore_bw:
        px = _pixels(img, ignore_bw)
        if not px:
            raise ValueError("the image is fully transparent" if not ignore_bw
                             else "the image has only white, black or transparent pixels")
        small = Image.new("RGB", (len(px), 1))
        small.putdata(px)
    else:
        small = flatten(img)
        small.thumbnail((300, 300))
    q = small.quantize(colors=count, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()
    counts = sorted(q.getcolors(), reverse=True)
    total = sum(n for n, _ in counts)
    out = []
    for n, idx in counts[:count]:
        rgb = tuple(pal[idx * 3:idx * 3 + 3])
        out.append(("#%02x%02x%02x" % rgb, rgb, n * 100 / total))
    return out


def text_on(rgb: tuple[int, int, int]) -> str:
    """'black' or 'white': which text colour reads better on this background (WCAG relative luminance)."""
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    lum = 0.2126 * lin(rgb[0]) + 0.7152 * lin(rgb[1]) + 0.0722 * lin(rgb[2])
    # contrast with black (lum + .05)/.05 vs with white 1.05/(lum + .05); equal at lum ~= 0.179
    return "black" if (lum + 0.05) / 0.05 >= 1.05 / (lum + 0.05) else "white"
