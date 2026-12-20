from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
URDU = "Windows-1256 (Urdu / Arabic)"


def base(**kw):
    v = {"files": "", "folder": "", "pattern": "*.txt", "subfolders": False, "legacy": list(core.LEGACY)[0],
         "bom": False, "action": core.ACTIONS[0], "output": ""}
    v.update(kw)
    return v


def sample_folder(tmp_path):
    d = tmp_path / "in"
    d.mkdir()
    (d / "a.txt").write_bytes(b"caf\xe9 au lait\r\n")                 # Windows-1252
    (d / "b.txt").write_bytes("Rs. 500 → ok\n".encode("utf-8"))  # already UTF-8
    (d / "c.txt").write_bytes("hello".encode("utf-16"))               # UTF-16 with BOM
    (d / "d.txt").write_bytes(b"\x89PNG\0\0\0\0")                       # binary
    return d


def test_preview_detects_and_changes_nothing(tmp_path):
    d = sample_folder(tmp_path)
    before = {p.name: p.read_bytes() for p in d.iterdir()}
    r = app.compute(base(folder=str(d)))
    status = {row[0]: (row[1], row[3]) for row in r.rows}
    assert status == {"a.txt": ("Windows-1252", "convert"), "b.txt": ("UTF-8", "already UTF-8"),
                      "c.txt": ("UTF-16 LE", "convert"), "d.txt": ("not a text file", "skip: not a text file")}
    assert r.rows[0][2] == "caf\xe9 au lait"
    assert r.items[:4] == [("Files checked", "4"), ("Need converting", "2"), ("Already UTF-8", "1"),
                           ("Skipped or failed", "1")]
    assert {p.name: p.read_bytes() for p in d.iterdir()} == before


def test_convert_in_place_keeps_bak(tmp_path):
    d = sample_folder(tmp_path)
    r = app.compute(base(folder=str(d), action=core.ACTIONS[2]))
    assert (d / "a.txt").read_bytes() == "caf\xe9 au lait\r\n".encode("utf-8")   # line ending kept
    assert (d / "a.txt.bak").read_bytes() == b"caf\xe9 au lait\r\n"
    assert (d / "c.txt").read_bytes() == b"hello"
    assert not (d / "b.txt.bak").exists()                                          # untouched
    assert "Converted 2 file(s)" in r.note
    r2 = app.compute(base(folder=str(d), action=core.ACTIONS[2]))                 # second run: nothing to do
    assert r2.items[1] == ("Converted", "0")


def test_urdu_code_page_copies_and_bom(tmp_path):
    d = tmp_path / "urdu"
    (d / "sub").mkdir(parents=True)
    (d / "sub" / "salam.txt").write_bytes(b"\xd3\xe1\xc7\xe3")   # "salam" in Windows-1256 (seen lam alef meem)
    out = tmp_path / "out"
    r = app.compute(base(folder=str(d), subfolders=True, legacy=URDU, bom=True, action=core.ACTIONS[1],
                         output=str(out)))
    assert (out / "sub" / "salam.txt").read_bytes() == b"\xef\xbb\xbf" + "سلام".encode("utf-8")
    assert (d / "sub" / "salam.txt").read_bytes() == b"\xd3\xe1\xc7\xe3"              # original untouched
    assert r.rows[0][1] == "Windows-1256"
    # a second run never overwrites the copy already there
    r2 = app.compute(base(folder=str(d), subfolders=True, legacy=URDU, bom=True, action=core.ACTIONS[1],
                          output=str(out)))
    assert r2.rows[0][3].startswith("failed")


def test_bytes_outside_code_page_and_utf16_without_bom(tmp_path):
    (tmp_path / "bad.txt").write_bytes(b"ok \x81 bad")        # 0x81 is unused in Windows-1252
    (tmp_path / "w.txt").write_bytes("Hi there".encode("utf-16-le"))
    (tmp_path / "u32.txt").write_bytes("\u0633\n".encode("utf-32"))         # UTF-32 BOM starts like UTF-16 LE
    r = app.compute(base(folder=str(tmp_path), action=core.ACTIONS[2]))
    status = {row[0]: (row[1], row[3]) for row in r.rows}
    assert status["u32.txt"] == ("UTF-32", "converted")
    assert (tmp_path / "u32.txt").read_bytes() == "\u0633\n".encode("utf-8")
    assert status["bad.txt"][1].startswith("skip: some bytes do not fit")
    assert status["w.txt"] == ("UTF-16 (no BOM)", "converted")


def test_bad_inputs_refused(tmp_path):
    with pytest.raises(InputError, match="Choose the text files"):
        app.compute(base())
    with pytest.raises(InputError, match="not found"):
        app.compute(base(folder=str(tmp_path / "nope")))
    with pytest.raises(InputError, match="No files"):
        app.compute(base(folder=str(tmp_path)))
    (tmp_path / "x.txt").write_text("x")
    with pytest.raises(InputError, match="folder for the converted copies"):
        app.compute(base(folder=str(tmp_path), action=core.ACTIONS[1]))
    with pytest.raises(InputError, match="different folder"):
        app.compute(base(folder=str(tmp_path), action=core.ACTIONS[1], output=str(tmp_path)))
