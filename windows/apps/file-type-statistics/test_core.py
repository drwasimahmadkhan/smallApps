from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def base(folder, **kw):
    v = {"folder": str(folder), "subfolders": True, "hidden": True, "group": "Extension", "sort": "Total size",
         "limit": "50"}
    v.update(kw)
    return v


def make(tmp_path):
    (tmp_path / "pics").mkdir()
    (tmp_path / "pics" / "a.JPG").write_bytes(b"x" * 3000)
    (tmp_path / "pics" / "b.jpg").write_bytes(b"x" * 1000)
    (tmp_path / "c.png").write_bytes(b"x" * 500)
    (tmp_path / "notes.txt").write_bytes(b"x" * 100)
    (tmp_path / "README").write_bytes(b"x" * 20)
    (tmp_path / ".gitignore").write_bytes(b"x" * 4)
    return tmp_path


def test_extension_rules():
    assert core.extension("Photo.JPG") == ".jpg"
    assert core.extension("archive.tar.gz") == ".gz"
    assert core.extension("README") == core.NO_EXT
    assert core.extension(".gitignore") == core.NO_EXT
    assert core.extension("Mr. Khan letter") == core.NO_EXT     # a dot in a sentence is not an extension


def test_counts_sizes_and_shares(tmp_path):
    make(tmp_path)
    r = app.compute(base(tmp_path))
    # total = 3000 + 1000 + 500 + 100 + 20 + 4 = 4624 bytes; .jpg = 4000 -> 86.5%
    assert r.items == [("Files", "6"), ("Total size", "4.5 KB"), ("File types", "4"), ("Biggest share", ".jpg (86.5%)")]
    assert r.rows[0] == [".jpg", "2", "3.9 KB", "86.5%", "2.0 KB", "a.JPG"]
    assert [row[0] for row in r.rows] == [".jpg", ".png", ".txt", core.NO_EXT]
    assert r.rows[3][1:4] == ["2", "24 B", "0.5%"]


def test_groups_limit_and_no_subfolders(tmp_path):
    make(tmp_path)
    r = app.compute(base(tmp_path, group="Type group", sort="File count", limit="1"))
    # Images: a.JPG, b.jpg, c.png = 3 files, 4500 B; Documents: notes.txt; Other: README, .gitignore
    assert r.rows[0][:3] == ["Images", "3", "4.4 KB"]
    assert r.rows[1][:2] == ["(2 more types)", "3"]
    r = app.compute(base(tmp_path, subfolders=False, hidden=False))
    assert r.items[0] == ("Files", "3")                          # c.png, notes.txt, README


def test_empty_folder(tmp_path):
    r = app.compute(base(tmp_path))
    assert r.items[0] == ("Files", "0")
    assert r.items[3] == ("Biggest share", "—")
    assert r.note == "No files found."
    assert r.rows == []


def test_bad_inputs_refused(tmp_path):
    with pytest.raises(InputError, match="Choose a folder"):
        app.compute(base(""))
    with pytest.raises(InputError, match="not found"):
        app.compute(base(tmp_path / "missing"))
    with pytest.raises(InputError, match="at least 1"):
        app.compute(base(tmp_path, limit="0"))
    with pytest.raises(InputError, match="whole number"):
        app.compute(base(tmp_path, limit="2.5"))
