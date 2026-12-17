import re
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

NOW = datetime(2026, 12, 17, 18, 5)
RUN_REG = ("Windows Registry Editor Version 5.00\r\n\r\n"
           "[HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion\\Run]\r\n"
           "\"OneDrive\"=\"\\\"C:\\\\Users\\\\Ali\\\\AppData\\\\Local\\\\Microsoft\\\\OneDrive\\\\OneDrive.exe\\\" /background\"\r\n"
           "\"Shop Accounts\"=hex(2):43,00,3a,00,5c,00,\\\r\n  41,00,00,00\r\n\r\n")
ENV_REG = ("Windows Registry Editor Version 5.00\r\n\r\n[HKEY_CURRENT_USER\\Environment]\r\n"
           "\"Path\"=\"C:\\\\Tools\"\r\n@=\"\"\r\n\r\n[HKEY_CURRENT_USER\\Environment\\Sub]\r\n\r\n")


class Fake:
    view64 = True

    def __init__(self, files):
        self.files, self.calls = files, []

    def export(self, args):
        self.calls.append(args)
        key, path = args[2], Path(args[3])
        if path.exists():
            raise AssertionError("must never export over an existing file")
        text = self.files.get(key)
        if text is None:
            return 1, "ERROR: The system was unable to find the specified registry key or value."
        path.write_bytes(b"\xff\xfe" + text.encode("utf-16-le"))
        return 0, "The operation completed successfully."


def test_keys_in_every_spelling_become_one_form():
    assert core.normalize_key("hkcu\\Software\\7-Zip\\") == "HKEY_CURRENT_USER\\Software\\7-Zip"
    assert core.normalize_key("Computer\\HKEY_LOCAL_MACHINE\\SOFTWARE\\X") == "HKEY_LOCAL_MACHINE\\SOFTWARE\\X"
    assert core.normalize_key('"HKCU\\Environment"') == "HKEY_CURRENT_USER\\Environment"
    mime = r"HKCR\MIME\Database\Content Type\text/html"          # "/" is part of a key name, not a separator
    assert core.normalize_key(mime) == r"HKEY_CLASSES_ROOT\MIME\Database\Content Type\text/html"
    assert core.file_name(core.normalize_key(mime)) == "HKCR-MIME-Database-Content Type-text-html.reg"
    assert core.short_name("HKEY_CURRENT_USER\\Environment") == "HKCU\\Environment"
    assert core.file_name("HKEY_CURRENT_USER\\Software\\A: B?") == "HKCU-Software-A-B.reg"
    long = core.file_name("HKEY_CURRENT_USER\\" + "\\".join(["Folder"] * 40))
    # cut to 110 characters (here ending on a "-", which is dropped), then "-" and 8 hex digits of a hash
    assert len(long) <= 110 + 1 + 8 + 4 and re.fullmatch(r"HKCU(-Folder)+-[0-9a-f]{8}\.reg", long)


def test_plan_drops_repeats_and_keys_inside_other_keys():
    keys, notes = core.plan("Environment variables (PATH and others)", "HKCU\\Environment\\Sub\nhkcu\\environment\n# a note")
    assert keys == ["HKEY_CURRENT_USER\\Environment",
                    "HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Control\\Session Manager\\Environment"]
    assert notes == ["HKCU\\environment was listed twice; it is backed up once.",
                     "HKCU\\Environment\\Sub is inside HKCU\\Environment, so it is already in that file."]
    # "Run" must not count as inside "RunOnce" (a plain prefix match would say it is)
    keys, notes = core.plan(core.TYPED, "HKCU\\Software\\X\\Run\nHKCU\\Software\\X\\RunOnce")
    assert len(keys) == 2 and notes == []


def test_backup_writes_dated_folder_checks_files_and_joins(tmp_path):
    fake = Fake({"HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion\\Run": RUN_REG,
                 "HKEY_CURRENT_USER\\Environment": ENV_REG})
    (tmp_path / "Registry backup 2026-12-17 1805").mkdir()           # an earlier backup this minute
    v = {"keys": "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run\nHKCU\\Environment\nHKCU\\Software\\Gone",
         "folder": str(tmp_path), "combine": True}
    res = core.run(v, fake, NOW)
    out = tmp_path / "Registry backup 2026-12-17 1805 (2)"
    assert dict(res.items)["Saved in"] == str(out) and dict(res.items)["Keys backed up"] == "2 of 3"
    assert fake.calls[0][-1] == "/reg:64" and "/y" not in fake.calls[0]
    # Run: 1 key, 2 values (the hex continuation line is not a value); Environment: 2 keys, 2 values (@ counts)
    assert res.rows[0][2:4] == [1, 2] and res.rows[1][2:4] == [2, 2]
    assert res.rows[2][4] == "NOT backed up: this key does not exist on this PC"
    assert dict(res.items)["Keys and values saved"] == "3 keys, 4 values"
    joined = (out / "All keys together.reg").read_bytes()
    text = joined.decode("utf-16")
    assert joined[:2] == b"\xff\xfe" and text.count("Windows Registry Editor Version 5.00") == 1
    assert core.check_reg(text) == (3, 4)


def test_dry_run_and_all_failed_leave_nothing_behind(tmp_path):
    res = core.run({"preset": "Startup programs (Run and RunOnce)", "keys": "", "folder": str(tmp_path),
                    "dry_run": True}, Fake({}), NOW)
    assert len(res.rows) == 4 and list(tmp_path.iterdir()) == []
    res = core.run({"keys": "HKCU\\Nope", "folder": str(tmp_path)}, Fake({}), NOW)
    assert dict(res.items)["Saved in"] == "nothing saved" and list(tmp_path.iterdir()) == []


def test_bad_keys_and_folders_are_refused_with_a_message(tmp_path):
    with pytest.raises(InputError, match="not a registry root"):
        core.normalize_key("HKEY_SOMETHING\\Software")
    with pytest.raises(InputError, match="empty part"):
        core.normalize_key("HKCU\\Software\\\\X")
    with pytest.raises(InputError, match="too large or protected"):
        core.normalize_key("HKLM")
    with pytest.raises(InputError, match="at least one registry key"):
        core.run({"keys": "  \n", "folder": str(tmp_path)}, Fake({}), NOW)
    with pytest.raises(InputError, match="Folder not found"):
        core.run({"keys": "HKCU\\Environment", "folder": str(tmp_path / "missing")}, Fake({}), NOW)
    with pytest.raises(InputError, match="at most 50"):
        core.run({"keys": "\n".join(f"HKCU\\K{i}" for i in range(51)), "folder": str(tmp_path)}, Fake({}), NOW)
    with pytest.raises(InputError, match="does not start like"):
        core.check_reg("hello")
