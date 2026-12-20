import os
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

REAL_NEWEST = core.newest_time
# 'now' is the real time (whole seconds): a folder emptied by the cleaner gets a fresh change time,
# which the test of removing emptied folders relies on. Every file's age is set relative to it.
NOW = float(int(time.time()))
DAY = 86400


@pytest.fixture(autouse=True)
def mtime_only(monkeypatch):
    # Windows sets a file's creation time to the moment the test makes it and it cannot be changed, so the
    # tests age files by their last-change time alone; newest_time itself is checked separately below.
    monkeypatch.setattr(core, "newest_time", lambda st: st.st_mtime)


def make(p: Path, size: int, days_old: float):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"x" * size)
    t = NOW - days_old * DAY
    os.utime(p, (t, t))


def temp_env(tmp_path):
    temp = tmp_path / "Temp"
    make(temp / "old.log", 3000, 10)
    make(temp / "setup" / "big.cab", 5000, 30)
    make(temp / "fresh.tmp", 700, 0.5)          # 12 hours old: left alone at 2 days
    return temp, {"TEMP": str(temp), "USERPROFILE": str(tmp_path)}


def v(**kw):
    d = {"which": core.MINE, "other": "", "days": "2", "delete": False, "empty_dirs": True}
    d.update(kw)
    return d


def test_preview_lists_old_files_only(tmp_path):
    temp, env = temp_env(tmp_path)
    r = app.compute(v(), env, NOW)
    # 3000 + 5000 = 8000 bytes = 7.8 KB
    assert r.items == [("Space you can free", "7.8 KB"), ("Old files found", "2"), ("Newer files left alone", "1")]
    assert [row[1:] for row in r.rows] == [[str(Path("setup") / "big.cab"), "4.9 KB", "30", "would be deleted"],
                                           ["old.log", "2.9 KB", "10", "would be deleted"]]
    assert (temp / "old.log").exists()                                     # a preview deletes nothing


def test_delete_removes_old_files_and_emptied_folders(tmp_path):
    temp, env = temp_env(tmp_path)
    (temp / "keep-me-empty").mkdir()
    os.utime(temp / "keep-me-empty", (NOW - DAY / 2, NOW - DAY / 2))       # a new empty folder stays
    r = app.compute(v(delete=True), env, NOW)
    assert r.items[:3] == [("Space freed", "7.8 KB"), ("Files deleted", "2"), ("Could not delete (in use)", "0")]
    assert r.items[3] == ("Empty folders removed", "1")                    # 'setup' held only an old file
    assert sorted(p.name for p in temp.iterdir()) == ["fresh.tmp", "keep-me-empty"]


def test_links_inside_temp_are_not_followed(tmp_path):
    temp, env = temp_env(tmp_path)
    precious = tmp_path / "Documents"
    make(precious / "thesis.docx", 100, 400)
    try:
        (temp / "docs-link").symlink_to(precious, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("this system does not allow symbolic links")
    app.compute(v(delete=True, days="0"), env, NOW)
    assert (precious / "thesis.docx").exists()


def test_only_temp_folders_are_accepted(tmp_path):
    temp, env = temp_env(tmp_path)
    docs = tmp_path / "Documents"
    docs.mkdir()
    with pytest.raises(InputError, match="does not look like a temp folder"):
        app.compute(v(which=core.OTHER, other=str(docs)), env, NOW)
    with pytest.raises(InputError, match="not a temp folder"):
        app.compute(v(which=core.OTHER, other=str(tmp_path)), env, NOW)       # the home folder
    with pytest.raises(InputError, match="does not look like a temp folder"):
        app.compute(v(), {"TEMP": str(docs)}, NOW)                          # %TEMP% set to a wrong folder
    mytmp = tmp_path / "project tmp"
    make(mytmp / "a.bin", 10, 5)
    assert app.compute(v(which=core.OTHER, other=str(mytmp)), env, NOW).items[1] == ("Old files found", "1")


def test_newest_time_uses_the_later_of_change_and_creation():
    # a file unpacked into temp today keeps an old change time but gets a new creation time: it counts as new
    assert REAL_NEWEST(SimpleNamespace(st_mtime=1000.0, st_birthtime=5000.0)) == 5000.0
    assert REAL_NEWEST(SimpleNamespace(st_mtime=7000.0, st_birthtime=5000.0)) == 7000.0
    assert REAL_NEWEST(SimpleNamespace(st_mtime=1000.0)) == 1000.0          # no creation time (Linux)


def test_bad_input_is_refused(tmp_path):
    temp, env = temp_env(tmp_path)
    with pytest.raises(InputError, match="valid number"):
        app.compute(v(days="two"), env, NOW)
    with pytest.raises(InputError, match="at least 0"):
        app.compute(v(days="-1"), env, NOW)
    with pytest.raises(InputError, match="at most 3650"):
        app.compute(v(days="99999"), env, NOW)
    with pytest.raises(InputError, match="Choose the temp folder"):
        app.compute(v(which=core.OTHER, other=""), env, NOW)
    with pytest.raises(InputError, match="could not be found"):
        app.compute(v(which=core.WINDOWS), {"TEMP": str(temp)}, NOW)
    with pytest.raises(InputError, match="which temp folder"):
        app.compute(v(which="Everything"), env, NOW)
