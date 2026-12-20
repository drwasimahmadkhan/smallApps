import os
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
NOW = 1_765_000_000.0
DAY = 86400


def put(path, age_days, data=b"x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    t = NOW - age_days * DAY
    os.utime(path, (t, t))
    return path


def base(folder, **kw):
    v = {"folder": str(folder), "days": "365", "pattern": "*", "subfolders": True, "hidden": False, "archive": "",
         "action": "Preview"}
    v.update(kw)
    return v


def tree(tmp_path):
    src = tmp_path / "Office"
    put(src / "2019" / "tax.pdf", 2000, b"t" * 1024)
    put(src / "2019" / "notes.txt", 400)
    put(src / "current.xlsx", 10)
    put(src / "edge.docx", 365)                       # exactly 365 days old counts
    put(src / ".git" / "objects" / "old", 3000)       # hidden folders are left alone
    return src


def test_preview_lists_old_files_only(tmp_path):
    src = tree(tmp_path)
    r = app.compute(base(src), now=NOW)
    assert sorted(row[0] for row in r.rows) == sorted([str(Path("2019") / "notes.txt"), str(Path("2019") / "tax.pdf"),
                                                       "edge.docx"])
    assert r.items[0] == ("Files to archive", "3")
    assert r.items[1] == ("Space they take", "1.0 KB")       # 1024 + 1 + 1 bytes
    assert r.items[2] == ("Oldest", f"{Path('2019') / 'tax.pdf'} (2000 days)")
    tax = next(row for row in r.rows if row[0].endswith("tax.pdf"))
    assert tax[2] == datetime.fromtimestamp(NOW - 2000 * DAY).strftime("%Y-%m-%d")
    assert (src / "2019" / "tax.pdf").exists()


def test_move_keeps_structure_and_dates_then_put_back(tmp_path):
    src = tree(tmp_path)
    r = app.compute(base(src, action="Move them to the archive"), now=NOW)
    arc = tmp_path / "Office archive"
    assert r.items[0] == ("Files moved", "3 of 3")
    assert (arc / "2019" / "tax.pdf").read_bytes() == b"t" * 1024
    assert os.path.getmtime(arc / "2019" / "tax.pdf") == pytest.approx(NOW - 2000 * DAY)
    assert not (src / "2019" / "tax.pdf").exists() and (src / "current.xlsx").exists()
    r = app.compute(base(src, action="Put back everything in the archive log"), now=NOW)
    assert r.items[0] == ("Files put back", "3")
    assert (src / "2019" / "tax.pdf").exists() and (src / "edge.docx").exists()


def test_pattern_no_subfolders_and_archive_inside(tmp_path):
    src = tree(tmp_path)
    inside = src / "_archive"
    put(inside / "already.pdf", 5000)                     # inside the archive: never picked again
    r = app.compute(base(src, pattern="*.pdf;*.docx", subfolders=False, archive=str(inside)), now=NOW)
    assert [row[0] for row in r.rows] == ["edge.docx"]
    r = app.compute(base(src, pattern="*.PDF", archive=str(inside), days="1000"), now=NOW)
    assert [row[0] for row in r.rows] == [str(Path("2019") / "tax.pdf")]


def test_never_overwrites_in_archive(tmp_path):
    src = tmp_path / "s"
    put(src / "a.txt", 500, b"new")
    arc = tmp_path / "arc"
    put(arc / "a.txt", 1, b"earlier")
    app.compute(base(src, archive=str(arc), action="Move them to the archive"), now=NOW)
    assert (arc / "a.txt").read_bytes() == b"earlier"
    assert (arc / "a (2).txt").read_bytes() == b"new"


def test_bad_inputs_refused(tmp_path):
    with pytest.raises(InputError, match="Choose the folder"):
        app.compute(base(""), now=NOW)
    with pytest.raises(InputError, match="not found"):
        app.compute(base(tmp_path / "nope"), now=NOW)
    with pytest.raises(InputError, match="at least 1"):
        app.compute(base(tmp_path, days="0"), now=NOW)
    with pytest.raises(InputError, match="must be different"):
        app.compute(base(tmp_path, archive=str(tmp_path)), now=NOW)
    (tmp_path / "x").mkdir()
    with pytest.raises(InputError, match="contains the folder"):
        app.compute(base(tmp_path / "x", archive=str(tmp_path)), now=NOW)
    with pytest.raises(InputError, match="whole drive"):
        app.compute(base(Path(tmp_path.resolve().anchor)), now=NOW)
    with pytest.raises(InputError, match="nothing to put back"):
        app.compute(base(tmp_path, action="Put back everything in the archive log"), now=NOW)


def test_linked_folders_are_not_followed(tmp_path):
    outside = tmp_path / "elsewhere"
    put(outside / "precious.doc", 4000)
    src = tmp_path / "work"
    put(src / "old.txt", 4000)
    try:
        (src / "link").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("this system does not allow symbolic links")
    assert core.is_link(src / "link") and not core.is_link(src)
    app.compute(base(src, action="Move them to the archive"), now=NOW)
    assert (outside / "precious.doc").exists()                 # never moved from outside the folder
    assert not (src / "old.txt").exists()
