import os
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TASKS_NONE = 'INFO: Es werden keine Aufgaben mit den angegebenen Kriterien ausgeführt.\r\n'
TASKS_CHROME = ('"System Idle Process","0","Services","0","8 K"\r\n'
                '"chrome.exe","4120","Console","1","210.344 K"\r\n'
                '"chrome.exe","4188","Console","1","38.120 K"\r\n'
                '"Code.exe","900","Console","1","99,000 K"\r\n')


def w(p: Path, data: bytes = b"x") -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return p


@pytest.fixture
def home(tmp_path):
    h = tmp_path / "Users" / "Ali"
    local, roaming = h / "AppData" / "Local", h / "AppData" / "Roaming"
    chrome = local / "Google" / "Chrome" / "User Data"
    for prof in ("Default", "Profile 1"):
        w(chrome / prof / "Preferences", b"{}")
        w(chrome / prof / "History", b"h" * 1000)
        w(chrome / prof / "Bookmarks", b"keep")
    w(chrome / "Default" / "History-journal", b"j" * 24)
    w(chrome / "Default" / "Login Data", b"secret logins")
    w(chrome / "Default" / "Network" / "Cookies", b"c" * 50)
    w(chrome / "Default" / "Cache" / "Cache_Data" / "f_000001", b"k" * 2048)
    w(chrome / "Default" / "Cache" / "Cache_Data" / "index", b"i" * 48)
    w(chrome / "System Profile" / "Preferences", b"{}")
    w(chrome / "System Profile" / "History", b"s")
    edge = local / "Microsoft" / "Edge" / "User Data" / "Default"
    w(edge / "Preferences", b"{}")
    w(edge / "History", b"e" * 500)
    w(edge / "Visited Links", b"v" * 100)
    ff = roaming / "Mozilla" / "Firefox" / "Profiles" / "x1y2.default-release"
    w(ff / "prefs.js", b"//")
    w(ff / "places.sqlite", b"history and bookmarks")
    w(ff / "cookies.sqlite", b"c" * 64)
    w(local / "Mozilla" / "Firefox" / "Profiles" / "x1y2.default-release" / "cache2" / "entries" / "AB12", b"z" * 4096)
    return {"USERPROFILE": str(h), "LOCALAPPDATA": str(local), "APPDATA": str(roaming)}


def run(env, tasks=TASKS_NONE, **kw):
    v = {"browser": core.ALL, "history": True, "cache": True, "cookies": False, "passwords": False, "clear": False}
    v.update(kw)
    return app.compute(v, env=env, tasks=tasks)


def test_running_programs_from_tasklist():
    assert core.running(TASKS_CHROME) == {"chrome.exe", "code.exe"}
    assert core.running(TASKS_NONE) == set() and core.running("") == set()


def test_dry_run_lists_without_deleting(home):
    r = run(home)
    paths = [row[3] for row in r.rows]
    local = Path(home["LOCALAPPDATA"])
    assert str(local / "Google/Chrome/User Data/Default/History") in paths
    assert str(local / "Google/Chrome/User Data/Profile 1/History") in paths
    assert not any("System Profile" in p or "Login Data" in p or "Cookies" in p or "Bookmarks" in p for p in paths)
    items = dict(r.items)
    # history 1000+24+1000 (Chrome) + 500+100 (Edge) = 2,624; caches 2,048+48 (Chrome) + 4,096 (Firefox) = 6,192
    assert items["Would be freed"] == "8.6 KB"                      # 8,816 bytes
    assert items["Browsers found"] == "Google Chrome, Microsoft Edge, Mozilla Firefox"
    assert items["Items"] == "7 of 7" and items["Browsers running now"] == "none"
    assert "Firefox history was not cleared" in r.note and r.note.startswith("Dry run")
    assert (local / "Google/Chrome/User Data/Default/History").exists()


