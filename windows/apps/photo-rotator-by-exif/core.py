"""Fix sideways photos: turn the pixels upright and reset the EXIF orientation tag."""
from __future__ import annotations

from pathlib import Path

from smallapps_win.files import unique_path
from smallapps_win.images import open_image, save_image

# What turning the picture upright does for each EXIF orientation value (as Pillow's exif_transpose).
NAMES = {1: "upright", 2: "flipped left-right", 3: "turned 180°", 4: "flipped top-bottom",
         5: "mirrored and turned 90° left", 6: "turned 90° right", 7: "mirrored and turned 90° right",
         8: "turned 90° left"}


def orientation(path: Path) -> int:
    from PIL import Image

    try:
        with Image.open(path) as im:
            value = im.getexif().get(0x0112, 1)
    except Exception:  # noqa: BLE001
        raise ValueError("not a readable image") from None
    try:
        value = int(value)
    except (TypeError, ValueError):
        return 1
    return value if value in NAMES else 1  # 0 or out-of-range values mean nothing to fix


def fix(path: Path, out_dir: Path, quality: int) -> Path:
    img = open_image(path)  # applies the orientation
    ex = img.getexif()
    ex[0x0112] = 1
    return save_image(img, unique_path(out_dir / path.name), quality, ex.tobytes())


def shown_name(path: Path, root: Path) -> str:
    """The photo's name as shown in the table: with its subfolder when it came from one."""
    try:
        return str(path.relative_to(root))
    except ValueError:
        return path.name
