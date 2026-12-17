import os
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

NOW = 1_750_000_000.0  # a fixed "now" so the tests never depend on the clock
H, D = 3600, 86400


def put(folder: Path, rel: str, age_seconds: float, data: bytes = b"x"):
    p = folder / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    t = NOW - age_seconds
    os.utime(p, (t, t))
    return p


def base(folder, **kw):
    return {"folder": str(folder), "days": "7", "types": "", "recursive": True, "skip_noisy": True,
            "limit": "1000", **kw}


def setup(tmp_path):
    put(tmp_path, "report.docx", 1 * H, b"12345")
    put(tmp_path, "work/budget.xlsx", 3 * D, b"123")
    put(tmp_path, "old.pdf", 10 * D)
    put(tmp_path, "edge.txt", 7 * D + 1)          # just outside 7 x 24 hours
    put(tmp_path, ".git/index", 1 * H)            # hidden folder skipped
    put(tmp_path, "camera.jpg", -2 * D)           # dated in the future


def test_last_seven_days_by_hand(tmp_path):
    setup(tmp_path)
    r = app.compute(base(tmp_path), now=NOW)
    # camera.jpg (future) first, then report.docx (1 hour), budget.xlsx (3 days); not old.pdf, edge.txt, .git
    assert [row[3] for row in r.rows] == ["camera.jpg", "report.docx", "budget.xlsx"]
    assert [row[1] for row in r.rows] == ["in the future", "1 hour ago", "3 days ago"]
    assert dict(r.items)["Files found"] == "3"
    assert dict(r.items)["Their total size"] == "9 B"  # 1 + 5 + 3 bytes
    assert "date in the future" in r.note


def test_fraction_of_a_day_and_types(tmp_path):
    setup(tmp_path)
    r = app.compute(base(tmp_path, days="0.5"), now=NOW)  # last 12 hours
    assert [row[3] for row in r.rows] == ["camera.jpg", "report.docx"]
    r = app.compute(base(tmp_path, days="30", types="xlsx, .PDF"), now=NOW)
    assert [row[3] for row in r.rows] == ["budget.xlsx", "old.pdf"]
    assert dict(r.items)["Files checked"] == "2"


def test_subfolders_noisy_folders_and_limit(tmp_path):
    setup(tmp_path)
    names = [row[3] for row in app.compute(base(tmp_path, recursive=False), now=NOW).rows]
    assert "budget.xlsx" not in names
    names = [row[3] for row in app.compute(base(tmp_path, skip_noisy=False), now=NOW).rows]
    assert "index" in names
    r = app.compute(base(tmp_path, limit="1"), now=NOW)
    assert len(r.rows) == 1 and "Only the newest 1 of 3" in r.note


def test_age_words():
    assert core.age_text(NOW - 30, NOW) == "just now"
    assert core.age_text(NOW - 90, NOW) == "1 minute ago"
    assert core.age_text(NOW - 2 * H - 59, NOW) == "2 hours ago"
    assert core.age_text(NOW - D, NOW) == "1 day ago"


def test_nothing_found(tmp_path):
    put(tmp_path, "a.txt", 100 * D)
    r = app.compute(base(tmp_path), now=NOW)
    assert r.rows == [] and dict(r.items)["Newest change"] == "—" and "No files changed" in r.note


def test_bad_inputs_are_refused(tmp_path):
    with pytest.raises(InputError, match="Choose a folder or drive"):
        app.compute(base(""), now=NOW)
    with pytest.raises(InputError, match="greater than 0"):
        app.compute(base(tmp_path, days="0"), now=NOW)
    with pytest.raises(InputError, match="valid number"):
        app.compute(base(tmp_path, days="a week"), now=NOW)
    with pytest.raises(InputError, match="at most 36500"):
        app.compute(base(tmp_path, days="1000000000"), now=NOW)
    with pytest.raises(InputError, match="valid number"):  # exponent forms are not plain numbers
        app.compute(base(tmp_path, days="1e9"), now=NOW)
    with pytest.raises(InputError, match="at least 1"):
        app.compute(base(tmp_path, limit="0"), now=NOW)
    with pytest.raises(InputError, match="not a file type"):
        app.compute(base(tmp_path, types="d/o/c"), now=NOW)


class FakeEntry:
    name = "link"

    def is_symlink(self):
        return False


def test_links_and_junctions_are_not_followed(tmp_path):
    import stat as st_mod
    import types
    setup(tmp_path)
    try:
        os.symlink(tmp_path, tmp_path / "work" / "loop", target_is_directory=True)  # points back up
    except (OSError, NotImplementedError):
        pytest.skip("this system cannot make symlinks")
    r = app.compute(base(tmp_path), now=NOW)
    assert [row[3] for row in r.rows] == ["camera.jpg", "report.docx", "budget.xlsx"]  # each once
    # a Windows junction looks like a plain folder except for its reparse tag
    junction = types.SimpleNamespace(st_mode=st_mod.S_IFDIR, st_reparse_tag=0xA0000003)
    plain = types.SimpleNamespace(st_mode=st_mod.S_IFDIR, st_reparse_tag=0)
    assert core.is_link(FakeEntry(), junction) and not core.is_link(FakeEntry(), plain)


def test_system_folder_names_and_wrong_future_dates(tmp_path):
    setup(tmp_path)
    put(tmp_path, "projects/windows/app.py", 2 * H)  # a project folder called "windows" is still searched
    put(tmp_path, "temp/scratch.txt", 2 * H)         # a Temp folder is skipped, and the note says so
    r = app.compute(base(tmp_path), now=NOW)
    assert [row[3] for row in r.rows] == ["camera.jpg", "report.docx", "app.py", "budget.xlsx"]
    assert "2 hidden or system folder(s) were not searched" in r.note  # .git and temp
    # camera.jpg's date is 2 days in the future, so the newest real change is report.docx, 1 hour ago
    assert dict(r.items)["Newest change"] == datetime.fromtimestamp(NOW - H).strftime("%Y-%m-%d %H:%M")
