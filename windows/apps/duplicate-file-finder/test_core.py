from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_finds_identical_content_only(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "x.txt").write_bytes(b"hello" * 100)
    (tmp_path / "y.txt").write_bytes(b"hello" * 100)
    (tmp_path / "z.txt").write_bytes(b"jello" * 100)  # same size, different content
    groups = core.find_duplicates([tmp_path])
    assert len(groups) == 1
    assert sorted(p.name for p in groups[0]) == ["x.txt", "y.txt"]


def test_large_files_full_hash(tmp_path):
    big = b"a" * (200 * 1024)
    (tmp_path / "1.bin").write_bytes(big)
    (tmp_path / "2.bin").write_bytes(big[:-1] + b"b")  # differs only at the end
    (tmp_path / "3.bin").write_bytes(big)
    groups = core.find_duplicates([tmp_path])
    assert [sorted(p.name for p in g) for g in groups] == [["1.bin", "3.bin"]]


def test_same_folder_twice_not_double_counted(tmp_path):
    (tmp_path / "x").write_bytes(b"1")
    assert core.find_duplicates([tmp_path, tmp_path]) == []


def test_move_keeps_one_copy(tmp_path):
    for n in ("a.txt", "b.txt", "c.txt"):
        (tmp_path / n).write_text("same")
    r = app.compute({"folders": str(tmp_path), "min_kb": "0", "move": True, "target": str(tmp_path / "dups")})
    assert r.items[2] == ("Extra copies", "2")
    assert len(list(tmp_path.glob("*.txt"))) == 1
    assert len(list((tmp_path / "dups").glob("*.txt"))) == 2


def test_missing_folder(tmp_path):
    with pytest.raises(InputError):
        core.find_duplicates([tmp_path / "nope"])


def test_rescan_skips_duplicates_folder_and_logs_moves(tmp_path):
    for n in ("a.txt", "bb.txt"):
        (tmp_path / n).write_text("same")
    base = {"folders": str(tmp_path), "min_kb": "0", "move": True, "target": ""}
    r = app.compute(base)
    dup = tmp_path / "_duplicates"
    assert r.items[0] == ("Space you can free", "4 B")  # 4 bytes, one extra copy
    assert (dup / "bb.txt").exists() and (tmp_path / "a.txt").exists()
    log = (dup / "moved-duplicates.csv").read_text(encoding="utf-8")
    assert str(tmp_path / "bb.txt") in log
    r2 = app.compute(base)  # the moved copy inside _duplicates is not found again
    assert r2.items[1] == ("Duplicate groups", "0")


def test_wasted_space_and_min_size(tmp_path):
    for n in ("1", "2", "3"):
        (tmp_path / n).write_bytes(b"z" * 3000)
    (tmp_path / "s1").write_bytes(b"q" * 100)
    (tmp_path / "s2").write_bytes(b"q" * 100)
    r = app.compute({"folders": str(tmp_path), "min_kb": "1", "move": False, "target": ""})
    # only the 3000-byte group counts: 2 extra copies x 3000 = 6000 bytes = 5.9 KB
    assert r.items == [("Space you can free", "5.9 KB"), ("Duplicate groups", "1"), ("Extra copies", "2")]
    assert [row[1] for row in r.rows] == ["keep", "duplicate", "duplicate"]


def test_bad_inputs(tmp_path):
    with pytest.raises(InputError, match="at least one folder"):
        app.compute({"folders": " ; ", "min_kb": "1", "move": False, "target": ""})
    with pytest.raises(InputError, match="valid number"):
        app.compute({"folders": str(tmp_path), "min_kb": "abc", "move": False, "target": ""})
    with pytest.raises(InputError, match="at least 0"):
        app.compute({"folders": str(tmp_path), "min_kb": "-5", "move": False, "target": ""})


def test_scan_after_move_does_not_report_moved_copies(tmp_path):
    for n in ("a.txt", "b.txt"):
        (tmp_path / n).write_text("same text")
    app.compute({"folders": str(tmp_path), "min_kb": "0", "move": True, "target": ""})
    r = app.compute({"folders": str(tmp_path), "min_kb": "0", "move": False, "target": ""})
    assert r.items[1] == ("Duplicate groups", "0")          # b.txt in _duplicates is not listed again
    assert (tmp_path / "_duplicates" / "b.txt").exists() and (tmp_path / "a.txt").exists()


def test_linked_folders_not_followed(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "x.txt").write_text("twin")
    scan = tmp_path / "scan"
    scan.mkdir()
    (scan / "y.txt").write_text("twin")
    try:
        (scan / "link").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("this system does not allow symbolic links")
    r = app.compute({"folders": str(scan), "min_kb": "0", "move": True, "target": ""})
    assert r.items[1] == ("Duplicate groups", "0")
    assert (outside / "x.txt").exists()                     # a file outside the folder is never moved
