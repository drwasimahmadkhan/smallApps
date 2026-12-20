from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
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
    def __init__(self, tmp, existing=(), approved=None):
        self.user, self.common = tmp / "Startup", tmp / "CommonStartUp"
        self.user.mkdir(exist_ok=True)
        self.common.mkdir(exist_ok=True)
        self.existing, self.appr, self.made = set(existing), approved or {}, []
        self.default_keep = str(tmp / "Removed startup items")

    def folders(self):
        return [(core.USER, str(self.user)), (core.COMMON, str(self.common))]

    def approved(self, scope):
        return self.appr.get(scope, {})

    def exists(self, path):
        return path in self.existing

    def drive_present(self, root):
        return root.upper() != "Z:\\"

    def make_shortcut(self, lnk, target, arguments, workdir):
        self.made.append((Path(lnk).name, target, arguments, workdir))
        Path(lnk).write_bytes(make_lnk(target, arguments, workdir))
        return ""


ENV = {"WINDIR": r"C:\Windows", "LOCALAPPDATA": r"C:\Users\Ali\AppData\Local"}


def setup(tmp_path):
    fake = Fake(tmp_path, existing={r"C:\Users\Ali\AppData\Local\WhatsApp\WhatsApp.exe", r"C:\Windows\notepad.exe"},
                approved={core.USER: {"Notes.lnk": bytes([3, 0, 0, 0]) + bytes(8)}})
    (fake.user / "WhatsApp.lnk").write_bytes(make_lnk(r"%LOCALAPPDATA%\WhatsApp\WhatsApp.exe", "--startup"))
    (fake.user / "Old printer tool.lnk").write_bytes(make_lnk(r"C:\Program Files\HP\Old\hpstatus.exe"))
    (fake.user / "Notes.lnk").write_bytes(make_lnk(r"C:\Windows\notepad.exe", r"D:\notes.txt"))
    (fake.user / "Backup.lnk").write_bytes(make_lnk(r"Z:\Tools\backup.exe"))
    (fake.user / "desktop.ini").write_text("[.ShellClassInfo]")
    (fake.user / "start shop.bat").write_text("@echo off")
    (fake.common / "Bank site.url").write_text("[InternetShortcut]\r\nURL=https://example.com/login\r\n")
    (fake.common / "broken.lnk").write_bytes(b"not a shortcut at all")
    return fake


def test_list_reads_targets_states_and_task_manager(tmp_path):
    fake = setup(tmp_path)
    res = core.run({"action": core.LIST}, fake, ENV)
    names = [r[1] for r in res.rows]
    assert names == ["Backup.lnk", "Notes.lnk", "Old printer tool.lnk", "start shop.bat", "WhatsApp.lnk",
                     "Bank site.url", "broken.lnk"]                 # desktop.ini is left out
    rows = {r[1]: r for r in res.rows}
    assert rows["WhatsApp.lnk"][4:7] == [r"%LOCALAPPDATA%\WhatsApp\WhatsApp.exe", "--startup", "OK"]
    assert rows["Old printer tool.lnk"][6] == "BROKEN (target missing)"
    assert rows["Backup.lnk"][6] == "Drive not connected"
    assert rows["Notes.lnk"][6] == "OK; switched off in Task Manager"
    assert rows["start shop.bat"][3] == "Runs itself"
    assert rows["Bank site.url"][3:5] == ["Web link", "https://example.com/login"]
    assert rows["broken.lnk"][6].startswith("BROKEN") and "not a Windows shortcut" in rows["broken.lnk"][6]
    items = dict(res.items)
    assert items["Startup items"] == "7" and items["Start at sign-in"] == "6"
    assert items["Broken shortcuts"] == "Old printer tool.lnk, broken.lnk"


