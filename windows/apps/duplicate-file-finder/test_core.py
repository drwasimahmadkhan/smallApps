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
    assert len(list((tmp_path / "dups").iterdir())) == 2


def test_missing_folder(tmp_path):
    with pytest.raises(InputError):
        core.find_duplicates([tmp_path / "nope"])
