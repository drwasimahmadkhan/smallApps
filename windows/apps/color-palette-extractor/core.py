"""Extract the main colours of an image."""
from __future__ import annotations

from smallapps_win.images import flatten, open_image


def palette(path, count: int) -> list[tuple[str, tuple[int, int, int], float]]:
    """[(hex, rgb, share %)], most common first. Transparent pixels are ignored."""
    from PIL import Image

    img = open_image(path)
    if "A" in img.getbands():
        rgba = img.convert("RGBA")
        rgba.thumbnail((300, 300))
        opaque = [px[:3] for px in rgba.get_flattened_data() if px[3] > 127] if hasattr(rgba, "get_flattened_data") \
            else [px[:3] for px in rgba.getdata() if px[3] > 127]
        if not opaque:
            raise ValueError("the image is fully transparent")
        small = Image.new("RGB", (len(opaque), 1))
        small.putdata(opaque)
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
