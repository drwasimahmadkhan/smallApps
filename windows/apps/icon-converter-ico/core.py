"""Make Windows .ico icons (several sizes in one file) from an image."""
from __future__ import annotations

from pathlib import Path

from smallapps_win.files import is_write_error, remove_partial, write_error_message
from smallapps_win.images import open_image, to_8bit
from smallapps_win.spec import fail

ALL_SIZES = [16, 20, 24, 32, 40, 48, 64, 128, 256]
SHAPES = ["Pad to square", "Crop the middle"]


def parse_sizes(text: str) -> list[int]:
    try:
        sizes = sorted({int(s) for s in text.replace(",", " ").split()})
    except ValueError:
        fail('Sizes must be numbers like "16 32 48 256".')
    if not sizes:
        fail("Enter at least one size.")
    bad = [s for s in sizes if s < 8 or s > 256]
    if bad:
        fail(f"Icon sizes must be 8 to 256 pixels (got {bad[0]}).")
    return sizes


def square(img, pad: bool):
    """Square RGBA canvas: centre the picture with transparent padding, or crop the middle."""
    from PIL import Image, ImageOps

    img = to_8bit(img).convert("RGBA")  # 16-bit greyscale (I;16, I) would turn white with a plain convert
    if img.width == img.height:
        return img
    if not pad:
        side = min(img.size)
        return ImageOps.fit(img, (side, side), Image.Resampling.LANCZOS)
    side = max(img.size)
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
    return canvas


def make_ico(src: Path, dest: Path, sizes: list[int], pad: bool) -> tuple[Path, int]:
    """Write the icon; returns (icon path, side of the squared source in px)."""
    from PIL import Image

    img = square(open_image(src), pad)
    side = img.width
    if img.width < max(sizes):
        # Small sources still work; Pillow only writes sizes up to the source size, so enlarge first.
        img = img.resize((max(sizes), max(sizes)), Image.Resampling.LANCZOS)
    tmp = dest.with_name(dest.name + ".part")
    try:
        img.save(tmp, "ICO", sizes=[(s, s) for s in sizes])
        tmp.replace(dest)
    except BaseException as e:
        remove_partial(tmp)
        if is_write_error(e):  # no permission, disk full, path too long: plain words
            fail(write_error_message(dest, e))
        raise
    return dest, side
