from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def product(path=None):
    """100x80 off-white background (values 248-252), a 40x40 red square with a 10x10 white hole in it."""
    a = np.full((80, 100, 3), 250, np.uint8)
    a[::2, ::3] = 248
    a[1::4, 1::5] = 252
    a[20:60, 30:70] = (200, 30, 30)
    a[35:45, 45:55] = (250, 250, 250)
    img = Image.fromarray(a, "RGB")
    if path:
        img.save(path)
    return img


def form(**kw):
    v = {"files": "", "folder": "", "subfolders": False, "tolerance": 25, "edges_only": True, "feather": 0,
         "fill": core.TRANSPARENT, "colour": "#FFFFFF", "format": "PNG", "out": ""}
    v.update(kw)
    return v


def test_plain_background_removed_but_inside_kept():
    out, bg, share, warn = core.remove(product(), 25, edges_only=True, feather=0)
    a = np.array(out)
    assert out.mode == "RGBA" and bg == (250, 250, 250) and warn == ""
    assert share == pytest.approx((8000 - 1600) / 8000)            # everything but the 40x40 square
    assert a[0, 0, 3] == 0 and a[79, 99, 3] == 0                     # background clear
    assert a[25, 35, 3] == 255 and tuple(a[25, 35, :3]) == (200, 30, 30)
    assert a[40, 50, 3] == 255                                       # the white hole inside is kept
    out, _, share, _ = core.remove(product(), 25, edges_only=False, feather=0)
    assert share == pytest.approx((8000 - 1600 + 100) / 8000) and np.array(out)[40, 50, 3] == 0


def test_fill_colour_feather_and_files(tmp_path):
    out, _, _, _ = core.remove(product(), 25, feather=0, colour=core.NAMED["Light blue (ID photos)"])
    a = np.array(out)
    assert out.mode == "RGB" and tuple(a[5, 5]) == (173, 216, 230) and tuple(a[30, 40]) == (200, 30, 30)
    soft = np.array(core.remove(product(), 25, feather=2)[0])
    assert soft[2, 2, 3] == 0 and 0 < soft[40, 30, 3] < 255 and soft[40, 40, 3] == 255   # only the rim softens
    src = tmp_path / "shoe.jpg"
    product(src)
    r = app.compute(form(files=str(src)))
    saved = tmp_path / "No background" / "shoe.png"
    assert r.rows[0][1] == "shoe.png" and saved.exists() and Image.open(saved).mode == "RGBA"
    r = app.compute(form(files=str(src), fill="Custom colour below", colour="#00f", format="JPG"))
    assert r.rows[0][1] == "shoe.jpg" and dict(r.items)["Pictures done"] == "1 of 1"


def test_busy_background_is_flagged_and_16_bit_is_kept_dark():
    a = np.zeros((60, 60, 3), np.uint8)
    a[:, 30:] = 255                                                  # half black, half white border
    _, _, _, warn = core.remove(Image.fromarray(a), 25, feather=0)
    assert "not one plain colour" in warn
    g = np.full((50, 50), 60000, np.uint16)
    g[15:35, 15:35] = 10000
    out, bg, share, _ = core.remove(Image.fromarray(g), 10, feather=0)
    px = np.array(out)
    assert share == pytest.approx(1 - 400 / 2500) and bg == (233, 233, 233)   # 60000/65535*255 = 233.4
    assert px[25, 25, 3] == 255 and px[25, 25, 0] == 39                       # 10000/65535*255 = 38.9: dark, not white


def test_bad_input_is_refused(tmp_path):
    src = tmp_path / "a.png"
    product(src)
    with pytest.raises(InputError, match="at most 100"):
        app.compute(form(files=str(src), tolerance=150))
    with pytest.raises(InputError, match="valid number"):
        app.compute(form(files=str(src), feather="soft"))
    with pytest.raises(InputError, match="hex code"):
        app.compute(form(files=str(src), fill="Custom colour below", colour="blue"))
    with pytest.raises(InputError, match="JPG cannot be transparent"):
        app.compute(form(files=str(src), format="JPG"))
    with pytest.raises(InputError, match="Choose some images"):
        app.compute(form())
    (tmp_path / "broken.png").write_bytes(b"not an image")
    r = app.compute(form(files=f"{src};{tmp_path / 'broken.png'}"))
    assert r.rows[1][5].startswith("Skipped: not a readable image")
