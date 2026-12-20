import os
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
NOW = 4_000_000_000.0  # a fixed "now" (in 2096, later than any real creation time), so ages are exact
DAY = 86400

RUNMRU = """
HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\RunMRU
    a    REG_SZ    cmd\\1
    MRUList    REG_SZ    cba
    b    REG_SZ    \\\\192.168.1.20\\دفتر\\1
    c    REG_SZ    notepad C:\\Users\\Ali\\Desktop\\khata.txt\\1

"""
RECENTDOCS = """
HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\RecentDocs
    MRUListEx    REG_BINARY    01000000000000000000FFFFFFFF
    0    REG_BINARY    6B0068006100740061002E00
    1    REG_BINARY    720065007300

HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\RecentDocs\\.pdf
    MRUListEx    REG_BINARY    00000000FFFFFFFF
    0    REG_BINARY    620069006C006C002E00

"""


class FakeReg:
    def __init__(self, fail_delete=False):
        self.keys = {core.REG_KEYS[0][1]: RUNMRU, core.REG_KEYS[2][1]: RECENTDOCS}
        self.ran = []
        self.fail_delete = fail_delete

    def query(self, key):
        if key in self.keys:
            return 0, self.keys[key]
        return 1, "FEHLER: Der angegebene Registrierungsschlüssel bzw. Wert wurde nicht gefunden.\n"

    def run(self, args):
        self.ran.append(args)
        if self.fail_delete:
            return 1, "ERROR: Access is denied."
        self.keys.pop(args[2], None)
        return 0, "The operation completed successfully."


def w(p: Path, data=b"x", age_days=0.0) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    t = NOW - age_days * DAY
    os.utime(p, (t, t))
    return p


@pytest.fixture
def env(tmp_path):
    h = tmp_path / "Users" / "Ali"
    roaming, local = h / "AppData" / "Roaming", h / "AppData" / "Local"
    recent = roaming / "Microsoft" / "Windows" / "Recent"
    w(recent / "khata.xlsx.lnk", b"l" * 500)
    w(recent / "CNIC scan.pdf.lnk", b"l" * 500)
    w(recent / "desktop.ini", b"ini")
    w(recent / "AutomaticDestinations" / "5f7b5f1e01b83767.automaticDestinations-ms", b"a" * 2000)
    w(recent / "CustomDestinations" / "28c8b86deab549a1.customDestinations-ms", b"c" * 1000)
    w(roaming / "Microsoft" / "Office" / "Recent" / "budget.LNK", b"o" * 300)
    w(local / "Temp" / "old setup.tmp", b"t" * 4096, age_days=10)
    w(local / "Temp" / "chrome_drag" / "old.png", b"p" * 1024, age_days=3)
    w(local / "Temp" / "fresh.tmp", b"f" * 100, age_days=0.1)
    w(local / "Microsoft" / "Windows" / "Explorer" / "thumbcache_256.db", b"t" * 8192)
    w(local / "Microsoft" / "Windows" / "Explorer" / "iconcache_16.db", b"i" * 100)
    w(local / "Microsoft" / "Windows" / "WER" / "ReportArchive" / "AppCrash_x" / "Report.wer", b"r" * 700)
    w(h / "Documents" / "khata.xlsx", b"my real file")
    return {"USERPROFILE": str(h), "APPDATA": str(roaming), "LOCALAPPDATA": str(local), "TEMP": str(local / "Temp")}


def run(env, reg=None, **kw):
    v = {"recent": True, "jump": False, "temp": True, "days": "1", "thumbs": False, "wer": True, "typed": True,
         "clear": False}
    v.update(kw)
    return app.compute(v, env=env, now=NOW, reg=reg or FakeReg())


