from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

HS = core.HIDDEN | core.SYSTEM
def make_lnk(target="", arguments="", working_dir="", relative="", ansi_path=False):
    """A shortcut built field by field from Microsoft's [MS-SHLLINK] description (LinkInfo + StringData)."""
    flags = 0x80                                    # IsUnicode
    body = b""
    if target:
        flags |= 0x02                               # HasLinkInfo
        volume = (20).to_bytes(4, "little") + (3).to_bytes(4, "little") + (0x1234).to_bytes(4, "little") \
            + (16).to_bytes(4, "little")            # size, drive type 3 (fixed), serial, label offset -> ""
        volume += b"\x00\x00\x00\x00"
        if ansi_path:
            hdr = 0x1C
            base = target.encode("cp1252") + b"\x00"
            vol_off, base_off = hdr, hdr + len(volume)
            suffix_off = base_off + len(base)
            rest = volume + base + b"\x00"
            fields = [vol_off, base_off, 0, suffix_off]
        else:
            hdr = 0x24
            vol_off = hdr
            base_off = vol_off + len(volume)
            suffix_off = base_off + 1
            ubase_off = suffix_off + 1
            ubase = target.encode("utf-16-le") + b"\x00\x00"
            usuffix_off = ubase_off + len(ubase)
            rest = volume + b"\x00" + b"\x00" + ubase + b"\x00\x00"
            fields = [vol_off, base_off, 0, suffix_off, ubase_off, usuffix_off]
        head = hdr.to_bytes(4, "little") + (1).to_bytes(4, "little") + b"".join(f.to_bytes(4, "little") for f in fields)
        info = head + rest
        body += (len(info) + 4).to_bytes(4, "little") + info
    for bit, text in ((0x08, relative), (0x10, working_dir), (0x20, arguments)):
        if text:
            flags |= bit
            body += len(text).to_bytes(2, "little") + text.encode("utf-16-le")
    header = (0x4C).to_bytes(4, "little") + bytes.fromhex("0114020000000000c000000000000046") \
        + flags.to_bytes(4, "little") + b"\x00" * (0x4C - 24)
    return header + body


class Fake:
    def __init__(self, attrs, drives=()):
        self.a, self.drives, self.set = attrs, list(drives), []

    def usb_drives(self):
        return self.drives

    def attrs(self, path):
        return self.a.get(Path(path).name, 0)

    def set_attrs(self, path, value):
        self.set.append((Path(path).name, value))
        self.a[Path(path).name] = value
        return ""

    def autorun_policy(self):
        return core.policy_text(None, False)


def infected(tmp_path):
    d = tmp_path / "E"
    d.mkdir()
    (d / "autorun.inf").write_text("[AutoRun]\r\nopen=RECYCLER\\x.exe -run\r\nicon=RECYCLER\\x.exe,0\r\n"
                                   "shell\\open\\command=RECYCLER\\x.exe\r\n", encoding="ascii")
    (d / "RECYCLER").mkdir()
    (d / "RECYCLER" / "x.exe").write_bytes(b"MZ")
    (d / "Photos").mkdir()
    (d / "\u00a0").mkdir()
    (d / "System Volume Information").mkdir()
    (d / "Photos.lnk").write_bytes(make_lnk(r"C:\Windows\System32\cmd.exe",
                                            "/c start wscript.exe /e:VBScript.Encode \u00a0\\run.vbe & start explorer Photos"))
    (d / "Accounts.lnk").write_bytes(make_lnk(r"D:\Shop\accounts.xlsx", ansi_path=True))
    (d / "holiday.jpg.exe").write_bytes(b"MZ")
    (d / "setup.exe").write_bytes(b"MZ")
    (d / "notes.txt").write_text("hello")
    attrs = {"Photos": HS | 0x10, "\u00a0": core.HIDDEN | 0x10, "System Volume Information": HS | 0x10,
             "autorun.inf": HS, "holiday.jpg.exe": core.HIDDEN}
    return d, Fake(attrs, [str(d)])


def test_shortcut_files_are_read_without_opening_them():
    sc = core.read_shortcut(make_lnk(r"C:\Windows\System32\cmd.exe", "/c start x.vbs", r"C:\Windows"))
    assert sc.target == r"C:\Windows\System32\cmd.exe" and sc.arguments == "/c start x.vbs"
    assert sc.working_dir == r"C:\Windows"
    assert core.read_shortcut(make_lnk(r"D:\Shop\accounts.xlsx", ansi_path=True)).target == r"D:\Shop\accounts.xlsx"
    assert core.read_shortcut(make_lnk(relative=r"..\Docs\fee.pdf")).target == r"..\Docs\fee.pdf"
    with pytest.raises(InputError, match="not a Windows shortcut"):
        core.read_shortcut(b"MZ" + b"\x00" * 100)
    with pytest.raises(InputError, match="damaged"):
        core.read_shortcut(make_lnk(r"C:\x.exe", "args")[:-4])


