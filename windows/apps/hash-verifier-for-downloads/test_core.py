import os
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

# FIPS 180 / RFC 1321 digests of the three bytes "abc"
ABC_MD5 = "900150983cd24fb0d6963f7d28e17f72"
ABC_SHA1 = "a9993e364706816aba3e25717850c26c9cd0d89d"
ABC_SHA256 = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
ABC_SHA512 = ("ddaf35a193617abacc417349ae20413112e6fa4e89a97ea20a9eeee64b55d39a"
              "2192992a274fc1a836ba3c23a3feebbd454d4423643ce80e2a9ac94fa54ca49f")
EMPTY_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"


def run(**kw):
    v = {"hashes": "", "files": "", "newest": False, "sums": ""}
    v.update(kw)
    return app.compute(v)


@pytest.fixture
def iso(tmp_path):
    f = tmp_path / "setup-1.2.iso"
    f.write_bytes(b"abc")
    return f


def test_text_copied_from_a_page(iso):
    page = ("Download setup-1.2.iso (3 bytes)\nSHA-256 checksum: BA7816BF 8F01CFEA 414140DE 5DAE2223 "
            "B00361A3 96177A9C B410FF61 F20015AD\nReleased 2026-12-01")
    r = run(hashes=page, files=str(iso))
    assert r.items[0] == ("Result", "Verified: the file is exactly the one published")
    assert r.rows[0][:5] == ["setup-1.2.iso", "VERIFIED", "SHA-256", ABC_SHA256, ABC_SHA256]
    assert dict(r.items)["Hashes found in the text"] == "1 (SHA-256)"
    # one pasted MD5 that is wrong: a mismatch, even with no file name in the text
    r = run(hashes=ABC_MD5.replace("9", "8"), files=str(iso))
    assert r.rows[0][1] == "MISMATCH" and "do NOT match" in r.items[0][1]
    assert run(hashes=f"sha1:{ABC_SHA1} add", files=str(iso)).rows[0][1] == "VERIFIED"  # word after it ignored
    # a page giving both an SHA-256 and an MD5 (no file names), neither right: still a clear mismatch
    r = run(hashes=f"SHA-256: {EMPTY_SHA256}\nMD5: {ABC_MD5.replace('9', '8')}", files=str(iso))
    assert r.rows[0][1] == "MISMATCH" and r.rows[0][5].startswith("none of the 2 pasted hashes match")


def test_checksum_list_with_many_files(tmp_path, iso):
    other = tmp_path / "readme.txt"
    other.write_bytes(b"")
    stray = tmp_path / "notes.txt"
    stray.write_bytes(b"x")
    sums = tmp_path / "SHA256SUMS"
    sums.write_text("-----BEGIN PGP SIGNED MESSAGE-----\nHash: SHA256\n\n"
                    f"{ABC_SHA256.replace('a', 'b', 1)} *setup-1.2.iso\n{EMPTY_SHA256}  readme.txt\n"
                    "-----BEGIN PGP SIGNATURE-----\nabcdef\n-----END PGP SIGNATURE-----\n", encoding="utf-8")
    r = run(sums=str(sums), files=f"{iso};{other};{stray}")
    status = {row[0]: row[1] for row in r.rows}
    assert status == {"setup-1.2.iso": "MISMATCH", "readme.txt": "VERIFIED", "notes.txt": "NOT LISTED"}
    assert dict(r.items)["Do not match"] == "1" and dict(r.items)["Verified"] == "1"
    assert "Delete it and download it again" in r.note


def test_bsd_sha512_lines_and_renamed_file(tmp_path, iso):
    renamed = tmp_path / "setup-1.2 (1).iso"
    renamed.write_bytes(b"abc")
    r = run(hashes=f"SHA512 (setup-1.2.iso) = {ABC_SHA512}\nMD5 (other.zip) = {ABC_MD5.replace('0', '1')}",
            files=str(renamed))
    assert r.rows[0][1:4] == ["VERIFIED", "SHA-512", ABC_SHA512]
    assert r.rows[0][5].startswith("listed as setup-1.2.iso")
    r = run(hashes=f"{ABC_MD5}  setup-1.2.iso", files=str(iso))
    assert r.rows[0][2] == "MD5" and "can be faked" in r.note


def test_newest_file_in_downloads(tmp_path, monkeypatch, iso):
    dl = tmp_path / "Downloads"
    dl.mkdir()
    old, new, partial = dl / "old.exe", dl / "app.msi", dl / "big.iso.crdownload"
    for f, t in ((old, 1_700_000_000), (new, 1_700_000_100), (partial, 1_700_000_200)):
        f.write_bytes(b"abc" if f is new else b"zzz")
        os.utime(f, (t, t))
    monkeypatch.setattr(core, "downloads_folder", lambda: dl)
    r = run(hashes=ABC_SHA256, newest=True)
    assert r.rows[0][0] == "app.msi" and r.rows[0][1] == "VERIFIED"


def test_bad_input_refused_with_friendly_message(tmp_path, iso, monkeypatch):
    with pytest.raises(InputError, match="No hash found"):
        run(hashes="Download now! Version 1.2", files=str(iso))
    with pytest.raises(InputError, match="No hash found"):
        run(hashes=ABC_SHA256[:-1], files=str(iso))  # 63 characters is no known hash
    with pytest.raises(InputError, match="Choose the downloaded file"):
        run(hashes=ABC_SHA256)
    with pytest.raises(InputError, match="File not found"):
        run(hashes=ABC_SHA256, files=str(tmp_path / "gone.iso"))
    with pytest.raises(InputError, match="File not found"):
        run(sums=str(tmp_path / "SHA256SUMS"), files=str(iso))
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setattr(core, "downloads_folder", lambda: empty)
    with pytest.raises(InputError, match="no finished downloads"):
        run(hashes=ABC_SHA256, newest=True)
