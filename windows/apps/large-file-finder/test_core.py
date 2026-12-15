from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_top_n_sorted(tmp_path):
    (tmp_path / "d").mkdir()
    for i, size in enumerate([5, 500, 50, 5000]):
        (tmp_path / ("d" if i % 2 else ".") / f"f{i}").write_bytes(b"x" * size)
    found = core.largest(tmp_path, top=2)
    assert [s for s, _, _ in found] == [5000, 500]


def test_min_size_and_age():
    assert core.age_text(0, 10 * 86400) == "10 days ago"
    assert core.age_text(0, 800 * 86400) == "2 years ago"


def test_app(tmp_path):
    (tmp_path / "big.bin").write_bytes(b"x" * 2 * 1024 * 1024)
    (tmp_path / "small.bin").write_bytes(b"x")
    r = app.compute({"folder": str(tmp_path), "top": "10", "min_mb": "1"})
    assert r.items[1] == ("Files listed", "1")
    assert r.rows[0][2] == "big.bin"
