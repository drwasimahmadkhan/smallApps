from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def link_folder(target, link):
    """A Windows junction (what the apps must not follow; needs no admin rights) or, elsewhere, a symlink."""
    import os
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
        return
    try:
        os.symlink(target, link, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("this system does not allow folder links")


def test_convert_formats(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "a.png", (60, 40), mode="RGBA")
    make_test_image(tmp_path / "b.jpg", (60, 40), exif_orientation=6)
    for fmt, ext in [("WebP", ".webp"), ("PNG", ".png"), ("JPG", ".jpg"), ("TIFF", ".tif"), ("BMP", ".bmp")]:
        r = app.compute({"files": "", "folder": str(tmp_path), "recursive": False, "format": fmt, "quality": "80",
                         "keep": True, "out": str(tmp_path / fmt)})
        assert r.items[0][1] == "2 of 2"
        names = sorted(p.name for p in (tmp_path / fmt).iterdir())
        assert names == ["a" + ext, "b" + ext]
    b = Image.open(tmp_path / "PNG" / "b.png")
    assert b.size == (40, 60) and b.getexif().get(0x0112) == 1 and b.getexif().get(0x0110) == "TestCam"
    assert Image.open(tmp_path / "PNG" / "a.png").mode == "RGBA"


def test_drop_metadata(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "b.jpg", gps=True)
    app.compute({"files": str(tmp_path / "b.jpg"), "folder": "", "recursive": False, "format": "WebP",
                 "quality": "80", "keep": False, "out": str(tmp_path / "o")})
    assert not Image.open(tmp_path / "o" / "b.webp").getexif()


def base(tmp_path, **kw):
    return {"files": "", "folder": str(tmp_path), "recursive": False, "format": "JPG", "quality": "90",
            "keep": True, "out": str(tmp_path / "out"), **kw}


def test_16_bit_png_is_scaled_not_clipped(tmp_path):
    import numpy as np
    from PIL import Image

    a = np.array([[0, 32896, 65535, 16448]], dtype=np.uint16)  # 0%, 50%, 100%, 25% of full scale
    Image.fromarray(a).save(tmp_path / "deep.png")
    app.compute(base(tmp_path, format="BMP"))
    px = list(Image.open(tmp_path / "out" / "deep.bmp").convert("L").tobytes())
    assert px == [0, 128, 255, 64]  # v * 255 / 65535: 32896 -> 128, 16448 -> 64


def test_bad_inputs_and_skipped_files(tmp_path):
    with pytest.raises(InputError, match="Choose some images"):
        app.compute(base(tmp_path, folder=""))
    make_test_image(tmp_path / "ok.png")
    (tmp_path / "broken.jpg").write_bytes(b"not an image")
    with pytest.raises(InputError, match="quality"):
        app.compute(base(tmp_path, quality="5"))
    with pytest.raises(InputError, match="format"):
        app.compute(base(tmp_path, format="GIF"))
    r = app.compute(base(tmp_path))
    assert r.items[0] == ("Images converted", "1 of 2")
    assert r.rows[0][1].startswith("Skipped")  # broken.jpg sorts first


def test_big_endian_16_bit_tiff_stays_16_bit_in_png(tmp_path):
    import numpy as np
    from PIL import Image

    a = np.array([[0, 32896, 65535, 16448]], dtype=">u2")  # scanner-style big-endian 16-bit TIFF
    Image.frombytes("I;16B", (4, 1), a.tobytes()).save(tmp_path / "scan.tif")
    app.compute(base(tmp_path, format="PNG"))
    png = Image.open(tmp_path / "out" / "scan.png")
    assert png.mode == "I;16" and png.get_flattened_data() == (0, 32896, 65535, 16448)  # was all white (RGB 255)
    app.compute(base(tmp_path, format="BMP", out=str(tmp_path / "bmp")))
    assert list(Image.open(tmp_path / "bmp" / "scan.bmp").tobytes()) == [0, 128, 255, 64]


def test_recursive_skips_links_and_earlier_results(tmp_path):
    import os

    make_test_image(tmp_path / "a.png")
    (tmp_path / "sub").mkdir()
    make_test_image(tmp_path / "sub" / "b.png")
    outside = tmp_path.parent / (tmp_path.name + "_elsewhere")
    outside.mkdir()
    make_test_image(outside / "not_mine.png")
    link_folder(outside, tmp_path / "link")
    v = base(tmp_path, recursive=True, out="", format="WebP")
    r = app.compute(v)
    assert r.items[0] == ("Images converted", "2 of 2")          # a.png and sub/b.png, not the linked folder
    assert (tmp_path / "converted WebP" / "a.webp").exists()
    r = app.compute(v)                                            # second run: 'converted WebP' is not re-read
    assert r.items[0] == ("Images converted", "2 of 2") and (tmp_path / "converted WebP (2)").is_dir()
    assert "not searched" in r.note


def test_chosen_output_inside_the_folder_is_not_reread_and_sizes_count_converted_only(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "a.png", gps=True)
    (tmp_path / "zz.jpg").write_bytes(b"x" * 5000)                 # broken, 5,000 bytes: must not count in "before"
    out = tmp_path / "mine"
    out.mkdir()
    make_test_image(out / "old.png")                               # already in the chosen output folder
    v = base(tmp_path, recursive=True, out=str(out), format="PNG", keep=False)
    r = app.compute(v)
    assert r.items[0] == ("Images converted", "1 of 2")
    a_size = (tmp_path / "a.png").stat().st_size
    before, after = dict(r.items)["Total size before → after"].split(" → ")
    assert before == (f"{a_size} bytes" if a_size < 1024 else f"{a_size / 1024:.1f} KB")
    assert sorted(p.name for p in out.iterdir()) == ["a.png", "old.png"]          # old.png not converted again
    assert not Image.open(out / "a.png").getexif()                                  # GPS gone when keep is off
    assert (tmp_path / "a.png").stat().st_size == a_size                            # the original is untouched
