import os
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
    found, scanned, total = core.largest(tmp_path, top=2)
    assert [s for s, _, _ in found] == [5000, 500]
    assert (scanned, total) == (4, 5555)


def test_age_text():
    assert core.age_text(0, 0) == "today"
    assert core.age_text(0, 86400) == "1 day ago"
    assert core.age_text(0, 10 * 86400) == "10 days ago"
    assert core.age_text(0, 90 * 86400) == "3 months ago"
    assert core.age_text(0, 800 * 86400) == "2 years ago"


def test_app(tmp_path):
    (tmp_path / "big.bin").write_bytes(b"x" * 2 * 1024 * 1024)
    (tmp_path / "small.bin").write_bytes(b"x")
    r = app.compute({"folder": str(tmp_path), "top": "10", "min_mb": "1", "types": ""})
    assert r.items[1] == ("Files listed", "1")
    assert r.rows[0][3] == "big.bin"
    assert r.rows[0][0] == "2.0 MB"
    # 2,097,152 of 2,097,153 scanned bytes
    assert r.items[2] == ("Share of all scanned bytes", "100.0%")


def test_type_filter_and_dates(tmp_path):
    for n, size in (("movie.MP4", 3000), ("disc.iso", 2000), ("notes.txt", 9000)):
        (tmp_path / n).write_bytes(b"x" * size)
    t = 1600000000
    os.utime(tmp_path / "movie.MP4", (t, t))
    r = app.compute({"folder": str(tmp_path), "top": "5", "min_mb": "0", "types": "*.mp4, .iso"},
                    now=t + 40 * 86400)
    assert [row[3] for row in r.rows] == ["movie.MP4", "disc.iso"]
    assert r.rows[0][2] == "40 days ago"
    assert r.items[0] == ("Total of these files", "4.9 KB")  # 5000 bytes
    assert r.items[3] == ("Files scanned", "2")
    assert core.parse_types("") == set()


def test_bad_inputs(tmp_path):
    base = {"folder": str(tmp_path), "top": "10", "min_mb": "1", "types": ""}
    with pytest.raises(InputError, match="Choose a folder"):
        app.compute({**base, "folder": ""})
    with pytest.raises(InputError, match="at least 1"):
        app.compute({**base, "top": "0"})
    with pytest.raises(InputError, match="whole number"):
        app.compute({**base, "top": "2.5"})
    with pytest.raises(InputError, match="at least 0"):
        app.compute({**base, "min_mb": "-1"})
    with pytest.raises(InputError, match="not a file type"):
        app.compute({**base, "types": "mp4, ../x"})
    with pytest.raises(InputError, match="not found"):
        app.compute({**base, "folder": str(tmp_path / "nope")})