def test_autorun_inf_is_read_like_windows_reads_it():
    e = core.parse_autorun("; comment\n[autorun]\nOPEN = \"My Files\\go.exe\" /q\nlabel=Ali's USB\n[other]\nopen=no")
    assert e == {"open": '"My Files\\go.exe" /q', "label": "Ali's USB"}
    assert core.first_file(e["open"]) == "My Files\\go.exe"        # the quoted path with a space stays whole
    assert core.autorun_starts({"shell\\scan\\command": "a.bat", "icon": "x.ico"}) == ["a.bat"]
    assert core.first_file('"My Files\\go.exe" /q') == "My Files\\go.exe"
    assert core.first_file("RECYCLER\\a.exe -q") == "RECYCLER\\a.exe"


def test_infected_drive_findings_in_order(tmp_path):
    d, fake = infected(tmp_path)
    res = core.run({"where": core.ALL_USB, "action": core.CHECK}, fake)
    items = dict(res.items)
    assert items["Result"] == "Signs of a USB virus found"
    assert items["Dangerous"] == "3" and items["To check"] == "3" and items["Changes made"] == "0"
    danger = [r[2] for r in res.rows if r[0] == "Danger"]
    assert danger == ["autorun.inf", "holiday.jpg.exe", "Photos.lnk"]
    auto = next(r for r in res.rows if r[2] == "autorun.inf")
    assert "RECYCLER\\x.exe (the file is on the drive)" in auto[3] and "It is hidden." in auto[3]
    lnk = next(r for r in res.rows if r[2] == "Photos.lnk")[3]
    assert 'same name as the hidden folder "Photos"' in lnk and "runs cmd.exe" in lnk
    assert "a program pretending to be a .jpg file, it is hidden" in next(r for r in res.rows if r[2] == "holiday.jpg.exe")[3]
    warnings = sorted(r[2] for r in res.rows if r[0] == "Warning")
    assert warnings == ["'\\xa0'", "Photos", "setup.exe"]
    assert [r[2] for r in res.rows if r[0] == "Info"] == ["Accounts.lnk"]
    assert not any("System Volume" in r[2] for r in res.rows)
    assert (d / "autorun.inf").exists()                      # checking changes nothing


def test_fix_renames_autorun_and_unhides_folders_without_deleting(tmp_path):
    d, fake = infected(tmp_path)
    (d / "autorun.inf.disabled").write_text("from an earlier fix")
    found, _ = core.scan_root(d, fake.attrs)
    q = core.describe(core.plan(found, core.FIX_ALL))
    assert "to autorun.inf.disabled (2)" in q and "Nothing is deleted." in q
    res = core.run({"where": core.CHOSEN, "folder": str(d), "action": core.FIX_ALL}, fake)
    assert (d / "autorun.inf.disabled (2)").exists() and not (d / "autorun.inf").exists()
    assert (d / "autorun.inf.disabled").read_text() == "from an earlier fix"
    assert sorted(fake.set) == [("Photos", 0x10), ("\u00a0", 0x10)]     # hidden and system bits cleared
    assert dict(res.items)["Changes made"] == "3"
    assert (d / "holiday.jpg.exe").exists() and (d / "Photos.lnk").exists()   # only reported, never deleted
    again = core.run({"where": core.CHOSEN, "folder": str(d), "action": core.DISABLE}, fake)
    assert "nothing for this action to change" in again.note


def test_clean_drive_vaccine_folder_policy_and_refusals(tmp_path):
    d = tmp_path / "F"
    d.mkdir()
    (d / "autorun.inf").mkdir()
    (d / "Assignments").mkdir()
    res = core.run({"where": core.CHOSEN, "folder": str(d)}, Fake({}))
    assert dict(res.items)["Result"] == "Nothing suspicious"
    assert res.rows[0][0] == "Info" and "vaccine" in res.rows[0][3]
    assert core.policy_text(0x95, True) == "off (turned off by policy); AutoPlay pop-up is off"
    assert core.policy_text(0x91, False).startswith("Windows 7 and later")
    with pytest.raises(InputError, match="No USB drive is plugged in"):
        core.run({"where": core.ALL_USB}, Fake({}, []))
    with pytest.raises(InputError, match="not found"):
        core.run({"where": core.CHOSEN, "folder": str(tmp_path / "nope")}, Fake({}))
    with pytest.raises(InputError, match="Choose the drive"):
        core.run({"where": core.CHOSEN, "folder": " "}, Fake({}))
    with pytest.raises(InputError, match="Choose what to do"):
        core.run({"where": core.CHOSEN, "folder": str(d), "action": "Delete everything"}, Fake({}))
