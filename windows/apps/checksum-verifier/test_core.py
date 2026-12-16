from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

# Published test vectors for the message "abc" (FIPS 180 and RFC 1321)
ABC = {"MD5": "900150983cd24fb0d6963f7d28e17f72",
       "SHA-1": "a9993e364706816aba3e25717850c26c9cd0d89d",
       "SHA-256": "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
       "SHA-512": "ddaf35a193617abacc417349ae20413112e6fa4e89a97ea20a9eeee64b55d39a"
                  "2192992a274fc1a836ba3c23a3feebbd454d4423643ce80e2a9ac94fa54ca49f"}
EMPTY_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"


def base(**kw):
    return {"files": "", "algo": "Auto", "expected": "", "save": False, "list": "", **kw}


def test_known_hashes(tmp_path):
    f = tmp_path / "abc.txt"
    f.write_bytes(b"abc")
    for algo, want in ABC.items():
        assert core.file_hash(f, algo) == want
    (tmp_path / "empty.bin").write_bytes(b"")
    r = app.compute(base(files=str(tmp_path / "empty.bin")))
    assert r.items[0] == ("SHA-256 of empty.bin", EMPTY_SHA256)


def test_expected_hash_auto_type_and_messy_paste(tmp_path):
    f = tmp_path / "setup.iso"
    f.write_bytes(b"abc")
    messy = " " + ABC["SHA-1"].upper()[:20] + " " + ABC["SHA-1"].upper()[20:] + "\n"
    r = app.compute(base(files=str(f), expected=messy))
    assert r.items[0] == ("Result", "MATCH: setup.iso") and dict(r.items)["Hash type"] == "SHA-1"
    wrong = ABC["MD5"][:-1] + "0"
    r = app.compute(base(files=str(f), expected=wrong))
    assert r.items[0] == ("Result", "NO MATCH") and dict(r.items)["Hash type"] == "MD5"
    assert "damaged" in r.note


def test_save_list_then_verify_it(tmp_path):
    (tmp_path / "a.zip").write_bytes(b"abc")
    (tmp_path / "b.zip").write_bytes(b"")
    r = app.compute(base(files=f"{tmp_path / 'a.zip'};{tmp_path / 'b.zip'}", algo="SHA-256", save=True))
    lst = Path(dict(r.items)["List saved as"])
    assert lst.name == "checksums.sha256"
    assert lst.read_text() == f"{ABC['SHA-256']} *a.zip\n{EMPTY_SHA256} *b.zip\n"
    r = app.compute(base(list=str(lst)))
    assert r.items[0] == ("Result", "All files OK") and dict(r.items)["Files OK"] == "2"
    (tmp_path / "b.zip").write_bytes(b"changed")
    (tmp_path / "a.zip").unlink()
    r = app.compute(base(list=str(lst)))
    assert [row[3] for row in r.rows] == ["MISSING", "MISMATCH"]
    assert r.items[0] == ("Result", "2 problem(s)")


def test_list_formats(tmp_path):
    (tmp_path / "x.bin").write_bytes(b"abc")
    lst = tmp_path / "SUMS.txt"
    lst.write_text("# made by hand\n"
                   f"{ABC['MD5']}  x.bin\n"
                   f"SHA1 (x.bin) = {ABC['SHA-1']}\n"
                   f"{ABC['SHA-256']} ../secret.txt\n", encoding="utf-8")
    rows = core.verify_list(lst)
    assert [r[3] for r in rows] == ["OK", "OK", "SKIPPED: path outside the list's folder"]


def test_bad_inputs_are_refused(tmp_path):
    f = tmp_path / "f.txt"
    f.write_bytes(b"abc")
    with pytest.raises(InputError, match="Choose the files"):
        app.compute(base())
    with pytest.raises(InputError, match="only contain 0-9"):
        app.compute(base(files=str(f), expected="xyz123"))
    with pytest.raises(InputError, match="has 10 characters"):
        app.compute(base(files=str(f), expected="0123456789"))
    with pytest.raises(InputError, match="is MD5, not SHA-256"):
        app.compute(base(files=str(f), algo="SHA-256", expected=ABC["MD5"]))
    bad = tmp_path / "bad.sha256"
    bad.write_text("this is not a checksum list\n", encoding="utf-8")
    with pytest.raises(InputError, match="Line 1"):
        app.compute(base(list=str(bad)))
    with pytest.raises(InputError, match="File not found"):
        app.compute(base(list=str(tmp_path / "none.md5")))