def test_clear_skips_running_browsers_and_keeps_everything_else(home):
    local = Path(home["LOCALAPPDATA"])
    chrome = local / "Google/Chrome/User Data/Default"
    r = run(home, tasks=TASKS_CHROME, clear=True, cookies=True)
    by = {(row[0], row[2], Path(row[3].replace(" (folder)", "")).name): row[5] for row in r.rows}
    assert by[("Google Chrome", "history", "History")].startswith("skipped: Google Chrome is running")
    assert (chrome / "History").exists()
    assert by[("Microsoft Edge", "history", "History")] == "cleared"
    assert not (local / "Microsoft/Edge/User Data/Default/History").exists()
    assert (local / "Microsoft/Edge/User Data/Default/Preferences").exists()
    assert by[("Mozilla Firefox", "cache", "cache2")] == "cleared 1 file(s)"
    ff = Path(home["APPDATA"]) / "Mozilla/Firefox/Profiles/x1y2.default-release"
    assert not (ff / "cookies.sqlite").exists() and (ff / "places.sqlite").read_bytes() == b"history and bookmarks"
    assert (local / "Mozilla/Firefox/Profiles/x1y2.default-release/cache2").is_dir()  # emptied, kept
    assert "Close Google Chrome first" in r.note
    # Chrome closed: now it is cleared, but saved passwords and bookmarks stay unless that box is ticked
    r = run(home, tasks=TASKS_NONE, clear=True)
    assert not (chrome / "History").exists() and not (chrome / "Cache/Cache_Data/f_000001").exists()
    assert (chrome / "Login Data").read_bytes() == b"secret logins" and (chrome / "Bookmarks").exists()


def test_saved_passwords_only_when_ticked_with_a_warning(home):
    chrome = Path(home["LOCALAPPDATA"]) / "Google/Chrome/User Data/Default"
    q = app.confirm({"browser": "Google Chrome", "history": False, "passwords": True, "clear": True}, env=home)
    assert "WARNING: saved passwords will be DELETED" in q and "Google Chrome: saved passwords (13 B)" in q
    assert app.confirm({"browser": core.ALL, "history": True, "clear": False}, env=home) is None
    r = run(home, browser="Google Chrome", history=False, cache=False, passwords=True, clear=True)
    assert [row[5] for row in r.rows] == ["cleared"] and not (chrome / "Login Data").exists()
    assert (chrome / "History").exists()


def test_bad_choices_are_refused(home, tmp_path):
    with pytest.raises(InputError, match="Tick at least one"):
        run(home, history=False, cache=False)
    with pytest.raises(InputError, match="Choose a browser"):
        run(home, browser="Netscape")
    with pytest.raises(InputError, match="user folder could not be found"):
        run({"LOCALAPPDATA": home["LOCALAPPDATA"]})
    with pytest.raises(InputError, match="Could not check which browsers are running"):
        run(home, tasks=None, clear=True)
    # app data that points outside the user folder is never touched
    other = dict(home, USERPROFILE=str(tmp_path / "Users" / "Someone"))
    r = run(other, clear=True)
    assert r.rows == [] and "outside your user folder" in r.note
    assert (Path(home["LOCALAPPDATA"]) / "Microsoft/Edge/User Data/Default/History").exists()
    r = run(home, browser="Vivaldi")
    assert "Vivaldi was not found" in r.note and r.rows == []


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="needs links")
def test_links_in_cache_folders_are_not_followed(home, tmp_path):
    precious = w(tmp_path / "Documents" / "thesis.docx", b"thesis")
    cache = Path(home["LOCALAPPDATA"]) / "Microsoft/Edge/User Data/Default/Cache"
    w(cache / "data_1", b"d")
    try:
        os.symlink(precious.parent, cache / "docs", target_is_directory=True)
    except OSError:
        pytest.skip("cannot make links here")
    r = run(home, browser="Microsoft Edge", history=False, clear=True)
    assert [row[5] for row in r.rows] == ["cleared 1 file(s)"] and "1 link(s)" in r.note
    assert precious.read_bytes() == b"thesis"
