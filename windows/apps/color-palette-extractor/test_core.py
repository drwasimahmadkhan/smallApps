from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_two_colours(tmp_path):
    from PIL import Image

    img = Image.new("RGB", (100, 100), (255, 0, 0))
    img.paste((0, 0, 255), (0, 0, 100, 25))
    img.save(tmp_path / "flag.png")
    r = app.compute({"file": str(tmp_path / "flag.png"), "count": "4"})
    assert r.rows[0][0] == "#ff0000" and r.rows[0][2] == "75.0%"
    assert r.rows[1][0] == "#0000ff"


def test_transparent_ignored(tmp_path):
    from PIL import Image

    img = Image.new("RGBA", (50, 50), (0, 0, 0, 0))
    img.paste((0, 200, 0, 255), (0, 0, 10, 10))
    img.save(tmp_path / "t.png")
    r = app.compute({"file": str(tmp_path / "t.png"), "count": "3"})
    assert r.rows[0][0] == "#00c800" and r.rows[0][2] == "100.0%"
    Image.new("RGBA", (5, 5), (0, 0, 0, 0)).save(tmp_path / "empty.png")
    with pytest.raises(InputError):
        app.compute({"file": str(tmp_path / "empty.png"), "count": "3"})
