from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_boxes_cover_everything():
    b = core.boxes(100, 50, 3, 3)
    assert len(b) == 9 and b[0][:2] == (0, 0) and b[-1][2:] == (100, 50)
    assert sum((x2 - x1) * (y2 - y1) for x1, y1, x2, y2 in b) == 5000
    with pytest.raises(InputError):
        core.boxes(2, 2, 3, 1)


def test_split(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "pic.png", (90, 60))
    r = app.compute({"files": str(tmp_path / "pic.png"), "rows": "2", "cols": "3", "out": ""})
    tiles = sorted(p.name for p in (tmp_path / "tiles").iterdir())
    assert len(tiles) == 6 and "pic r2c3.png" in tiles and r.items[0][1] == "6"
    assert Image.open(tmp_path / "tiles" / "pic r1c1.png").size == (30, 30)


def test_uneven_sizes_by_hand():
    # 100 px in 3 columns: edges at 0, 33 (33.3), 67 (66.7), 100 -> widths 33, 34, 33
    b = core.boxes(100, 10, 1, 3)
    assert [x2 - x1 for x1, _, x2, _ in b] == [33, 34, 33]


def test_instagram_posting_order(tmp_path):
    from PIL import Image

    img = Image.new("RGB", (30, 30), "white")
    img.paste((255, 0, 0), (20, 20, 30, 30))  # bottom-right tile is red
    img.save(tmp_path / "grid.png")
    r = app.compute({"files": str(tmp_path / "grid.png"), "rows": "3", "cols": "3",
                     "naming": "Instagram posting order (01 = post first)", "out": ""})
    assert r.items[:2] == [("Tiles", "9"), ("Grid", "3 rows × 3 columns")]
    first = Image.open(tmp_path / "tiles" / "grid post 01.png").convert("RGB")
    assert first.getpixel((5, 5)) == (255, 0, 0)  # posted first = bottom-right
    assert core.tile_name("x", 0, 3, 3, core.NAMING[1]) == "x post 09"


def test_bad_inputs(tmp_path):
    make_test_image(tmp_path / "pic.png", (10, 10))
    base = {"files": str(tmp_path / "pic.png"), "rows": "1", "cols": "1", "out": ""}
    with pytest.raises(InputError, match="more than one tile"):
        app.compute(base)
    with pytest.raises(InputError, match="Rows must be at least 1"):
        app.compute({**base, "rows": "0"})
    r = app.compute({**base, "rows": "20", "cols": "2"})  # 10 px tall image cannot make 20 rows
    assert r.items[0] == ("Tiles", "0") and "too small" in r.rows[0][1]


def test_16_bit_scan_tiles_keep_their_values(tmp_path):
    import numpy as np
    from PIL import Image

    Image.fromarray(np.full((40, 60), 40000, dtype=">u2")).save(tmp_path / "scan.tif")  # big-endian 16-bit TIFF
    app.compute({"files": str(tmp_path / "scan.tif"), "rows": "2", "cols": "2", "out": str(tmp_path / "t")})
    tile = Image.open(tmp_path / "t" / "scan r2c2.tif")
    assert tile.size == (30, 20) and tile.getextrema() == (40000, 40000)  # was clipped to plain white before
    r = app.compute({"files": str(tmp_path / "scan.tif"), "rows": "3", "cols": "3", "naming": core.NAMING[1],
                     "out": str(tmp_path / "ig")})
    assert "image 3:4 in shape" in r.note  # 3×3 tiles of 3:4 need a 9:12 = 3:4 image
