from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_sheets(tmp_path):
    from PIL import Image

    for i in range(7):
        make_test_image(tmp_path / f"p{i}.jpg", (300, 200), color=(i * 30, 100, 200))
    (tmp_path / "bad.png").write_bytes(b"x")
    r = app.compute({"files": "", "folder": str(tmp_path), "recursive": False, "cols": "3", "cell": "100",
                     "per_sheet": "4", "captions": True, "title": "Holiday", "format": "JPG", "out": ""})
    assert r.items[0][1] == "2" and [row[1] for row in r.rows] == [3, 4]
    assert "bad.png" in r.note
    sheet = Image.open(tmp_path / "contact sheets" / "contact sheet 01.jpg")
    assert sheet.width == 3 * 100 + 4 * 6


def test_fit_text():
    from PIL import Image, ImageDraw

    d = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    f = core.font(12)
    t = core.fit_text(d, "a very long file name indeed.jpg", f, 60)
    assert "…" in t and t.endswith(".jpg") and d.textlength(t, font=f) <= 60
