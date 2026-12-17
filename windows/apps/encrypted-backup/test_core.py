import hashlib
import io
import os
import struct
import zipfile
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
PW = "chai aur biscuit 7"
NOW = datetime(2026, 12, 17, 9, 30)


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(core, "LOG_N", 10)  # the real scrypt cost (2^17) is slow; the format is the same
    monkeypatch.setattr(core, "CHUNK", 100)  # many small chunks, to test the chunk numbering


@pytest.fixture
def docs(tmp_path):
    d = tmp_path / "Documents"
    (d / "Taxes 2026").mkdir(parents=True)
    (d / "node_modules" / "lib").mkdir(parents=True)
    (d / "notes.txt").write_bytes(("Bijli bill: Rs 8,450\n" * 20).encode("utf-8"))  # bytes: no CRLF on Windows
    (d / "Taxes 2026" / "رسید.txt").write_text("رسید نمبر 42", encoding="utf-8")
    (d / "Taxes 2026" / "empty.dat").write_bytes(b"")
    (d / "node_modules" / "lib" / "big.js").write_text("x" * 5000)
    os.utime(d / "notes.txt", (1767225600, 1767225600))  # 2026-01-01 00:00 UTC
    return d


def backup(docs, **kw):
    a = dict(src_value=str(docs), out_value="", password=PW, confirm=PW, skip_text="node_modules", now=NOW)
    a.update(kw)
    return core.backup(**a)


