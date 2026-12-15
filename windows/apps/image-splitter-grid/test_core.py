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
