from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

ABC = {"MD5": "900150983cd24fb0d6963f7d28e17f72", "SHA-1": "a9993e364706816aba3e25717850c26c9cd0d89d",
       "SHA-256": "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"}  # RFC 1321 / FIPS 180 'abc'


def run(**kw):
    v = {"files": "", "folder": "", "recursive": True, "MD5": True, "SHA-1": True, "SHA-256": True, "upper": False,
         "compare": "", "save": False}
    v.update(kw)
    return app.compute(v)


def test_standard_vectors(tmp_path, monkeypatch):
    f = tmp_path / "abc.txt"
    f.write_bytes(b"abc")
    assert core.hashes(f, core.ALGOS) == ABC
    e = tmp_path / "empty.txt"
    e.write_bytes(b"")
    assert core.hashes(e, ["MD5", "SHA-256"]) == {
        "MD5": "d41d8cd98f00b204e9800998ecf8427e",
        "SHA-256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"}
    m = tmp_path / "million.bin"
    m.write_bytes(b"a" * 1_000_000)
    monkeypatch.setattr(core, "CHUNK", 4096)  # many small blocks give the same answer as one read
    assert core.hashes(m, ["SHA-1", "SHA-256"]) == {
        "SHA-1": "34aa973cd4c4daa4f61eeb2bdbad27316534016f",
        "SHA-256": "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0"}


def test_table_and_compare_with_pasted_hash(tmp_path):
    a, b = tmp_path / "abc.txt", tmp_path / "other.txt"
    a.write_bytes(b"abc")
    b.write_bytes(b"abd")
    pasted = "BA7816BF 8F01CFEA 414140DE 5DAE2223 B00361A3 96177A9C B410FF61 F20015AD"
    r = run(files=f"{a};{b}", MD5=False, upper=True, compare=pasted)
    assert r.columns == ["File", "Size", "SHA-1", "SHA-256", "Compare"]
    assert r.rows[0] == ["abc.txt", "3 B", ABC["SHA-1"].upper(), ABC["SHA-256"].upper(), "MATCH"]
    assert r.rows[1][-1] == ""
    assert r.items[0] == ("SHA-256 compare", "MATCHES abc.txt")
    r = run(files=str(b), **{"SHA-1": False, "SHA-256": False}, compare=ABC["MD5"])
    assert r.columns == ["File", "Size", "MD5", "Compare"] and r.items[0][1] == "NO file matches"


def test_folder_walk_and_saved_list(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "abc.txt").write_bytes(b"abc")
    (tmp_path / "sub" / "e.txt").write_bytes(b"")
    r = run(folder=str(tmp_path), save=True, **{"SHA-1": False, "MD5": False})
    assert [row[0] for row in r.rows] == ["abc.txt", str(Path("sub") / "e.txt")]
    assert (tmp_path / "checksums.sha256").read_text(encoding="utf-8") == (
        ABC["SHA-256"] + " *abc.txt\n"
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 *sub/e.txt\n")
    r = run(folder=str(tmp_path), save=True, **{"SHA-1": False, "MD5": False})  # its own list is not hashed
    assert len(r.rows) == 2 and (tmp_path / "checksums (2).sha256").exists()
    assert len(run(folder=str(tmp_path), recursive=False).rows) == 1
    assert len(run(folder=str(tmp_path), files=str(tmp_path / "abc.txt")).rows) == 2  # picked twice, hashed once


def test_bad_input_refused_with_friendly_message(tmp_path):
    f = tmp_path / "x"
    f.write_bytes(b"x")
    with pytest.raises(InputError, match="at least one"):
        run(files=str(f), MD5=False, **{"SHA-1": False, "SHA-256": False})
    with pytest.raises(InputError, match="has 31 characters"):
        run(files=str(f), compare="a" * 31)
    with pytest.raises(InputError, match="0-9 and letters a-f"):
        run(files=str(f), compare="xyz")
    with pytest.raises(InputError, match="Choose files or a folder"):
        run()
    with pytest.raises(InputError, match="Folder not found"):
        run(folder=str(tmp_path / "nope"))
    with pytest.raises(InputError, match="File not found"):
        run(files=str(tmp_path / "gone.iso"))
