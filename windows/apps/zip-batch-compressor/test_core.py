import zipfile
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def base(folder, **kw):
    v = {"folder": str(folder), "output": "", "level": "Normal", "top": True, "existing": core.EXISTING[0],
         "create": False}
    v.update(kw)
    return v


def make(tmp_path):
    p = tmp_path / "clients"
    (p / "Ali" / "sub").mkdir(parents=True)
    (p / "Ali" / "empty").mkdir()
    (p / "Ali" / "a.txt").write_text("hello" * 100)          # 500 bytes, compresses well
    (p / "Ali" / "sub" / "b.txt").write_text("b")
    (p / "Ali" / "Thumbs.db").write_text("junk")
    (p / "Sara").mkdir()
    (p / "Sara" / "c.txt").write_text("cc")
    (p / "loose.txt").write_text("not in a sub-folder")
    return p


def test_preview_changes_nothing(tmp_path):
    p = make(tmp_path)
    r = app.compute(base(p))
    assert [row[:4] for row in r.rows] == [["Ali", 2, "501 B", "Ali.zip"], ["Sara", 1, "2 B", "Sara.zip"]]
    assert r.items[0] == ("Folders to zip", "2")
    assert not list(p.glob("*.zip"))


def test_zips_each_folder_with_top_folder(tmp_path):
    p = make(tmp_path)
    r = app.compute(base(p, create=True))
    with zipfile.ZipFile(p / "Ali.zip") as z:
        assert sorted(z.namelist()) == ["Ali/", "Ali/a.txt", "Ali/empty/", "Ali/sub/b.txt"]
        assert z.read("Ali/a.txt") == b"hello" * 100
        assert z.testzip() is None
    with zipfile.ZipFile(p / "Sara.zip") as z:
        assert z.namelist() == ["Sara/", "Sara/c.txt"]
    assert r.items[0] == ("Zips made", "2 of 2")
    assert r.rows[0][4].endswith("% smaller")
    assert (p / "Ali" / "a.txt").exists()                     # originals untouched
    assert not list(p.glob("*.partial"))


def test_existing_zip_skipped_or_numbered(tmp_path):
    p = make(tmp_path)
    (p / "Ali.zip").write_bytes(b"my old zip")
    r = app.compute(base(p, create=True))
    assert (p / "Ali.zip").read_bytes() == b"my old zip"
    assert r.rows[0][5] == "skipped: Ali.zip already exists"
    assert r.items[3] == ("Skipped / failed", "1 / 0")
    app.compute(base(p, create=True, existing=core.EXISTING[1], top=False, level="Store only (no compression, fastest)"))
    with zipfile.ZipFile(p / "Ali (2).zip") as z:
        assert sorted(z.namelist()) == ["a.txt", "empty/", "sub/b.txt"]
        assert z.getinfo("a.txt").compress_type == zipfile.ZIP_STORED


def test_output_folder_elsewhere_and_not_zipped_itself(tmp_path):
    p = make(tmp_path)
    out = p / "zips"                                          # inside the parent: not treated as a sub-folder
    r = app.compute(base(p, output=str(out), create=True))
    assert sorted(x.name for x in out.iterdir()) == ["Ali.zip", "Sara.zip"]
    assert [row[0] for row in r.rows] == ["Ali", "Sara"]


def test_bad_inputs_refused(tmp_path):
    with pytest.raises(InputError, match="Choose the folder"):
        app.compute(base(""))
    with pytest.raises(InputError, match="not found"):
        app.compute(base(tmp_path / "nope"))
    with pytest.raises(InputError, match="no sub-folders"):
        app.compute(base(tmp_path))
    (tmp_path / "A").mkdir()
    with pytest.raises(InputError, match="outside the folders"):
        app.compute(base(tmp_path, output=str(tmp_path / "A" / "zips")))
    with pytest.raises(InputError, match="compression level"):
        app.compute(base(tmp_path, level="Ultra"))
