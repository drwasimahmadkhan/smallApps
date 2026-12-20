from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_sizes_sorted_and_loose_files(tmp_path):
    (tmp_path / "big").mkdir()
    (tmp_path / "big" / "sub").mkdir()
    (tmp_path / "big" / "sub" / "f").write_bytes(b"x" * 3000)
    (tmp_path / "small").mkdir()
    (tmp_path / "small" / "f").write_bytes(b"x" * 10)
    (tmp_path / "loose.txt").write_bytes(b"x" * 100)
    rows, skipped = core.analyze(tmp_path)
    assert skipped == 0
    assert [(r[0], r[1], r[2]) for r in rows] == [("big", 3000, 1), ("(files in this folder)", 100, 1), ("small", 10, 1)]


def test_app_result(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "f").write_bytes(b"x" * 2048)
    r = app.compute({"folder": str(tmp_path), "sort": "Size", "limit": "50"})
    assert r.items[0] == ("Total size", "2.0 KB")
    assert r.rows[0][2] == "100.0%"


def test_bad_folder(tmp_path):
    with pytest.raises(InputError):
        app.compute({"folder": str(tmp_path / "missing"), "sort": "Size", "limit": "50"})


def test_sort_limit_and_rest_line(tmp_path):
    for name, n_files, size in (("a", 3, 100), ("b", 1, 5000), ("c", 2, 10)):
        (tmp_path / name).mkdir()
        for i in range(n_files):
            (tmp_path / name / f"f{i}").write_bytes(b"x" * size)
    # sizes: a=300, b=5000, c=20 -> total 5320
    r = app.compute({"folder": str(tmp_path), "sort": "File count", "limit": "2"})
    assert [row[0] for row in r.rows] == ["a\\", "c\\", "(1 more)"]
    assert r.rows[0][2] == "5.6%"  # 300 / 5320
    assert r.rows[2][1:] == ["4.9 KB", "94.0%", 1]  # b: 5000 B
    assert r.items[1] == ("Largest item", "b (4.9 KB)")
    assert r.items[3] == ("Subfolders", "3")


def test_empty_folder_and_bad_limit(tmp_path):
    r = app.compute({"folder": str(tmp_path), "sort": "Name", "limit": "10"})
    assert r.items[0] == ("Total size", "0 B")
    assert r.note == "The folder is empty."
    with pytest.raises(InputError, match="at least 1"):
        app.compute({"folder": str(tmp_path), "sort": "Size", "limit": "0"})
    with pytest.raises(InputError, match="Choose a folder"):
        app.compute({"folder": "", "sort": "Size", "limit": "5"})


def test_linked_folder_not_counted(tmp_path):
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    (outside / "big.bin").write_bytes(b"x" * 9000)
    root = tmp_path / "root"
    (root / "real").mkdir(parents=True)
    (root / "real" / "f").write_bytes(b"x" * 1000)
    try:
        (root / "link").symlink_to(outside, target_is_directory=True)
        (root / "real" / "inner-link").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("this system does not allow symbolic links")
    rows, skipped = core.analyze(root)
    assert [(r[0], r[1], r[2]) for r in rows] == [("real", 1000, 1)]   # the 9000 bytes live elsewhere
    assert core.is_link(root / "link") and not core.is_link(root / "real")
