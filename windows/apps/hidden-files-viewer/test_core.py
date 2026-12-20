import os
import stat
from pathlib import Path
from types import SimpleNamespace

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

H, S = core.HIDDEN, core.SYSTEM
FLAGS = {"desktop.ini": H | S, "photos": H, "~$report.docx": H, "runme.vbs": H}


def fake_attrs(path, st):
    return FLAGS.get(os.path.basename(path), 0)


def put(p: Path, size: int):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"x" * size)


def usb(tmp_path):
    root = tmp_path / "usb"
    put(root / "desktop.ini", 100)
    put(root / "photos" / "a.jpg", 1000)
    put(root / "photos" / "b.jpg", 500)
    put(root / "photos" / "sub" / "c.jpg", 250)
    put(root / "photos.lnk", 10)            # the virus's fake shortcut, not hidden
    put(root / "normal.txt", 0)
    put(root / "docs" / "~$report.docx", 162)
    put(root / "docs" / "x.txt", 5)
    put(root / "runme.vbs", 50)
    return root


def run(root, **kw):
    return app.compute({"folder": str(root), "show": core.SHOW[0], "recursive": True, **kw})


def test_lists_flagged_items_with_folder_sizes_by_hand(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "attrs_of", fake_attrs)
    root = usb(tmp_path)
    r = run(root)
    paths = [row[0].replace("\\", "/") for row in r.rows]
    assert paths == ["desktop.ini", "docs/~$report.docx", "photos", "runme.vbs"]
    photos = r.rows[2]
    assert photos[1:5] == ["Folder", "Hidden", "1.7 KB", 3]      # 1000 + 500 + 250 = 1750 bytes, 3 files
    assert photos[6] == core.SHORTCUT_VIRUS                      # photos.lnk sits next to it
    items = dict(r.items)
    assert items["Items found"] == "4"
    assert items["Files / folders / links"] == "3 / 1 / 0"
    assert items["Marked as system"] == "1"
    # 100 + 1750 + 162 + 50 = 2062 bytes = 2.01 KB
    assert items["Space used by hidden files"] == "2.0 KB"
    assert items["Possible shortcut-virus folders"] == "1"
    assert "Thumbnail" not in r.rows[0][6] and "Folder view settings" in r.rows[0][6]
    assert "antivirus" in r.rows[3][6]


def test_filters_and_top_level_only(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "attrs_of", fake_attrs)
    root = usb(tmp_path)
    r = run(root, show="System only")
    assert [row[0] for row in r.rows] == ["desktop.ini"]
    r = run(root, recursive=False)
    assert [row[0] for row in r.rows] == ["desktop.ini", "photos", "runme.vbs"]
    assert r.rows[1][3] == "1.7 KB"                              # hidden folder still sized
    assert dict(r.items)["Space used by hidden files"] == "1.9 KB"  # 100 + 1750 + 50 = 1900 bytes


def test_real_hidden_file_on_this_system(tmp_path):
    p = tmp_path / "secret.txt"
    p.write_bytes(b"12345")
    if os.name == "nt":
        import ctypes
        assert ctypes.windll.kernel32.SetFileAttributesW(str(p), core.HIDDEN)
    else:
        p = p.rename(tmp_path / ".secret.txt")          # a dot name is hidden outside Windows
    (tmp_path / "plain.txt").write_text("seen")
    r = run(tmp_path)
    assert [row[0] for row in r.rows] == [p.name]
    assert r.rows[0][1:4] == ["File", "Hidden", "5 B"]
    assert core.flag_text(core.HIDDEN | core.SYSTEM | core.READONLY) == "Hidden System Read-only"


def test_links_and_junctions_are_not_followed(tmp_path, monkeypatch):
    junction = SimpleNamespace(st_mode=stat.S_IFDIR, st_reparse_tag=core.MOUNT_POINT)
    plain = SimpleNamespace(st_mode=stat.S_IFDIR, st_reparse_tag=0)
    assert core.is_link("x", junction) and not core.is_link("x", plain)
    outside = tmp_path / "outside"
    put(outside / "runme.vbs", 7)
    root = tmp_path / "root"
    root.mkdir()
    try:
        (root / "link").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("this system does not allow symbolic links")
    monkeypatch.setattr(core, "attrs_of", fake_attrs)
    assert run(root).rows == []                      # the hidden script outside is never reached


def test_bad_inputs_are_refused(tmp_path):
    with pytest.raises(InputError, match="Choose a folder or drive"):
        run("  ")
    with pytest.raises(InputError, match="not found"):
        run(tmp_path / "missing")
    with pytest.raises(InputError, match="which items"):
        core.scan(tmp_path, "Everything")
    r = run(tmp_path)
    assert r.rows == [] and "No hidden or system items" in r.note
