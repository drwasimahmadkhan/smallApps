import os
import zipfile
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def make_zip(path, entries):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in entries.items():
            if isinstance(data, zipfile.ZipInfo):
                z.writestr(data, b"x")
            else:
                z.writestr(name, data)
    return path


def base(**kw):
    v = {"files": "", "folder": "", "subfolders": False, "dest": "", "flatten": True, "password": "", "extract": False}
    v.update(kw)
    return v


def test_preview_then_extract_next_to_each_zip(tmp_path):
    make_zip(tmp_path / "bills.zip", {"jan.txt": "1000", "feb.txt": "2000"})
    make_zip(tmp_path / "photos.zip", {"Photos/": "", "Photos/a.jpg": "aa"})      # one top folder
    r = app.compute(base(folder=str(tmp_path)))
    assert [row[4] for row in r.rows] == ["ready", "ready"]
    assert r.items == [("Zips found", "2"), ("Files inside", "3"), ("Unpacked size", "10 B"), ("Problems", "0")]
    assert not (tmp_path / "bills").exists()
    r = app.compute(base(folder=str(tmp_path), extract=True))
    assert (tmp_path / "bills" / "jan.txt").read_text() == "1000"
    assert (tmp_path / "Photos" / "a.jpg").read_text() == "aa"                # not Photos/Photos/a.jpg
    assert r.items[0] == ("Zips extracted", "2 of 2")
    assert (tmp_path / "bills.zip").exists()                                  # zip kept


def test_never_overwrites_existing_folder(tmp_path):
    make_zip(tmp_path / "data.zip", {"x.txt": "new"})
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "x.txt").write_text("mine")
    app.compute(base(files=str(tmp_path / "data.zip"), extract=True, flatten=False))
    assert (tmp_path / "data" / "x.txt").read_text() == "mine"
    assert (tmp_path / "data (2)" / "x.txt").read_text() == "new"


def test_zip_slip_and_bad_zip_refused(tmp_path):
    evil = make_zip(tmp_path / "evil.zip", {"ok.txt": "ok", "../../outside.txt": "boom"})
    (tmp_path / "broken.zip").write_bytes(b"PK\x03\x04 not really a zip")
    out = tmp_path / "out"
    out.mkdir()
    r = app.compute(base(files=f"{evil};{tmp_path / 'broken.zip'}", dest=str(out), extract=True))
    assert r.rows[0][4] == "not extracted: unsafe path inside: '../../outside.txt'"
    assert r.rows[1][4] == "not extracted: not a valid zip file"
    assert not (tmp_path / "outside.txt").exists() and list(out.iterdir()) == []
    assert r.items[3] == ("Problems", "2")


def test_dates_kept_and_utf8_names(tmp_path):
    info = zipfile.ZipInfo("رسید.txt", date_time=(2024, 3, 15, 10, 30, 0))
    make_zip(tmp_path / "r.zip", {"_": info})
    app.compute(base(files=str(tmp_path / "r.zip"), extract=True))
    out = tmp_path / "r" / "رسید.txt"
    assert out.read_bytes() == b"x"
    import time
    assert os.path.getmtime(out) == pytest.approx(time.mktime((2024, 3, 15, 10, 30, 0, 0, 0, -1)))


def test_case_clash_cleans_up(tmp_path):
    make_zip(tmp_path / "c.zip", {"a/Read.txt": "1", "a/read.txt": "2", "b.txt": "3"})
    info = core.inspect(tmp_path / "c.zip")
    target = tmp_path / "c"
    if os.path.normcase("A") == "a":     # Windows: names ignore case, so the second file would collide
        with pytest.raises(InputError, match="appears twice"):
            core.extract(info, target)
        assert not target.exists()
    else:
        assert core.extract(info, target) == 3


def test_safe_parts_rules():
    assert core.safe_parts("a/b.txt") == ["a", "b.txt"]
    assert core.safe_parts("a\\b.txt") == ["a", "b.txt"]
    assert core.safe_parts("/etc/passwd") is None
    assert core.safe_parts("C:/Windows/x.dll") is None
    assert core.safe_parts("x/../../y") is None
    assert core.safe_parts("CON.txt") is None
    assert core.safe_parts("what?.txt") is None


def test_bad_inputs_refused(tmp_path):
    with pytest.raises(InputError, match="Choose the zip files"):
        app.compute(base())
    with pytest.raises(InputError, match="no .zip files"):
        app.compute(base(folder=str(tmp_path)))
    (tmp_path / "a.rar").write_bytes(b"Rar!")
    with pytest.raises(InputError, match="is not a ZIP file"):
        app.compute(base(files=str(tmp_path / "a.rar")))
    make_zip(tmp_path / "z.zip", {"a": "b"})
    with pytest.raises(InputError, match="Folder not found"):
        app.compute(base(files=str(tmp_path / "z.zip"), dest=str(tmp_path / "nope")))


