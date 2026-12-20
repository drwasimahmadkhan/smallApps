from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def base(**kw):
    v = {"files": "", "folder": "", "pattern": "*.txt", "subfolders": False, "order": core.ORDERS[0],
         "separator": core.SEPARATORS[0], "eol": "Unix (LF)", "bom": False, "output": ""}
    v.update(kw)
    return v


def test_mixed_encodings_natural_order_and_missing_newline(tmp_path):
    src = tmp_path / "notes"
    src.mkdir()
    (src / "a.txt").write_bytes(b"one\r\ntwo")                     # CRLF, no newline at the end
    (src / "file10.txt").write_bytes(b"caf\xe9\n")                 # Windows-1252 e-acute
    (src / "file2.txt").write_bytes("تین\r\n".encode("utf-16"))   # Urdu in UTF-16 with BOM
    (src / "skip.log").write_text("not matched")
    (src / "z32.txt").write_bytes("end".encode("utf-32"))           # UTF-32 (its BOM starts like UTF-16)
    r = app.compute(base(folder=str(src)))
    out = tmp_path / "notes merged.txt"                              # beside the folder, not inside it
    # by hand: a.txt, file2.txt, file10.txt (2 before 10), z32.txt; 2 + 1 + 1 + 1 = 5 lines
    assert out.read_bytes().decode("utf-8") == "one\ntwo\nتین\ncafé\nend\n"
    assert [row[1] for row in r.rows] == ["a.txt", "file2.txt", "file10.txt", "z32.txt"]
    assert [row[2] for row in r.rows] == ["UTF-8", "UTF-16", "Windows-1252", "UTF-32"]
    assert r.items[0] == ("Files merged", "4 of 4")
    assert r.items[1] == ("Total lines", "5")


def test_header_separator_crlf_and_bom(tmp_path):
    a, b = tmp_path / "jan.txt", tmp_path / "feb.txt"
    a.write_text("rent 25000\n", encoding="utf-8")
    b.write_text("rent 26000\n", encoding="utf-8")
    out = tmp_path / "out" / "all.txt"
    out.parent.mkdir()
    app.compute(base(files=f"{a};{b}", order="As listed", separator="File name header", eol="Windows (CRLF)",
                     bom=True, output=str(out)))
    expected = "﻿===== jan.txt =====\r\nrent 25000\r\n\r\n===== feb.txt =====\r\nrent 26000\r\n"
    assert out.read_bytes().decode("utf-8") == expected


def test_never_overwrites_and_skips_binary(tmp_path):
    (tmp_path / "a.txt").write_text("hello\n")
    (tmp_path / "pic.txt").write_bytes(b"\x89PNG\0\0\0binary")
    out = tmp_path / "merged.txt"
    out.write_text("keep me")
    r = app.compute(base(files=f"{tmp_path / 'a.txt'};{tmp_path / 'pic.txt'}", output=str(out)))
    assert out.read_text() == "keep me"                       # untouched
    assert (tmp_path / "merged (2).txt").read_text() == "hello\n"
    assert r.rows[1][4] == "skipped: not a text file"
    assert "1 file(s) were skipped" in r.note


def test_subfolders_and_dashes(tmp_path):
    (tmp_path / "d" / "sub").mkdir(parents=True)
    (tmp_path / "d" / "b.txt").write_text("B")
    (tmp_path / "d" / "sub" / "a.txt").write_text("A")
    r = app.compute(base(folder=str(tmp_path / "d"), subfolders=True, separator="Line of dashes"))
    text = (tmp_path / "d merged.txt").read_text()
    assert text == "B\n" + "-" * 40 + "\nA\n"                 # 'b.txt' sorts before 'sub/a.txt'
    assert [row[1] for row in r.rows] == ["b.txt", str(Path("sub") / "a.txt")]


def test_bad_inputs_refused(tmp_path):
    with pytest.raises(InputError, match="Choose the text files"):
        app.compute(base())
    with pytest.raises(InputError, match="not found"):
        app.compute(base(folder=str(tmp_path / "missing")))
    with pytest.raises(InputError, match="No files"):
        app.compute(base(folder=str(tmp_path)))
    (tmp_path / "x.bin").write_bytes(b"\0\0\0")
    with pytest.raises(InputError, match="nothing was merged"):
        app.compute(base(files=str(tmp_path / "x.bin")))
    assert not (tmp_path / "merged.txt").exists()            # the empty output was removed
    with pytest.raises(InputError, match="names only"):
        app.compute(base(folder=str(tmp_path), pattern="sub/*.txt"))


def test_date_order(tmp_path):
    import os
    for name, t in (("b.txt", 2_000_000), ("a.txt", 3_000_000), ("c.txt", 1_000_000)):
        (tmp_path / name).write_text(name[0])
        os.utime(tmp_path / name, (t, t))
    out = tmp_path / "o" / "m.txt"
    out.parent.mkdir()
    app.compute(base(folder=str(tmp_path), order="Date modified (oldest first)", output=str(out)))
    assert out.read_text() == "c\nb\na\n"                     # oldest first: c, b, a
