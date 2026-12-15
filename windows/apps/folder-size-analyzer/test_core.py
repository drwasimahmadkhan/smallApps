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
    rows = core.analyze(tmp_path)
    assert [(r[0], r[1], r[2]) for r in rows] == [("big", 3000, 1), ("(files in this folder)", 100, 1), ("small", 10, 1)]


def test_app_result(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "f").write_bytes(b"x" * 2048)
    r = app.compute({"folder": str(tmp_path)})
    assert r.items[0] == ("Total size", "2.0 KB")
    assert r.rows[0][2] == "100.0%"


def test_bad_folder(tmp_path):
    with pytest.raises(InputError):
        app.compute({"folder": str(tmp_path / "missing")})
