import csv
import struct
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.files import WalkStats
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def lnk(local=None, unicode_local=False, net=None, suffix="", env=None, relative=None, idlist=None) -> bytes:
    """A .lnk file built by hand from the MS-SHLLINK layout (header, item list, LinkInfo, strings, extra data)."""
    flags = 0x80                                                         # IsUnicode
    body = b""
    if idlist is not None:
        flags |= 0x1
        body += struct.pack("<H", len(idlist)) + idlist
    if local is not None or net is not None:
        flags |= 0x2
        head = 0x24 if unicode_local else 0x1C
        tail = b""
        vol_off = base_off = net_off = 0
        if local is not None:
            vol_off = head + len(tail)
            tail += struct.pack("<4I", 0x11, 3, 0x1234, 0x10) + b"\0"         # VolumeID: fixed drive, no label
            base_off = head + len(tail)
            tail += (local if not unicode_local else "?").encode("cp1252", "replace") + b"\0"
        if net is not None:
            net_off = head + len(tail)
            tail += struct.pack("<5I", 0x14 + len(net) + 1, 0, 0x14, 0, 0) + net.encode("cp1252") + b"\0"
        suffix_off = head + len(tail)
        tail += suffix.encode("cp1252") + b"\0"
        extra = b""
        if unicode_local:
            base_u = head + len(tail)
            tail += (local + "\0").encode("utf-16-le")
            suffix_u = head + len(tail)
            tail += (suffix + "\0").encode("utf-16-le")
            extra = struct.pack("<2I", base_u, suffix_u)
        info_flags = (1 if local is not None else 0) | (2 if net is not None else 0)
        size = head + len(tail)
        body += struct.pack("<7I", size, head, info_flags, vol_off, base_off, net_off, suffix_off) + extra + tail
    if relative is not None:
        flags |= 0x8
        body += struct.pack("<H", len(relative)) + relative.encode("utf-16-le")
    if env is not None:
        body += struct.pack("<2I", 0x314, 0xA0000001) + env.encode("cp1252").ljust(260, b"\0") + \
            env.encode("utf-16-le").ljust(520, b"\0")
    body += b"\0\0\0\0"                                                  # end of extra data
    header = struct.pack("<I", 0x4C) + core.CLSID + struct.pack("<2I", flags, 0x20) + b"\0" * 48
    assert len(header) == 76
    return header + body


def test_targets_are_read_from_each_part():
    assert core.parse_lnk(lnk(local=r"C:\Program Files\App\app.exe"))["local"] == r"C:\Program Files\App\app.exe"
    urdu = "D:\\\u0631\u067e\u0648\u0631\u0679.docx"                     # an Urdu file name survives
    assert core.parse_lnk(lnk(local=urdu, unicode_local=True))["local"] == urdu
    assert core.parse_lnk(lnk(net=r"\\SHOP-PC\Accounts", suffix="2026\\ledger.xlsx"))["network"] == \
        r"\\SHOP-PC\Accounts\2026\ledger.xlsx"
    info = core.parse_lnk(lnk(idlist=b"\x14\x00" + b"\x1f" * 18 + b"\0\0", env=r"%ProgramFiles%\Tally\tally.exe",
                              relative=r"..\Tally\tally.exe"))
    assert (info["env"], info["relative"], info["local"]) == (r"%ProgramFiles%\Tally\tally.exe",
                                                              r"..\Tally\tally.exe", "")
    assert core.expand(r"%programfiles%\Tally\tally.exe", {"ProgramFiles": r"C:\Program Files"}) == \
        r"C:\Program Files\Tally\tally.exe"
    with pytest.raises(ValueError):
        core.parse_lnk(b"MZ" + b"\0" * 100)


def test_classify_by_drive_and_target():
    here = {"C:\\", "C:\\Program Files\\App\\app.exe"}
    exists = here.__contains__
    assert core.classify(r"C:\Program Files\App\app.exe", exists) == core.WORKS
    assert core.classify(r"C:\Program Files\Old\old.exe", exists) == core.BROKEN
    assert core.classify(r"F:\Movies\film.mp4", exists) == core.NO_DRIVE        # USB drive not plugged in
    assert core.classify(r"\\SHOP-PC\Accounts\a.xlsx", exists) == core.NETWORK
    assert core.classify("", exists) == core.UNKNOWN
    assert core.classify(r"%MissingVar%\x.exe", exists) == core.UNKNOWN


def test_scan_and_list_only(tmp_path):
    desk = tmp_path / "Desktop"
    desk.mkdir()
    real = tmp_path / "accounts.xlsx"
    real.write_text("x")
    (desk / "Accounts.lnk").write_bytes(lnk(local=str(real)))
    (desk / "Old game.lnk").write_bytes(lnk(local=str(tmp_path / "Games" / "game.exe")))
    (desk / "This PC.lnk").write_bytes(lnk(idlist=b"\x14\x00" + b"\x1f" * 18 + b"\0\0"))
    (desk / "junk.lnk").write_bytes(b"not a shortcut")
    (desk / "notes.txt").write_text("not a shortcut file at all")
    r = app.compute({"where": app.OTHER, "folder": str(desk), "recursive": True, "action": core.ACTIONS[0],
                     "drives_too": False, "target": str(tmp_path / "Bin")})
    assert r.items == [("Broken shortcuts", "1"), ("Working shortcuts", "1"), ("Drive not connected", "0"),
                       ("Not checked (network or unreadable)", "2")]
    assert r.rows[0][:3] == ["Old game.lnk", core.BROKEN, str(tmp_path / "Games" / "game.exe")]
    assert len(list(desk.iterdir())) == 5                                    # nothing moved