def test_reading_reg_query_output():
    assert core.count_values(RUNMRU) == ["cmd", "\\\\192.168.1.20\\دفتر", "notepad C:\\Users\\Ali\\Desktop\\khata.txt"]
    assert core.count_values(RECENTDOCS) == ["0 (REG_BINARY)", "1 (REG_BINARY)", "0 (REG_BINARY)"]
    assert core.count_values("") == [] and core.count_values("ERROR: something") == []
    assert core.reg_delete_command(core.REG_KEYS[1][1]) == ["reg", "delete", core.EXPLORER + r"\TypedPaths", "/f"]
    with pytest.raises(InputError, match="Only the listed history keys"):
        core.reg_delete_command(r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Run")


def test_dry_run_lists_and_changes_nothing(env):
    reg = FakeReg()
    r = run(env, reg)
    items = dict(r.items)
    # recent: 500 + 500 + Office 300 = 3 items; temp older than 1 day: 4096 + 1024 = 2; WER 700 = 1; registry:
    # RunMRU 3 entries + RecentDocs 3 entries = 6 entries in 2 rows -> 3 + 2 + 1 + 6 = 12 items, 7,120 bytes
    assert items["Would be cleared"] == "12 item(s), 7.0 KB"
    assert items["Recent files and jump lists"] == "3" and items["Temp files"] == "2"
    assert items["Typed history entries"] == "6"
    where = [row[1] for row in r.rows]
    assert not any("desktop.ini" in p or "fresh.tmp" in p or "thumbcache" in p or "Destinations" in p for p in where)
    assert reg.ran == [] and Path(env["TEMP"], "old setup.tmp").exists() and r.note.startswith("Dry run")


def test_clear_removes_only_the_listed_traces(env):
    reg = FakeReg()
    q = app.confirm({"recent": True, "jump": True, "temp": True, "days": "1", "wer": True, "typed": True,
                     "clear": True}, env=env, now=NOW, reg=reg)
    assert "Jump lists: 2 item(s)" in q and "pinned" in q and "Typed history (registry): 6 item(s)" in q
    r = run(env, reg, jump=True, thumbs=True, clear=True)
    recent = Path(env["APPDATA"], "Microsoft", "Windows", "Recent")
    assert sorted(p.name for p in recent.rglob("*") if p.is_file()) == ["desktop.ini"]
    assert sorted(p.name for p in Path(env["TEMP"]).rglob("*")) == ["fresh.tmp"]  # emptied folder removed too
    assert not Path(env["LOCALAPPDATA"], "Microsoft/Windows/Explorer/thumbcache_256.db").exists()
    assert Path(env["LOCALAPPDATA"], "Microsoft/Windows/Explorer/iconcache_16.db").exists()
    assert Path(env["USERPROFILE"], "Documents", "khata.xlsx").read_bytes() == b"my real file"
    assert reg.ran == [["reg", "delete", core.REG_KEYS[0][1], "/f"], ["reg", "delete", core.REG_KEYS[2][1], "/f"]]
    assert dict(r.items)["Skipped (in use)"] == "0"
    r = run(env, FakeReg(fail_delete=True), recent=False, temp=False, wer=False, clear=True)
    assert all(row[3] == "skipped: ERROR: Access is denied." for row in r.rows) and len(r.rows) == 2


def test_temp_age_and_unsafe_temp_folders(env, tmp_path):
    r = run(env, recent=False, wer=False, typed=False, days="0")
    assert dict(r.items)["Temp files"] == "3"
    r = run(env, recent=False, wer=False, typed=False, days="5")
    assert [Path(row[1]).name for row in r.rows] == ["old setup.tmp"]
    outside = dict(env, TEMP=str(tmp_path / "Temp"))
    (tmp_path / "Temp").mkdir()
    r = run(outside, recent=False, wer=False, typed=False, clear=True)
    assert r.rows == [] and "outside your user folder" in r.note
    docs = dict(env, TEMP=str(Path(env["USERPROFILE"], "Documents")))
    r = run(docs, recent=False, wer=False, typed=False, days="0", clear=True)
    assert r.rows == [] and "does not look like a temp folder" in r.note
    assert Path(env["USERPROFILE"], "Documents", "khata.xlsx").exists()


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="needs links")
def test_a_temp_folder_that_is_a_link_elsewhere_is_left_alone(env, tmp_path):
    elsewhere = tmp_path / "D" / "Temp"
    w(elsewhere / "shared.tmp", b"s", age_days=30)
    link = Path(env["LOCALAPPDATA"], "LinkedTemp")
    try:
        os.symlink(elsewhere, link, target_is_directory=True)
    except OSError:
        pytest.skip("cannot make links here")
    r = run(dict(env, TEMP=str(link)), recent=False, wer=False, typed=False, days="0", clear=True)
    assert r.rows == [] and "outside your user folder" in r.note
    assert (elsewhere / "shared.tmp").exists()


def test_bad_input_is_refused(env):
    with pytest.raises(InputError, match="Tick at least one"):
        run(env, recent=False, temp=False, wer=False, typed=False)
    with pytest.raises(InputError, match="valid number"):
        run(env, days="a week")
    with pytest.raises(InputError, match="at least 0"):
        run(env, days="-2")
    with pytest.raises(InputError, match="user folder could not be found"):
        run({"USERPROFILE": env["USERPROFILE"]})
