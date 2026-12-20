from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def args(tmp_path, mode):
    return {"files": "", "folder": str(tmp_path), "recursive": False, "mode": mode, "out": str(tmp_path / "out")}


def test_remove_everything_keeps_pixels_and_orientation(tmp_path):
    from PIL import Image

    src = make_test_image(tmp_path / "p.jpg", (90, 60), exif_orientation=6, gps=True)
    r = app.compute(args(tmp_path, core.MODES[0]))
    out = tmp_path / "out" / "p.jpg"
    ex = Image.open(out).getexif()
    assert ex.get(0x0112) == 6 and 0x8825 not in ex and 0x0110 not in ex
    assert Image.open(out).tobytes() == Image.open(src).tobytes()
    assert "camera details" in r.rows[0][2]
    assert src.read_bytes() != out.read_bytes() and Image.open(src).getexif().get(0x0110) == "TestCam"


def test_location_only(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "p.jpg", gps=True)
    make_test_image(tmp_path / "q.png", gps=True)
    r = app.compute(args(tmp_path, core.MODES[1]))
    for name in ("p.jpg", "q.png"):
        ex = Image.open(tmp_path / "out" / name).getexif()
        assert 0x8825 not in ex and ex.get(0x0110) == "TestCam"
    assert [row[2] for row in r.rows] == ["location", "location"]


def test_png_everything(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "q.png", exif_orientation=6, gps=True)
    app.compute(args(tmp_path, core.MODES[0]))
    img = Image.open(tmp_path / "out" / "q.png")
    assert not img.getexif() and img.size == (80, 120)


def test_damaged(tmp_path):
    (tmp_path / "x.jpg").write_bytes(b"\xff\xd8\xff\xe1\x00")
    r = app.compute(args(tmp_path, core.MODES[0]))
    assert r.items[0][1] == "0 of 1" and "Skipped" in r.rows[0][1]


def test_tiff_report_and_location_only_keeps_camera(tmp_path):
    from PIL import Image

    make_test_image(tmp_path / "t.tif", exif_orientation=6, gps=True)
    make_test_image(tmp_path / "plain.png")  # no metadata at all
    r = app.compute(args(tmp_path, core.MODES[1]))
    assert r.items[:2] == [("Photos cleaned", "2 of 2"), ("Had a location", "1")]
    assert [row[2] for row in r.rows] == ["nothing found", "location"]
    out = Image.open(tmp_path / "out" / "t.tif")
    ex = out.getexif()
    assert out.size == (80, 120) and ex.get(0x0110) == "TestCam" and not ex.get_ifd(0x8825)
    assert ex.get_ifd(0x8769).get(0x9003) == "2024:05:06 07:08:09"


def test_jpg_location_only_is_lossless(tmp_path):
    from PIL import Image

    src = make_test_image(tmp_path / "p.jpg", (64, 48), gps=True)
    dest, removed = core.clean_file(src, tmp_path, core.MODES[1])
    assert removed == ["location"] and dest.name == "p (2).jpg"  # never overwrites the original
    assert Image.open(dest).tobytes() == Image.open(src).tobytes()
    assert src.read_bytes().endswith(dest.read_bytes()[-200:])  # picture data copied byte for byte


def test_bad_mode_and_not_a_jpg(tmp_path):
    make_test_image(tmp_path / "p.jpg")
    with pytest.raises(InputError, match="what to remove"):
        app.compute(args(tmp_path, "Remove nothing"))
    with pytest.raises(ValueError, match="not a JPG"):
        core.clean_jpeg(b"PNG....", core.MODES[0])
    with pytest.raises(InputError, match="Choose some images"):
        app.compute({**args(tmp_path, core.MODES[0]), "folder": ""})