def test_move_broken_ones_and_keep_unplugged_drives(tmp_path):
    desk = tmp_path / "Desktop"
    (desk / "Work").mkdir(parents=True)
    (desk / "Gone.lnk").write_bytes(lnk(local=r"C:\Old\gone.exe"))
    (desk / "Work" / "Report.lnk").write_bytes(lnk(local=r"C:\Docs\report.docx"))
    (desk / "Film.lnk").write_bytes(lnk(local=r"F:\Movies\film.mp4"))
    exists = {"C:\\", "C:\\Docs\\report.docx"}.__contains__
    bin_ = tmp_path / "Bin"
    v = {"where": app.OTHER, "folder": str(desk), "recursive": True, "action": core.ACTIONS[1],
         "drives_too": False, "target": str(bin_)}
    r = app.compute(v, exists=exists, env={})
    assert r.items[0] == ("Shortcuts removed", "1 of 1")
    assert (bin_ / "Gone.lnk").exists() and (desk / "Film.lnk").exists() and (desk / "Work" / "Report.lnk").exists()
    with open(bin_ / core.LOG, newline="", encoding="utf-8-sig") as f:
        assert list(csv.reader(f))[1] == ["Gone.lnk", str(desk / "Gone.lnk"), r"C:\Old\gone.exe"]
    r = app.compute({**v, "drives_too": True}, exists=exists, env={})
    assert r.items[0] == ("Shortcuts removed", "1 of 1") and (bin_ / "Film.lnk").exists()


def test_relative_and_installer_shortcuts(tmp_path):
    (tmp_path / "Tools").mkdir()
    (tmp_path / "Tools" / "calc.exe").write_text("x")
    desk = tmp_path / "Desk"
    desk.mkdir()
    rel = core.target_of(desk / "Calc.lnk", core.parse_lnk(lnk(relative="..\\Tools\\calc.exe")), {})
    assert rel == str(tmp_path / "Tools" / "calc.exe")
    data = bytearray(lnk(local=r"C:\Gone\word.exe"))
    data[21] |= 0x10                                                         # set HasDarwinID (0x1000)
    info = core.parse_lnk(bytes(data))
    assert info["installer"] and core.target_of(desk / "Word.lnk", info, {}) == ""
    assert core.classify("", lambda p: False) == core.UNKNOWN                 # kept, never called broken


def test_recycle_list_format():
    assert core.recycle_list([Path("/a/x.lnk"), Path("/a/y.lnk")]).endswith(".lnk\0\0")
    assert core.recycle_list([]) == "\0"


def test_bad_input_is_refused(tmp_path):
    base = {"where": app.OTHER, "folder": str(tmp_path), "recursive": True, "action": core.ACTIONS[0],
            "drives_too": False, "target": ""}
    with pytest.raises(InputError, match="Folder not found"):
        app.compute({**base, "folder": str(tmp_path / "nope")})
    with pytest.raises(InputError, match="Choose a folder"):
        app.compute({**base, "folder": ""})
    with pytest.raises(InputError, match="what to do"):
        app.compute({**base, "action": "Delete forever"})
    with pytest.raises(InputError, match="where to look"):
        app.compute({**base, "where": "Everywhere"})
    links = core.scan(tmp_path, True, {}, lambda p: False, WalkStats())
    assert links == []


def test_a_target_that_cannot_be_checked_is_never_called_broken(tmp_path):
    # Another user's folder (no permission) makes os.path.exists say False; such a shortcut must be kept.
    here = {"C:\\": True, r"C:\Users\Sara\Documents\plan.docx": None}
    assert core.classify(r"C:\Users\Sara\Documents\plan.docx", here.get) == core.UNKNOWN
    assert core.classify(r"E:\photo.jpg", {"E:\\": None}.get) == core.UNKNOWN
    f = tmp_path / "a.txt"
    f.write_text("x")
    assert core.exists_or_unknown(str(f)) is True
    assert core.exists_or_unknown(str(tmp_path / "gone.exe")) is False
    assert core.exists_or_unknown(str(tmp_path / "gone" / "x.exe")) is False
    assert core.exists_or_unknown("bad\0name") is None
    assert core.RECYCLE_FLAGS == 0x4454          # 0x4 + 0x10 + 0x40 + 0x400 + 0x4000 (asks before deleting for good)


def test_moved_names_are_safe_in_the_list_and_links_are_not_followed(tmp_path):
    desk = tmp_path / "Desktop"
    desk.mkdir()
    (desk / "=calc.lnk").write_bytes(lnk(local=r"C:\Old\calc.exe"))
    elsewhere = tmp_path / "Elsewhere"
    elsewhere.mkdir()
    (elsewhere / "Gone too.lnk").write_bytes(lnk(local=r"C:\Old\x.exe"))
    try:
        (desk / "linked").symlink_to(elsewhere, target_is_directory=True)
    except (OSError, NotImplementedError):
        pass  # links cannot be made here; the rest still runs
    bin_ = tmp_path / "Bin"
    r = app.compute({"where": app.OTHER, "folder": str(desk), "recursive": True, "action": core.ACTIONS[1],
                     "drives_too": False, "target": str(bin_)}, exists={"C:\\"}.__contains__, env={})
    assert r.items[0] == ("Shortcuts removed", "1 of 1") and (elsewhere / "Gone too.lnk").exists()
    with open(bin_ / core.LOG, newline="", encoding="utf-8-sig") as f:
        assert list(csv.reader(f))[1][0] == "'=calc.lnk"           # shows as text in Excel, never runs
