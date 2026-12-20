import csv
import os
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

T = 1_700_000_000  # 2023-11-14 22:13:20 UTC


def put(folder: Path, rel: str, size: int, t: float = T):
    p = folder / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"x" * size)
    os.utime(p, (t, t))


def setup(tmp_path):
    src = tmp_path / "src"
    put(src, "a.txt", 1536, T)
    put(src, "Photos/b.JPG", 2048, T + 60)
    put(src, "=SUM(A1).csv", 10, T - 60)
    put(src, "رپورٹ.pdf", 100, T + 120)  # Urdu file name
    return src


def base(folder, **kw):
    return {"folder": str(folder), "recursive": True, "types": "", "sort": core.SORTS[0], "out": "", **kw}


def read(path: Path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.reader(f))


def test_csv_columns_and_values_by_hand(tmp_path):
    src = setup(tmp_path)
    out = tmp_path / "list.csv"
    r = app.compute(base(src, out=str(out)))
    assert dict(r.items)["Files listed"] == "4"
    assert dict(r.items)["Total size"] == "3.6 KB"  # 1536 + 2048 + 10 + 100 = 3694 bytes / 1024 = 3.6
    rows = read(out)
    assert rows[0] == core.COLUMNS
    a = [x for x in rows if x[0] == "a.txt"][0]
    assert a[1:6] == ["txt", "", "1536", "1.5", datetime.fromtimestamp(T).strftime("%Y-%m-%d %H:%M:%S")]
    b = [x for x in rows if x[0] == "b.JPG"][0]
    assert b[1:5] == ["jpg", "Photos", "2048", "2.0"]
    assert out.read_bytes().startswith(b"\xef\xbb\xbf")  # BOM so Excel reads Urdu names
    assert "رپورٹ.pdf" in [x[0] for x in rows]


def test_formula_like_names_are_made_safe(tmp_path):
    src = setup(tmp_path)
    out = tmp_path / "list.csv"
    app.compute(base(src, out=str(out)))
    names = [x[0] for x in read(out)[1:]]
    assert "'=SUM(A1).csv" in names and "=SUM(A1).csv" not in names


def test_sorting_types_and_subfolders(tmp_path):
    src = setup(tmp_path)
    r = app.compute(base(src, sort="Biggest first", out=str(tmp_path / "1.csv")))
    assert [row[3] for row in r.rows] == [2048, 1536, 100, 10]
    r = app.compute(base(src, sort="Newest first", out=str(tmp_path / "2.csv")))
    assert [row[0] for row in r.rows] == ["رپورٹ.pdf", "b.JPG", "a.txt", "'=SUM(A1).csv"]
    r = app.compute(base(src, types="jpg, pdf", recursive=False, out=str(tmp_path / "3.csv")))
    assert [row[0] for row in r.rows] == ["رپورٹ.pdf"]


def test_default_name_and_never_overwrite(tmp_path):
    src = setup(tmp_path)
    r1 = app.compute(base(src))
    assert Path(dict(r1.items)["Saved as"]) == src / "file list.csv"
    r2 = app.compute(base(src))
    assert Path(dict(r2.items)["Saved as"]).name == "file list (2).csv"
    assert len(read(src / "file list.csv")) == 5  # header + the 4 files; first list kept as it was


def test_empty_folder_gives_header_only(tmp_path):
    (tmp_path / "empty").mkdir()
    r = app.compute(base(tmp_path / "empty", out=str(tmp_path / "e.csv")))
    assert dict(r.items)["Files listed"] == "0" and read(tmp_path / "e.csv") == [core.COLUMNS]


def test_bad_inputs_are_refused(tmp_path):
    src = setup(tmp_path)
    with pytest.raises(InputError, match="Choose a folder"):
        app.compute(base(" "))
    with pytest.raises(InputError, match="not a file type"):
        app.compute(base(src, types="p*f"))
    with pytest.raises(InputError, match="how to sort"):
        app.compute(base(src, sort="Random"))
    with pytest.raises(InputError, match="Folder not found"):
        app.compute(base(src, out=str(tmp_path / "missing" / "x.csv")))


class FakeEntry:
    name = "link"

    def is_symlink(self):
        return False


def test_links_and_junctions_are_not_followed(tmp_path):
    import stat as st_mod
    import types
    src = setup(tmp_path)
    try:
        os.symlink(src, src / "Photos" / "loop", target_is_directory=True)  # a folder that points back up
    except (OSError, NotImplementedError):
        pytest.skip("this system cannot make symlinks")
    r = app.compute(base(src, out=str(tmp_path / "l.csv")))
    assert dict(r.items)["Files listed"] == "4"  # each file once; the loop is not walked
    # a Windows junction looks like a plain folder except for its reparse tag
    junction = types.SimpleNamespace(st_mode=st_mod.S_IFDIR, st_reparse_tag=0xA0000003)
    plain = types.SimpleNamespace(st_mode=st_mod.S_IFDIR, st_reparse_tag=0)
    assert core.is_link(FakeEntry(), junction) and not core.is_link(FakeEntry(), plain)
