from pathlib import Path

import pytest
from PIL import Image

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

RED, BLUE, GREEN, WHITE = (220, 0, 0), (0, 0, 220), (0, 160, 0), (255, 255, 255)


def photos(tmp_path, colors, size=(300, 200)):
    d = tmp_path / "pics"
    d.mkdir(exist_ok=True)
    for i, c in enumerate(colors):
        Image.new("RGB", size, c).save(d / f"p{i}.png")
    return d


def base(folder, **kw):
    v = {"files": "", "folder": str(folder), "grid": "Auto", "size": app.SIZE_NAMES[0], "custom": "1000 x 1000",
         "gap": "10", "background": "white", "fit": core.FITS[0], "out": ""}
    v.update(kw)
    return v


def close(a, b, tol=12):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def test_cell_edges_by_hand():
    # 1000 px, 3 cells, 10 px gaps: 1000 - 4 x 10 = 960 px of photo, 320 each
    assert core.spans(1000, 3, 10) == [(10, 330), (340, 660), (670, 990)]
    # 100 px, 3 cells, 5 px gaps: 80 px shared as 26, 27, 27 and the last cell still ends 5 px from the edge
    assert core.spans(100, 3, 5) == [(5, 31), (36, 63), (68, 95)]
    assert core.parse_grid("auto", 5) == (3, 2) and core.parse_grid("", 4) == (2, 2)
    assert core.parse_grid("Auto", 7) == (3, 3) and core.parse_grid("4 x 1", 9) == (4, 1)


def test_fill_grid_pixels(tmp_path):
    folder = photos(tmp_path, [RED, BLUE, GREEN, RED])
    r = app.compute(base(folder, size=app.SIZE_NAMES[-1], custom="1000x1000"))
    assert dict(r.items)["Grid"] == "2 columns × 2 rows"
    img = Image.open(folder / "collage.jpg").convert("RGB")
    assert img.size == (1000, 1000)
    # 2 cells across: 1000 - 30 = 970 -> cells (10, 495) and (505, 990)
    assert close(img.getpixel((250, 250)), RED) and close(img.getpixel((750, 250)), BLUE)
    assert close(img.getpixel((250, 750)), GREEN)
    assert close(img.getpixel((500, 250)), WHITE) and close(img.getpixel((5, 5)), WHITE)  # gap and border


def test_whole_photo_mode_leaves_background(tmp_path):
    folder = photos(tmp_path, [RED], size=(400, 200))
    app.compute(base(folder, size=app.SIZE_NAMES[-1], custom="520 x 520", fit=core.FITS[1], background="black",
                     out=str(tmp_path / "one.png")))
    img = Image.open(tmp_path / "one.png").convert("RGB")
    # one 500 x 500 cell; a 2:1 photo becomes 500 x 250, centred: rows 135-385 are red, above is black
    assert img.getpixel((260, 260)) == RED
    assert img.getpixel((260, 100)) == (0, 0, 0) and img.getpixel((260, 140)) == RED


def test_more_photos_than_cells_makes_several_collages(tmp_path):
    folder = photos(tmp_path, [RED, BLUE, GREEN, RED, BLUE])
    (folder / "broken.jpg").write_bytes(b"nope")
    r = app.compute(base(folder, grid="2x2"))
    assert [row[0] for row in r.rows] == ["collage.jpg", "collage 2.jpg"]
    assert [row[1] for row in r.rows] == [4, 1]
    assert dict(r.items)["Photos placed"] == "5 of 6"
    assert "broken.jpg" in r.note and "3 cell(s)" in r.note
    second = Image.open(folder / "collage 2.jpg").convert("RGB")
    assert close(second.getpixel((800, 270)), WHITE)  # second cell of the last collage is empty
    r = app.compute(base(folder, grid="2x2"))  # a second run never overwrites, nor reuses the first collages
    assert r.rows[0][0] == "collage (2).jpg" and dict(r.items)["Photos placed"] == "5 of 6"
    assert core.is_own_output(folder / "collage (2) 2.jpg") and not core.is_own_output(folder / "collage of mum.jpg")


def test_16_bit_photo_is_not_white(tmp_path):
    d = tmp_path / "g"
    d.mkdir()
    Image.new("I;16", (100, 100), 32768).save(d / "grey.png")  # mid grey in 16 bits
    app.compute(base(d, size=app.SIZE_NAMES[-1], custom="200x200", gap="0"))
    v = Image.open(d / "collage.jpg").convert("L").getpixel((100, 100))
    assert 120 <= v <= 136  # 32768 / 65535 x 255 = 127.5


def test_bad_inputs_are_refused(tmp_path):
    folder = photos(tmp_path, [RED, BLUE])
    with pytest.raises(InputError, match="Choose some images"):
        app.compute(base(""))
    with pytest.raises(InputError, match="columns x rows"):
        app.compute(base(folder, grid="three by three"))
    with pytest.raises(InputError, match="under 16 px"):
        app.compute(base(folder, grid="20x20", gap="40"))
    with pytest.raises(InputError, match="not a colour"):
        app.compute(base(folder, background="sunset-ish"))
    with pytest.raises(InputError, match="at most 12000"):
        app.compute(base(folder, size=app.SIZE_NAMES[-1], custom="20000 x 100"))
    with pytest.raises(InputError, match="whole number"):
        app.compute(base(folder, gap="2.5"))
    many = photos(tmp_path, [RED] * 37)
    with pytest.raises(InputError, match="too many for one automatic grid"):
        app.compute(base(many))
    assert not list(folder.glob("collage*"))