def test_tiff_location_only_also_drops_xmp_and_iptc(tmp_path):
    from PIL import Image, TiffImagePlugin

    info = TiffImagePlugin.ImageFileDirectory_v2()
    info[core.XMP_TAG] = b"<x:xmpmeta><exif:GPSLatitude>31,30N</exif:GPSLatitude></x:xmpmeta>"
    info[core.IPTC_TAG] = b"\x1c\x02\x5a\x00\x06Lahore"   # IPTC city = Lahore
    info[0x0110] = "TestCam"
    Image.new("RGB", (20, 10)).save(tmp_path / "t.tif", tiffinfo=info)
    (tmp_path / "o").mkdir()
    dest, removed = core.clean_file(tmp_path / "t.tif", tmp_path / "o", core.MODES[1])
    data = dest.read_bytes()
    assert b"GPSLatitude" not in data and b"Lahore" not in data   # before: both kept in 'location only'
    assert removed == ["XMP", "IPTC"] and Image.open(dest).getexif().get(0x0110) == "TestCam"


def test_jpg_extra_pictures_after_the_photo_are_dropped(tmp_path):
    from PIL import Image

    main = make_test_image(tmp_path / "main.jpg", (32, 24), gps=True).read_bytes()
    extra = make_test_image(tmp_path / "depth.jpg", (8, 8), gps=True).read_bytes()  # like a phone's depth map
    (tmp_path / "phone.jpg").write_bytes(main + extra)
    for mode in core.MODES:
        new, removed = core.clean_jpeg(main + extra, mode)
        assert new.count(b"\xff\xd8") == 1 and new.endswith(b"\xff\xd9")   # one picture: the GPS-tagged extra is gone
        assert "extra pictures inside the file" in removed
    new, _ = core.clean_jpeg(main + extra, core.MODES[0])
    assert Image.open(__import__("io").BytesIO(new)).tobytes() == Image.open(tmp_path / "main.jpg").tobytes()
    assert core.image_end(b"\xff\xda\x00\x02\x12\xff\x00\x34\xff\xd0\x56\xff\xd9junk") == 13  # stuffed 00 and RST skipped


def test_png_text_notes_reported_and_recursive_skips_output(tmp_path):
    from PIL import Image, PngImagePlugin

    pi = PngImagePlugin.PngInfo()
    pi.add_text("Comment", "Ali's home, 31.5 N 74.3 E")
    (tmp_path / "sub").mkdir()
    Image.new("RGB", (10, 10)).save(tmp_path / "sub" / "n.png", pnginfo=pi)
    v = {"files": "", "folder": str(tmp_path), "recursive": True, "mode": core.MODES[0], "out": ""}
    r = app.compute(v)
    assert r.rows[0][2] == "text notes" and b"Ali" not in (tmp_path / "sub" / "cleaned" / "n.png").read_bytes()
    r = app.compute(v)  # 'cleaned' from the first run is not cleaned again
    assert r.items[0] == ("Photos cleaned", "1 of 1") and "not searched" in r.note


def test_never_writes_over_files_and_a_locked_photo_does_not_stop_the_batch(tmp_path, monkeypatch):
    from PIL import Image

    make_test_image(tmp_path / "a.jpg", gps=True)
    make_test_image(tmp_path / "b.jpg", gps=True)
    out = tmp_path / "out"
    out.mkdir()
    (out / "a.jpg").write_bytes(b"earlier result")              # kept: the new one becomes "a (2).jpg"
    (out / "a (2).jpg.part").write_bytes(b"user file")           # a user's own file is never replaced either
    real = Path.read_bytes

    def locked(self):
        if self.name == "b.jpg" and self.parent == tmp_path:
            raise PermissionError(13, "The process cannot access the file")
        return real(self)

    monkeypatch.setattr(Path, "read_bytes", locked)
    r = app.compute(args(tmp_path, core.MODES[1]))
    assert r.items[0] == ("Photos cleaned", "1 of 2") and dict(r.items)["Had a location"] == "1"
    assert r.rows[0][1:] == ["a (2).jpg", "location"]
    assert r.rows[1][1].startswith("Skipped: could not be read")
    monkeypatch.undo()
    assert (out / "a.jpg").read_bytes() == b"earlier result" and (out / "a (2).jpg.part").read_bytes() == b"user file"
    ex = Image.open(out / "a (2).jpg").getexif()
    assert 0x8825 not in ex and ex.get(0x0110) == "TestCam"     # location gone, camera model kept
    assert sorted(p.name for p in out.iterdir()) == ["a (2).jpg", "a (2).jpg.part", "a.jpg"]