def reference_zip(data: bytes, password: str) -> bytes:
    """Decrypt by following the documented format with Python's own scrypt (an independent implementation)."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    assert data[:12] == b"SMALLAPPSBAK" and data[12] == 1
    log_n, r, p = data[13], data[14], data[15]
    salt, prefix, chunk = data[16:32], data[32:39], struct.unpack(">I", data[39:43])[0]
    key = hashlib.scrypt(password.encode(), salt=salt, n=2 ** log_n, r=r, p=p, dklen=32, maxmem=2 ** 26)
    body = data[43:]
    blocks = [body[k:k + chunk + 16] for k in range(0, len(body), chunk + 16)]
    out = b""
    for i, blk in enumerate(blocks):
        out += AESGCM(key).decrypt(prefix + struct.pack(">I", i) + bytes([i == len(blocks) - 1]), blk, data[:43])
    return out


def test_archive_follows_the_documented_format(docs):
    r = backup(docs)
    assert r["archive"] == docs.parent / "Documents 2026-12-17 0930.sabk"
    assert r["files"] == 3 and r["skipped"] == 1  # node_modules left out
    data = r["archive"].read_bytes()
    assert struct.unpack(">I", data[39:43])[0] == 100 and data[13:16] == bytes([10, 8, 1])
    plain = reference_zip(data, PW)
    chunks = -(-len(plain) // 100)  # 100-byte chunks, the last one shorter
    assert len(data) == 43 + len(plain) + 16 * chunks  # header + ZIP + one 16-byte tag per chunk
    zf = zipfile.ZipFile(io.BytesIO(plain))
    assert sorted(zf.namelist()) == ["Taxes 2026/empty.dat", "Taxes 2026/رسید.txt", "notes.txt"]
    assert zf.read("Taxes 2026/رسید.txt").decode("utf-8") == "رسید نمبر 42"
    assert b"Bijli" not in data and "رسید".encode("utf-8") not in data  # names and contents are encrypted


def test_restore_round_trip_never_replaces(docs, tmp_path):
    arch = backup(docs)["archive"]
    res = app.compute({"mode": core.MODES[1], "archive": str(arch), "password": PW, "out": str(tmp_path),
                       "folder": "", "confirm": "", "skip": ""})
    root = tmp_path / "Documents 2026-12-17 0930 restored"
    assert dict(res.items)["Files restored"] == "3" and dict(res.items)["Restored into"] == str(root)
    assert (root / "notes.txt").read_text(encoding="utf-8") == (docs / "notes.txt").read_text(encoding="utf-8")
    assert (root / "Taxes 2026" / "رسید.txt").read_text(encoding="utf-8") == "رسید نمبر 42"
    assert (root / "Taxes 2026" / "empty.dat").read_bytes() == b""
    assert abs((root / "notes.txt").stat().st_mtime - 1767225600) <= 2  # ZIP keeps time to 2 seconds
    core.restore(str(arch), PW, str(tmp_path))
    assert (tmp_path / "Documents 2026-12-17 0930 restored (2)" / "notes.txt").is_file()


def test_check_finds_wrong_passwords_and_damage(docs):
    arch = backup(docs)["archive"]
    res = app.compute({"mode": core.MODES[2], "archive": str(arch), "password": PW, "folder": "", "out": "",
                       "confirm": "", "skip": ""})
    assert dict(res.items)["Result"] == "every file checks out" and len(res.rows) == 3
    notes = next(r for r in res.rows if r[0] == "notes.txt")
    assert notes[1] == 420 and notes[3] == "OK"  # "Bijli bill: Rs 8,450\n" is 21 bytes, 20 times
    with pytest.raises(InputError, match="Wrong password"):
        core.check(str(arch), "chai aur biscuit 8")
    data = arch.read_bytes()
    cut = arch.with_name("cut.sabk")
    cut.write_bytes(data[:43 + 116 * 2])  # two whole chunks, the marked last chunk is gone
    with pytest.raises(InputError, match="damaged or incomplete"):
        core.check(str(cut), PW)
    flipped = bytearray(data)
    flipped[43 + 116 + 50] ^= 1  # one bit in the second chunk
    bad = arch.with_name("bad.sabk")
    bad.write_bytes(bytes(flipped))
    r = core.check(str(bad), PW)
    assert r["bad"] and any(row[3].startswith("DAMAGED") for row in r["rows"])


def test_links_and_own_archive_are_left_out(docs):
    target = docs.parent / "elsewhere"
    target.mkdir()
    (target / "private.txt").write_text("not mine to back up")
    try:
        os.symlink(target, docs / "link-out", target_is_directory=True)
        linked = True
    except (OSError, NotImplementedError):
        linked = False
    r = backup(docs, out_value=str(docs))  # archive saved inside the folder being backed up
    assert r["archive"].parent == docs and r["files"] == 3
    assert r["links"] == (1 if linked else 0)
    r2 = backup(docs, out_value=str(docs))  # the second backup holds the first archive, never itself
    names = zipfile.ZipFile(io.BytesIO(reference_zip(r2["archive"].read_bytes(), PW))).namelist()
    assert r["archive"].name in names and r2["archive"].name not in names and len(names) == 4


def test_unsafe_names_are_not_restored(tmp_path):
    root = tmp_path / "r"
    assert core.safe_target(root, "a/b.txt") == root / "a" / "b.txt"
    for bad in ["../evil.txt", "/etc/passwd", "C:/Windows/x.dll", "a/../../x", "CON.txt", "dir/aux", "x/file.txt:ads",
                "trailing. "]:
        assert core.safe_target(root, bad) is None, bad


def test_bad_input_is_refused(docs, tmp_path):
    with pytest.raises(InputError, match="at least 8"):
        backup(docs, password="short", confirm="short")
    with pytest.raises(InputError, match="do not match"):
        backup(docs, confirm=PW + "x")
    with pytest.raises(InputError, match="Folder not found"):
        backup(docs, src_value=str(tmp_path / "missing"))
    with pytest.raises(InputError, match="folder names only"):
        backup(docs, skip_text="C:/Users/me/node_modules")
    fake = tmp_path / "fake.sabk"
    fake.write_bytes(b"PK\x03\x04 not ours")
    with pytest.raises(InputError, match="not an Encrypted Backup archive"):
        core.check(str(fake), PW)
    with pytest.raises(InputError, match="Choose the archive"):
        core.restore("", PW, "")
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(InputError, match="no files"):
        app.compute({"mode": core.MODES[0], "folder": str(empty), "out": "", "password": PW, "confirm": PW,
                     "skip": "", "archive": ""})
    assert not list(tmp_path.glob("empty *.sabk"))
