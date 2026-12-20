import calendar
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
PKT = timezone(timedelta(hours=5))
NOW = datetime(2026, 12, 17, 10, 0, tzinfo=timezone.utc)


def disabled_at(dt):
    """Disabled value built by hand: 03 00 00 00 + FILETIME (1970 epoch = 116444736000000000)."""
    ft = 116444736000000000 + calendar.timegm(dt.utctimetuple()) * 10_000_000
    return bytes([3, 0, 0, 0]) + ft.to_bytes(8, "little")


class FakeRegistry:
    offset = PKT
    env = {"ProgramFiles": r"C:\Program Files", "LOCALAPPDATA": r"C:\Users\Ayesha\AppData\Local"}

    def __init__(self):
        self.values = {
            ("HKCU", "Run"): {"OneDrive": r'"C:\Users\Ayesha\AppData\Local\Microsoft\OneDrive\OneDrive.exe" /background',
                              "Spotify": r"C:\Users\Ayesha\AppData\Roaming\Spotify\Spotify.exe --autostart --minimized"},
            ("HKLM", "Run"): {"SecurityHealth": r"%windir%\system32\SecurityHealthSystray.exe"},
            ("HKLM", "Run32"): {"OneDrive": r'"C:\Program Files (x86)\Old\OneDrive.exe"'},
        }
        self.states = {("HKCU", "Run", "Spotify"): disabled_at(datetime(2026, 11, 1, 7, 30, tzinfo=timezone.utc)),
                       ("HKLM", "Run", "SecurityHealth"): bytes.fromhex("060000000000000000000000")}
        self.folder = [r"C:\Users\Ayesha\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Startup\Notes.lnk"]
        self.writes = []

    def entries(self):
        out = []
        for where, hive, source, approved in core.LOCATIONS:
            if source == "folder:user":
                for p in self.folder:
                    n = p.rsplit("\\", 1)[1]
                    out.append(core.Entry(where, hive, source, approved, n, p, self.states.get((hive, approved, n))))
            for name, cmd in self.values.get((hive, approved), {}).items() if not source.startswith("folder") else []:
                out.append(core.Entry(where, hive, source, approved, name, cmd, self.states.get((hive, approved, name))))
        return out

    def write(self, hive, key, name, data):
        self.writes.append((hive, key, name, data))
        self.states[(hive, key.rsplit("\\", 1)[1], name)] = data

    def exists(self, path):
        return "Old" not in path


def test_state_bytes_and_filetime_follow_task_manager():
    assert core.is_enabled(None) and core.is_enabled(bytes.fromhex("020000000000000000000000"))
    assert core.is_enabled(bytes.fromhex("060000000000000000000000"))
    assert not core.is_enabled(bytes.fromhex("030000000000000000000000"))
    # 1970-01-01 is FILETIME 0x019DB1DED53E8000, written little-endian
    assert core.disabled_value(datetime(1970, 1, 1, tzinfo=timezone.utc)) == bytes.fromhex("03000000" "00803ed5deb19d01")
    assert core.disabled_value(NOW) == disabled_at(NOW)
    assert core.enabled_value() == bytes.fromhex("020000000000000000000000")
    assert core.disabled_since(disabled_at(NOW)) == NOW


def test_program_path_from_commands():
    env = {"windir": r"C:\Windows"}
    assert core.program_path('"C:\\A B\\x.exe" /min') == r"C:\A B\x.exe"
    assert core.program_path(r"C:\Tools\app.exe -q --x") == r"C:\Tools\app.exe"
    assert core.program_path(r"%WINDIR%\system32\SecurityHealthSystray.exe", env) == \
        r"C:\Windows\system32\SecurityHealthSystray.exe"
    assert core.program_path(r"rundll32.exe C:\x.dll,Start") == "rundll32.exe"


def test_list_shows_states_dates_and_leftovers():
    res = core.run({"action": core.LIST, "show": core.SHOW_ALL}, FakeRegistry(), NOW)
    items = dict(res.items)
    assert items["Startup programs"] == "5"
    assert items["Disabled"] == "1"
    assert items["Program missing"].startswith("1 ")       # the old 32-bit OneDrive
    names = [(r[0], r[1], r[2]) for r in res.rows]
    # this user's items first, then all users, then 32-bit, then the Startup folder
    assert names == [(1, "OneDrive", "Enabled"), (2, "Spotify", "Disabled since 01 Nov 2026 12:30"),
                     (3, "SecurityHealth", "Enabled"), (4, "OneDrive", "Enabled"), (5, "Notes.lnk", "Enabled")]
    off = core.run({"action": core.LIST, "show": core.SHOW_OFF}, FakeRegistry(), NOW)
    assert [r[1] for r in off.rows] == ["Spotify"]


def test_disable_writes_startup_approved_and_reads_back():
    reg = FakeRegistry()
    res = core.run({"action": core.DISABLE, "item": "notes.lnk"}, reg, NOW)
    assert reg.writes == [("HKCU", core.APPROVED + "\\StartupFolder", "Notes.lnk", disabled_at(NOW))]
    assert dict(res.items)["Now"] == "Disabled since 17 Dec 2026 15:00"
    res = core.run({"action": core.ENABLE, "item": "2"}, reg, NOW)
    assert reg.writes[-1] == ("HKCU", core.APPROVED + "\\Run", "Spotify", b"\x02" + bytes(11))
    assert dict(res.items)["Done"] == "enabled"


def test_dry_run_same_state_and_ambiguous_names_change_nothing():
    reg = FakeRegistry()
    res = core.run({"action": core.DISABLE, "item": "SecurityHealth", "dry_run": True}, reg, NOW)
    assert reg.writes == [] and dict(res.items)["Done"].startswith("dry run: would write 03 00 00 00")
    with pytest.raises(InputError, match="listed more than once"):
        core.run({"action": core.DISABLE, "item": "OneDrive"}, reg, NOW)
    res = core.run({"action": core.ENABLE, "item": "1"}, reg, NOW)
    assert dict(res.items)["Done"] == "already enabled; nothing changed" and reg.writes == []
    assert "administrator" in core.describe(core.pick(reg.entries(), "3"), False)


@pytest.mark.parametrize("bad", ["", "0", "9", "Skype", "x" * 300])
def test_bad_item_is_refused_with_a_message(bad):
    with pytest.raises(InputError):
        core.run({"action": core.DISABLE, "item": bad}, FakeRegistry(), NOW)