def test_remove_broken_moves_without_deleting_and_put_back(tmp_path):
    fake = setup(tmp_path)
    keep = tmp_path / "Removed startup items"
    keep.mkdir()
    (keep / "broken.lnk").write_text("removed last month")          # same name already kept: must not be replaced
    q = core.describe({"action": core.REMOVE_BROKEN}, core.scan(fake, ENV), [], str(keep))
    assert q.startswith("Move these 2 broken shortcut(s)")
    dry = core.run({"action": core.REMOVE_BROKEN, "dry_run": True}, fake, ENV)
    assert dict(dry.items)["Would move"] == "2" and (fake.user / "Old printer tool.lnk").exists()
    res = core.run({"action": core.REMOVE_BROKEN}, fake, ENV)
    assert dict(res.items)["Moved out of startup"] == "2 of 2"
    assert (keep / "broken (2).lnk").exists() and (keep / "broken.lnk").read_text() == "removed last month"
    assert not (fake.common / "broken.lnk").exists() and (keep / "Old printer tool.lnk").exists()
    back = core.run({"action": core.RESTORE, "item": "old printer tool"}, fake, ENV)
    assert dict(back.items)["Put back"] == "Old printer tool.lnk" and (fake.user / "Old printer tool.lnk").exists()


def test_remove_by_number_and_add_a_shortcut(tmp_path):
    fake = setup(tmp_path)
    res = core.run({"action": core.REMOVE, "item": "5"}, fake, ENV)              # 5th row: WhatsApp.lnk
    assert not (fake.user / "WhatsApp.lnk").exists() and "WhatsApp.lnk" in res.rows[0][2]
    target = tmp_path / "Shop Accounts.exe"
    target.write_bytes(b"MZ")
    (fake.user / "Shop Accounts.lnk").write_bytes(b"older one")
    out = core.run({"action": core.ADD, "target": str(target), "arguments": " --minimized ", "scope": core.USER},
                   fake, ENV)
    assert dict(out.items)["Added"] == "Shop Accounts (2).lnk"                   # never replaces the old shortcut
    assert fake.made == [("Shop Accounts (2).lnk", str(target), "--minimized", str(tmp_path))]
    made = core.read_shortcut((fake.user / "Shop Accounts (2).lnk").read_bytes())
    assert made.target == str(target) and made.arguments == "--minimized"
    q = core.describe({"action": core.ADD, "target": str(target), "name": "Khata", "scope": core.COMMON}, [], [], "")
    assert 'shortcut "Khata.lnk"' in q and "needs administrator rights" in q


def test_expand_and_url_reading():
    assert core.expand(r"%windir%\System32\x.exe", ENV) == r"C:\Windows\System32\x.exe"
    assert core.expand(r"%NOPE%\x.exe", ENV) == r"%NOPE%\x.exe"
    assert core.read_url(b"[InternetShortcut]\nurl = https://a.example/b \n") == "https://a.example/b"
    assert core.approved_off(bytes([7, 0])) and not core.approved_off(bytes([2, 0])) and not core.approved_off(None)


def test_bad_input_is_refused_with_a_message(tmp_path):
    fake = setup(tmp_path)
    with pytest.raises(InputError, match="no item 99"):
        core.run({"action": core.REMOVE, "item": "99"}, fake, ENV)
    with pytest.raises(InputError, match="no startup item called"):
        core.run({"action": core.REMOVE, "item": "Skype"}, fake, ENV)
    with pytest.raises(InputError, match="File not found"):
        core.run({"action": core.ADD, "target": str(tmp_path / "missing.exe")}, fake, ENV)
    target = tmp_path / "app.exe"
    target.write_bytes(b"MZ")
    with pytest.raises(InputError, match="cannot contain"):
        core.run({"action": core.ADD, "target": str(target), "name": "a/b"}, fake, ENV)
    with pytest.raises(InputError, match="cannot be used as a file name"):
        core.run({"action": core.ADD, "target": str(target), "name": "CON"}, fake, ENV)
    with pytest.raises(InputError, match="No removed item"):
        core.run({"action": core.RESTORE, "item": "Nothing"}, fake, ENV)
