import os
import stat
from pathlib import Path
from types import SimpleNamespace

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

R, H, S, A = core.READONLY, core.HIDDEN, core.SYSTEM, core.ARCHIVE


class FakeDisk:
    """Attribute store keyed by file name, so flag logic is tested the same way on every system."""

    def __init__(self, flags):
        self.flags, self.calls = dict(flags), []

    def attrs_of(self, path, st):
        return self.flags.get(os.path.basename(path), A)

    def set_attrs(self, path, old, new):
        self.calls.append(os.path.basename(path))
        self.flags[os.path.basename(path)] = new


def usb(tmp_path):
    root = tmp_path / "usb"
    for rel in ("photos/a.jpg", "docs/inner.txt", "photos.lnk", "a.txt", "b.txt"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text("x")
    return root


def base(root, **kw):
    return {"folder": str(root), "pattern": "*", "apply_to": core.APPLY_TO[0], "recursive": True,
            "readonly": "Leave as is", "hidden": "Leave as is", "system": "Leave as is", "archive": "Leave as is",
            "action": "Preview", **kw}


def test_unhide_after_shortcut_virus_by_hand(tmp_path, monkeypatch):
    disk = FakeDisk({"photos": H | S, "docs": H | S | A, "inner.txt": H | A, "a.txt": R | A})
    monkeypatch.setattr(core, "attrs_of", disk.attrs_of)
    monkeypatch.setattr(core, "set_attrs", disk.set_attrs)
    root = usb(tmp_path)
    v = base(root, hidden="Clear", system="Clear")
    r = app.compute(v)                                     # preview first
    assert disk.calls == []
    assert [(row[0].replace("\\", "/"), row[2], row[3], row[4]) for row in r.rows] == [
        ("docs", "-HSA", "---A", "will change"),
        ("docs/inner.txt", "-H-A", "---A", "will change"),
        ("photos", "-HS-", "----", "will change")]
    # 7 items match (folders docs, photos + 5 files); a.jpg, photos.lnk, a.txt, b.txt have neither flag
    assert dict(r.items) == {"Will change": "3", "Already as asked": "4", "Matching items": "7", "Failed": "0"}
    r = app.compute({**v, "action": "Apply changes"})
    assert sorted(disk.calls) == ["docs", "inner.txt", "photos"]
    assert disk.calls[0] == "inner.txt"                     # files before folders
    assert disk.flags["photos"] == 0 and disk.flags["docs"] == A and disk.flags["a.txt"] == R | A
    assert dict(r.items)["Changed"] == "3"
    assert dict(app.compute(v).items)["Will change"] == "0"  # nothing left to do


def test_read_only_for_matching_files_really_changes(tmp_path):
    for rel in ("report.docx", "notes.txt", "sub/Old.DOCX"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("x")

    def writable(rel):
        return bool((tmp_path / rel).stat().st_mode & stat.S_IWUSR)

    v = base(tmp_path, pattern="*.docx", apply_to="Files only", readonly="Set", action="Apply changes")
    r = app.compute(v)
    assert dict(r.items)["Changed"] == "2" and dict(r.items)["Matching items"] == "2"
    assert not writable("report.docx") and not writable("sub/Old.DOCX") and writable("notes.txt")
    r = app.compute({**v, "readonly": "Clear"})
    assert dict(r.items)["Changed"] == "2"
    assert writable("report.docx") and writable("sub/Old.DOCX")


def test_folders_only_and_top_level(tmp_path, monkeypatch):
    disk = FakeDisk({})
    monkeypatch.setattr(core, "attrs_of", disk.attrs_of)
    monkeypatch.setattr(core, "set_attrs", disk.set_attrs)
    root = usb(tmp_path)
    r = app.compute(base(root, apply_to="Folders only", recursive=False, hidden="Set"))
    assert [row[0] for row in r.rows] == ["docs", "photos"]
    assert r.rows[0][3] == "-H-A"
    r = app.compute(base(root, pattern="*.txt; *.lnk", recursive=False, archive="Clear"))
    assert [row[0] for row in r.rows] == ["a.txt", "b.txt", "photos.lnk"]


def test_failures_are_reported_per_item(tmp_path):
    (tmp_path / "f.txt").write_text("x")
    r = app.compute(base(tmp_path, hidden="Set", action="Apply changes"))
    if os.name == "nt":
        assert dict(r.items)["Changed"] == "1"
        core.set_attrs(str(tmp_path / "f.txt"), H, 0)
    else:                                                  # only Windows has a hidden flag
        assert dict(r.items)["Failed"] == "1"
        assert "only on Windows" in r.rows[0][4]


def test_links_and_junctions_left_alone(tmp_path, monkeypatch):
    assert core.is_link("j", SimpleNamespace(st_mode=stat.S_IFDIR, st_reparse_tag=core.MOUNT_POINT))
    assert not core.is_link("d", SimpleNamespace(st_mode=stat.S_IFDIR, st_reparse_tag=0))
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "keep.txt").write_text("x")
    root = tmp_path / "root"
    root.mkdir()
    try:
        (root / "link").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("this system does not allow symbolic links")
    disk = FakeDisk({})
    monkeypatch.setattr(core, "attrs_of", disk.attrs_of)
    monkeypatch.setattr(core, "set_attrs", disk.set_attrs)
    r = app.compute(base(root, hidden="Set", action="Apply changes"))
    assert disk.calls == [] and "1 link(s)" in r.note


def test_bad_inputs_are_refused(tmp_path, monkeypatch):
    with pytest.raises(InputError, match="at least one flag"):
        app.compute(base(tmp_path))
    with pytest.raises(InputError, match="contains a folder"):
        app.compute(base(tmp_path, pattern="sub\\*.txt", hidden="Set"))
    with pytest.raises(InputError, match="Choose a folder"):
        app.compute(base("", hidden="Set"))
    with pytest.raises(InputError, match="Preview or Apply"):
        app.compute(base(tmp_path, hidden="Set", action="Go"))
    win = tmp_path / "Win"
    (win / "System32").mkdir(parents=True)
    monkeypatch.setenv("SystemRoot", str(win))
    with pytest.raises(InputError, match="can break Windows"):
        app.compute(base(win / "System32", hidden="Clear"))


def test_windows_value_keeps_only_settable_bits():
    DIRECTORY, REPARSE, COMPRESSED, PINNED = 0x10, 0x400, 0x800, 0x80000
    assert core.win_value(DIRECTORY | H | REPARSE) == H           # 0x2: directory/reparse bits dropped
    assert core.win_value(DIRECTORY) == core.NORMAL               # nothing settable left -> NORMAL (0x80)
    assert core.win_value(R | A | COMPRESSED) == R | A            # 0x21
    assert core.win_value(H | PINNED) == 0x80002                  # OneDrive pin kept
    assert core.is_link("s", SimpleNamespace(st_mode=stat.S_IFREG, st_reparse_tag=0xA000000C))  # symlink tag
