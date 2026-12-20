import os
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

T = 1_700_000_000  # fixed modified time so the tests do not depend on the clock


def put(root: Path, rel: str, data: bytes, t: float = T):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    os.utime(p, (t, t))


def setup(tmp_path):
    a, b = tmp_path / "A", tmp_path / "B"
    a.mkdir()
    b.mkdir()
    put(a, "same.txt", b"hello")
    put(b, "same.txt", b"hello")
    put(a, "changed.txt", b"abc")
    put(b, "changed.txt", b"abcd")             # size differs
    put(a, "newer.txt", b"x", T + 3600)          # same bytes, A saved an hour later
    put(b, "newer.txt", b"x")
    put(a, "Photo.JPG", b"img")
    put(b, "photo.jpg", b"img")                  # Windows sees these as the same name
    put(a, "only_a.txt", b"a")
    put(b, "only_b.txt", b"bb")
    put(a, "sub/one.txt", b"123")
    put(a, "sub/deep/two.txt", b"12345")         # whole folder 'sub' is missing from B: 3 + 5 = 8 bytes
    return a, b


def base(a, b, **kw):
    return {"a": str(a), "b": str(b), "mode": app.MODES[0], "recursive": True, "show": "Everything", **kw}


def test_size_and_date_counts_by_hand(tmp_path):
    a, b = setup(tmp_path)
    r = app.compute(base(a, b))
    items = dict(r.items)
    # same.txt and Photo.JPG match; changed.txt and newer.txt differ; only_a, sub/, only_b
    assert items["Same"] == "2"
    assert items["Changed (in both, not the same)"] == "2"
    assert items["Only in A"] == "1 file(s), 1 folder(s)"
    assert items["Only in B"] == "1 file(s), 0 folder(s)"
    assert items["Differences"] == "5"
    by_path = {row[1]: row for row in r.rows}
    assert by_path["newer.txt"][2] == "same size, A is newer"
    assert by_path["changed.txt"][2] == "size differs"
    assert by_path["sub/"][:4] == ["Folder only in A", "sub/", "2 file(s) inside", "8 B"]
    assert "sub/one.txt" not in by_path  # listed once as a folder, not file by file


def test_content_mode_ignores_dates(tmp_path):
    a, b = setup(tmp_path)
    r = app.compute(base(a, b, mode=app.MODES[1]))
    items = dict(r.items)
    assert items["Same"] == "3" and items["Changed (in both, not the same)"] == "1"
    row = [x for x in r.rows if x[1] == "newer.txt"][0]
    assert row[0] == "Same" and "dates differ" in row[2]
    put(b, "same.txt", b"hellp")  # same size and date, one byte changed: only content mode sees it
    assert dict(app.compute(base(a, b)).items)["Same"] == "2"
    assert dict(app.compute(base(a, b, mode=app.MODES[1])).items)["Same"] == "2"


def test_two_second_tolerance_and_only_differences(tmp_path):
    a, b = tmp_path / "A", tmp_path / "B"
    put(a, "x.doc", b"1", T)
    put(b, "x.doc", b"1", T + 2)  # a USB stick (FAT) rounds times to 2 seconds
    put(a, "y.doc", b"1", T)
    put(b, "y.doc", b"1", T + 3)
    r = app.compute(base(a, b, show="Only differences"))
    assert [row[1] for row in r.rows] == ["y.doc"]
    assert r.rows[0][2] == "same size, B is newer"


def test_without_subfolders(tmp_path):
    a, b = setup(tmp_path)
    r = app.compute(base(a, b, recursive=False))
    row = [x for x in r.rows if x[1] == "sub/"][0]
    assert row[2] == "contents not compared (subfolders off)"
    assert dict(r.items)["Same"] == "2"


def test_empty_and_matching_folders(tmp_path):
    a, b = tmp_path / "A", tmp_path / "B"
    a.mkdir()
    b.mkdir()
    r = app.compute(base(a, b))
    assert r.rows == [] and "Both folders are empty" in r.note
    put(a, "k.txt", b"k")
    put(b, "k.txt", b"k")
    assert "The folders match" in app.compute(base(a, b)).note


def test_bad_inputs_are_refused(tmp_path):
    a, b = setup(tmp_path)
    with pytest.raises(InputError, match="Choose a folder A"):
        app.compute(base("  ", b))
    with pytest.raises(InputError, match="not found"):
        app.compute(base(a, tmp_path / "missing"))
    with pytest.raises(InputError, match="same folder"):
        app.compute(base(a, a))
    with pytest.raises(InputError, match="inside the other"):
        app.compute(base(a, a / "sub"))
    with pytest.raises(InputError, match="how to compare"):
        app.compute(base(a, b, mode="guess"))


def test_links_and_junctions_are_not_compared(tmp_path):
    import stat
    from types import SimpleNamespace
    assert core.is_link("j", SimpleNamespace(st_mode=stat.S_IFDIR, st_reparse_tag=0xA0000003))   # a junction
    assert not core.is_link("d", SimpleNamespace(st_mode=stat.S_IFDIR, st_reparse_tag=0))
    a, b = tmp_path / "A", tmp_path / "B"
    put(a, "k.txt", b"k")
    put(b, "k.txt", b"k")
    outside = tmp_path / "outside"
    put(outside, "big.bin", b"x" * 100)
    try:
        (a / "link").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("this system does not allow symbolic links")
    r = app.compute(base(a, b))
    assert dict(r.items)["Differences"] == "0" and "The folders match" in r.note


def test_file_against_folder_of_same_name(tmp_path):
    a, b = tmp_path / "A", tmp_path / "B"
    put(a, "report", b"12345")                  # a file in A ...
    put(b, "report/page1.txt", b"1")            # ... where B has a folder of that name
    r = app.compute(base(a, b))
    got = {row[1]: row[0] for row in r.rows}
    assert got == {"report": "Only in A", "report/": "Folder only in B"}
    assert dict(r.items)["Differences"] == "2"
