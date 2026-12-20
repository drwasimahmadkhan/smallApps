import os
import re
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def base(folder, **kw):
    return {"folder": str(folder), "recursive": False, "title": "", "thumb": "100", "copy": core.COPY[0],
            "sort": "File name", "captions": True, "out": "", **kw}


def photos(tmp_path):
    d = tmp_path / "Eid 2024"
    d.mkdir()
    make_test_image(d / "b.jpg", size=(400, 200), exif_orientation=1, taken="2024:04:10 09:00:00")
    make_test_image(d / "a.png", size=(120, 80), taken="x")
    make_test_image(d / "rot.jpg", size=(300, 200), exif_orientation=6, taken="2024:04:11 18:30:00")
    (d / "broken.jpg").write_bytes(b"not a picture")
    (d / "notes.txt").write_text("ignored")
    return d


def test_gallery_links_to_originals(tmp_path):
    d = photos(tmp_path)
    r = app.compute(base(d))
    gallery = tmp_path / "Eid 2024 gallery"
    index = (gallery / "index.html").read_text(encoding="utf-8")
    assert dict(r.items)["Photos in the gallery"] == "3" and dict(r.items)["Skipped"] == "1"
    hrefs = re.findall(r'<a href="([^"]+)"', index)
    assert hrefs == ["../Eid%202024/a.png", "../Eid%202024/b.jpg", "../Eid%202024/rot.jpg"]
    assert all((gallery / h.replace("%20", " ")).resolve().is_file() for h in hrefs)
    from PIL import Image
    with Image.open(gallery / "thumbs" / "00002.jpg") as t:      # b.jpg 400x200 -> 100x50
        assert t.size == (100, 50)
    with Image.open(gallery / "thumbs" / "00003.jpg") as t:      # rot.jpg turned upright: 200x300 -> 67x100
        assert t.size == (67, 100)
    assert "<title>Eid 2024</title>" in index and "3 photos" in index
    assert [row[3] for row in r.rows if row[0] == "broken.jpg"][0].startswith("skipped")
    assert sorted(p.name for p in d.iterdir()) == ["a.png", "b.jpg", "broken.jpg", "notes.txt", "rot.jpg"]


def test_copies_title_escaping_and_date_order(tmp_path):
    d = photos(tmp_path)
    out = tmp_path / "share"
    r = app.compute(base(d, out=str(out), copy=core.COPY[2], title="<Eid & Family>", sort="Date taken",
                         captions=False))
    index = (out / "index.html").read_text(encoding="utf-8")
    assert "<h1>&lt;Eid &amp; Family&gt;</h1>" in index and "<figcaption>" not in index
    hrefs = re.findall(r'<a href="([^"]+)"', index)
    # a.png has no EXIF date so its file date (today) sorts last; b (10 Apr) before rot (11 Apr)
    assert hrefs == ["photos/b.jpg", "photos/rot.jpg", "photos/a.jpg"]
    from PIL import Image
    with Image.open(out / "photos" / "rot.jpg") as big:
        assert big.size == (200, 300)                            # never enlarged, turned upright
    assert dict(r.items)["Gallery"] == str(out / "index.html")
    r2 = app.compute(base(d, out=str(out)))                       # out is not empty now: new subfolder
    assert Path(dict(r2.items)["Gallery"]).parent == out / "gallery"


def test_subfolders_sections_and_16_bit(tmp_path):
    from PIL import Image
    d = tmp_path / "pics"
    (d / "Day 2").mkdir(parents=True)
    make_test_image(d / "one.jpg")
    Image.new("I;16", (50, 40), 32768).save(d / "Day 2" / "scan.png")   # mid grey 16-bit scan
    r = app.compute(base(d, recursive=True, thumb="80", out=str(d / "web")))
    index = (d / "web" / "index.html").read_text(encoding="utf-8")
    assert "<h2>(main folder)</h2>" in index and "<h2>Day 2</h2>" in index
    with Image.open(d / "web" / "thumbs" / "00002.jpg") as t:
        assert 120 <= t.convert("L").getpixel((10, 10)) <= 136        # 32768 / 65535 * 255 = 127.5, not white
    r = app.compute(base(d, recursive=True, out=str(d / "web2")))     # the first gallery is not re-read
    assert dict(r.items)["Photos in the gallery"] == "2"


def test_bad_inputs_are_refused(tmp_path):
    d = photos(tmp_path)
    with pytest.raises(InputError, match="at least 80"):
        app.compute(base(d, thumb="10"))
    with pytest.raises(InputError, match="valid number"):
        app.compute(base(d, thumb="big"))
    with pytest.raises(InputError, match="link to or copy"):
        app.compute(base(d, copy="Move"))
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(InputError, match="No photos found"):
        app.compute(base(empty))
    with pytest.raises(InputError, match="Choose a folder of photos"):
        app.compute(base(""))
    with pytest.raises(InputError, match="is a file"):
        app.compute(base(d, out=str(d / "notes.txt")))
