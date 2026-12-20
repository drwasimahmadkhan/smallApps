import os
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
NOW = 1_765_000_000.0          # a fixed "now" so ages are exact
DAY = 86400


def put(folder, name, age_days, data=b"x"):
    p = folder / name
    p.write_bytes(data)
    t = NOW - age_days * DAY
    os.utime(p, (t, t))
    return p


def base(folder, **kw):
    v = {"folder": str(folder), "rule": "Everything", "days": "30", "repeats": True, "review": "_Cleaned up",
         "action": "Preview"}
    v.update(kw)
    return v


def test_rule_by_type_and_age(tmp_path):
    put(tmp_path, "setup.exe", 45, b"x" * 2048)
    put(tmp_path, "new.exe", 5)
    put(tmp_path, "old.pdf", 90)
    put(tmp_path, "edge.msi", 30)                     # exactly 30 days counts as "older than 30"
    r = app.compute(base(tmp_path, rule="Installers (.exe .msi .apk)"), now=NOW)
    assert [row[0] for row in r.rows] == ["edge.msi", "setup.exe"]
    assert r.rows[1][1:4] == ["2.0 KB", "45", "EXE older than 30 day(s)"]
    assert r.items[0] == ("Files to tidy", "2")
    assert (tmp_path / "setup.exe").exists()          # preview moves nothing


def test_repeat_downloads_need_identical_content(tmp_path):
    put(tmp_path, "bill.pdf", 2, b"same bill")
    put(tmp_path, "bill (1).pdf", 1, b"same bill")
    put(tmp_path, "bill(2).pdf", 1, b"same bill")       # Firefox style, no space
    put(tmp_path, "bill (3).pdf", 1, b"other bill")     # same name pattern, different bytes: kept
    put(tmp_path, "photo (1).jpg", 1, b"no original")
    r = app.compute(base(tmp_path), now=NOW)
    assert {row[0]: row[3] for row in r.rows} == {"bill (1).pdf": "repeat download of bill.pdf",
                                                    "bill(2).pdf": "repeat download of bill.pdf"}
    assert r.items[2] == ("Repeat downloads", "2")


def test_move_then_put_back(tmp_path):
    put(tmp_path, "a.zip", 60, b"zip")
    put(tmp_path, "b.zip", 60, b"zip2")
    put(tmp_path, "keep.zip", 3)
    (tmp_path / "_Cleaned up").mkdir()
    (tmp_path / "_Cleaned up" / "a.zip").write_bytes(b"older clean-up")   # name already taken there
    r = app.compute(base(tmp_path, rule="Archives (.zip .rar .7z)", action="Move them to the review folder"), now=NOW)
    review = tmp_path / "_Cleaned up"
    assert r.items[0] == ("Files moved", "2 of 2")
    assert (review / "a (2).zip").read_bytes() == b"zip" and (review / "a.zip").read_bytes() == b"older clean-up"
    assert sorted(p.name for p in tmp_path.glob("*.zip")) == ["keep.zip"]
    r = app.compute(base(tmp_path, action="Put back the last clean-up"), now=NOW)
    assert r.items[0] == ("Files put back", "2")
    assert (tmp_path / "a.zip").read_bytes() == b"zip" and (tmp_path / "b.zip").exists()


def test_unfinished_downloads_from_today_are_left(tmp_path):
    put(tmp_path, "movie.mp4.crdownload", 0.2)
    put(tmp_path, "dead.part", 10)
    put(tmp_path, "desktop.ini", 400)
    r = app.compute(base(tmp_path, days="0"), now=NOW)
    assert [row[0] for row in r.rows] == ["dead.part"]
    r = app.compute(base(tmp_path, rule="Unfinished downloads (.crdownload .part)", days="7"), now=NOW)
    assert r.rows[0][3] == "unfinished download older than 7 day(s)"


def test_bad_inputs_refused(tmp_path):
    with pytest.raises(InputError, match="Choose the Downloads"):
        app.compute(base(""))
    with pytest.raises(InputError, match="not found"):
        app.compute(base(tmp_path / "nope"))
    with pytest.raises(InputError, match="at least 0"):
        app.compute(base(tmp_path, days="-3"))
    with pytest.raises(InputError, match="valid number"):
        app.compute(base(tmp_path, days="a month"))
    with pytest.raises(InputError, match="different from"):
        app.compute(base(tmp_path, review=str(tmp_path)))
    with pytest.raises(InputError, match="nothing to put back"):
        app.compute(base(tmp_path, action="Put back the last clean-up"))