def zipcrypto(path, name, data, password):
    """Write a one-file zip with a classic (ZipCrypto) password, following the PKWARE APPNOTE."""
    import struct
    import zlib

    def crc(k, b):
        return zlib.crc32(bytes([b]), k ^ 0xFFFFFFFF) ^ 0xFFFFFFFF

    keys = [0x12345678, 0x23456789, 0x34567890]

    def update(c):
        keys[0] = crc(keys[0], c)
        keys[1] = ((keys[1] + (keys[0] & 0xFF)) * 134775813 + 1) & 0xFFFFFFFF
        keys[2] = crc(keys[2], keys[1] >> 24)

    for c in password:
        update(c)
    check = zlib.crc32(data)
    out = bytearray()
    for c in bytes(11) + bytes([check >> 24]) + data:
        t = (keys[2] | 2) & 0xFFFF
        out.append(c ^ (((t * (t ^ 1)) >> 8) & 0xFF))
        update(c)
    n = name.encode()
    local = struct.pack("<IHHHHHIIIHH", 0x04034B50, 20, 1, 0, 0, 0x5821, check, len(out), len(data), len(n), 0) + n
    central = struct.pack("<IHHHHHHIIIHHHHHII", 0x02014B50, 20, 20, 1, 0, 0, 0x5821, check, len(out), len(data),
                          len(n), 0, 0, 0, 0, 0, 0) + n
    body = local + bytes(out)
    end = struct.pack("<IHHHHIIH", 0x06054B50, 0, 0, 1, 1, len(central), len(body), 0)
    path.write_bytes(body + central + end)
    return path


def test_classic_password(tmp_path):
    z = zipcrypto(tmp_path / "salary.zip", "slip.txt", b"Rs. 85,000", b"pk2024")
    r = app.compute(base(files=str(z)))
    assert r.rows[0][4] == "password needed"
    r = app.compute(base(files=str(z), extract=True))
    assert r.rows[0][4] == "not extracted: password-protected: enter the password"
    r = app.compute(base(files=str(z), extract=True, password="wrong"))
    assert r.rows[0][4] == "not extracted: wrong password"
    assert not (tmp_path / "salary").exists()                     # nothing half-extracted left behind
    r = app.compute(base(files=str(z), extract=True, password="pk2024"))
    assert (tmp_path / "salary" / "slip.txt").read_bytes() == b"Rs. 85,000"


def test_same_name_zips_into_one_folder_preview_matches(tmp_path):
    for sub in ("jan", "feb"):
        (tmp_path / sub).mkdir()
        make_zip(tmp_path / sub / "scan.zip", {"page.txt": sub})
    out = tmp_path / "all"
    out.mkdir()
    r = app.compute(base(folder=str(tmp_path), subfolders=True, dest=str(out)))
    assert [Path(row[3]).name for row in r.rows] == ["scan", "scan (2)"]     # feb/scan.zip sorts first
    app.compute(base(folder=str(tmp_path), subfolders=True, dest=str(out), extract=True))
    assert (out / "scan" / "page.txt").read_text() == "feb"
    assert (out / "scan (2)" / "page.txt").read_text() == "jan"


def test_folder_search_skips_links_and_one_failed_folder_does_not_stop_the_batch(tmp_path, monkeypatch):
    src = tmp_path / "downloads"
    (src / "sub").mkdir(parents=True)
    make_zip(src / "a.zip", {"a.txt": "A"})
    make_zip(src / "sub" / "b.zip", {"b.txt": "B"})
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    make_zip(outside / "c.zip", {"c.txt": "C"})
    try:
        os.symlink(outside, src / "linked folder", target_is_directory=True)
        os.symlink(outside / "c.zip", src / "linked.zip")
    except (OSError, NotImplementedError):
        pytest.skip("this system cannot make symlinks")
    r = app.compute(base(folder=str(src), subfolders=True))
    assert [Path(row[0]).name for row in r.rows] == ["a.zip", "b.zip"]   # c.zip only reachable through links
    assert "2 link(s) or junction(s) were not followed" in r.note
    real_mkdir = Path.mkdir

    def refuse(self, *a, **kw):
        if self.name == "a":
            raise PermissionError(13, "Access is denied")
        return real_mkdir(self, *a, **kw)

    monkeypatch.setattr(Path, "mkdir", refuse)
    r = app.compute(base(folder=str(src), subfolders=True, extract=True))
    assert r.rows[0][4].startswith("not extracted: could not make the folder")
    assert r.rows[1][4] == "extracted 1 file(s)" and (src / "sub" / "b" / "b.txt").read_text() == "B"
    assert dict(r.items)["Zips extracted"] == "1 of 2" and dict(r.items)["Problems"] == "1"
    assert core.safe_parts("con .txt") is None and core.safe_parts("Nul") is None   # Windows device names
