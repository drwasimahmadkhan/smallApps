"""Fix sideways photos: turn the pixels upright and reset the EXIF orientation tag."""
from __future__ import annotations

from pathlib import Path

from smallapps_win.files import unique_path
from smallapps_win.images import open_image, save_image

NAMES = {1: "upright", 2: "mirrored", 3: "upside down", 4: "upside down, mirrored", 5: "sideways, mirrored",
         6: "turned right", 7: "sideways, mirrored", 8: "turned left"}


def orientation(path: Path) -> int:
    from PIL import Image

    try:
        with Image.open(path) as im:
            return int(im.getexif().get(0x0112, 1) or 1)
    except Exception:  # noqa: BLE001
        raise ValueError("not a readable image") from None


def fix(path: Path, out_dir: Path, quality: int) -> Path:
    img = open_image(path)  # applies the orientation
    ex = img.getexif()
    ex[0x0112] = 1
    return save_image(img, unique_path(out_dir / path.name), quality, ex.tobytes())
