import codecs
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
WIN, UNIX = "Windows (CRLF)", "Unix / Linux / macOS (LF)"


def base(**kw):
    v = {"files": "", "folder": "", "pattern": "*.txt;*.sh", "subfolders": True, "target": WIN, "lone_cr": False,
         "apply": False}
    v.update(kw)
    return v


def setup(tmp_path):
    (tmp_path / "unix.txt").write_bytes(b"a\nb\n")
    (tmp_path / "win.txt").write_bytes(b"a\r\nb\r\n")
    (tmp_path / "mixed.txt").write_bytes(b"a\r\nb\nc")
    (tmp_path / "ansi.txt").write_bytes(b"caf\xe9\n")                   # Windows-1252 byte kept as is
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "x.txt").write_bytes(b"never\n")
    return tmp_path


def test_preview_counts(tmp_path):
    setup(tmp_path)
    r = app.compute(base(folder=str(tmp_path)))
    found = {row[0]: (row[1], row[2], row[3]) for row in r.rows}
    assert found == {"ansi.txt": ("LF", 1, "convert"), "mixed.txt": ("mixed (CRLF + LF)", 2, "convert"),
                     "unix.txt": ("LF", 2, "convert"), "win.txt": ("CRLF", 2, "already OK")}
    assert r.items == [("Files checked", "4"), ("Would change", "3"), ("Already OK", "1"), ("Skipped or failed", "0")]
    assert (tmp_path / "unix.txt").read_bytes() == b"a\nb\n"              # preview changes nothing


def test_convert_to_crlf_and_back(tmp_path):
    setup(tmp_path)
    app.compute(base(folder=str(tmp_path), apply=True))
    assert (tmp_path / "mixed.txt").read_bytes() == b"a\r\nb\r\nc"        # no line break added at the end
    assert (tmp_path / "ansi.txt").read_bytes() == b"caf\xe9\r\n"
    assert (tmp_path / ".git" / "x.txt").read_bytes() == b"never\n"
    r = app.compute(base(folder=str(tmp_path), target=UNIX, apply=True))
    assert (tmp_path / "win.txt").read_bytes() == b"a\nb\n"
    assert r.items[1] == ("Converted", "4")
    assert not list(tmp_path.glob("*.eol-tmp"))


def test_lone_cr_and_utf16(tmp_path):
    (tmp_path / "mac.txt").write_bytes(b"a\rb\r\nc\n")
    (tmp_path / "u16.txt").write_bytes(codecs.BOM_UTF16_LE + "x\ny\n".encode("utf-16-le"))
    r = app.compute(base(folder=str(tmp_path), target=UNIX))
    status = {row[0]: row[3] for row in r.rows}
    assert status["mac.txt"] == "convert (1 lone CR left as is)"
    app.compute(base(folder=str(tmp_path), target=WIN, lone_cr=True, apply=True))
    assert (tmp_path / "mac.txt").read_bytes() == b"a\r\nb\r\nc\r\n"
    assert (tmp_path / "u16.txt").read_bytes() == codecs.BOM_UTF16_LE + "x\r\ny\r\n".encode("utf-16-le")


def test_binary_skipped_and_picked_files(tmp_path):
    (tmp_path / "img.txt").write_bytes(b"\x89PNG\0\0\n\n")
    (tmp_path / "one.sh").write_bytes(b"echo hi\r\n")
    r = app.compute(base(files=f"{tmp_path / 'img.txt'};{tmp_path / 'one.sh'}", target=UNIX, apply=True))
    assert r.rows[0][3] == "skip: not a text file"
    assert (tmp_path / "img.txt").read_bytes() == b"\x89PNG\0\0\n\n"
    assert (tmp_path / "one.sh").read_bytes() == b"echo hi\n"


def test_bad_inputs_refused(tmp_path):
    with pytest.raises(InputError, match="Choose the files"):
        app.compute(base())
    with pytest.raises(InputError, match="not found"):
        app.compute(base(folder=str(tmp_path / "nope")))
    with pytest.raises(InputError, match="No files"):
        app.compute(base(folder=str(tmp_path)))
    with pytest.raises(InputError, match="File not found"):
        app.compute(base(files=str(tmp_path / "gone.txt")))
    with pytest.raises(InputError, match="Choose Windows"):
        app.compute(base(folder=str(tmp_path), target="Mac"))


def test_utf32_is_left_alone(tmp_path):
    data = codecs.BOM_UTF32_LE + "a\nb\n".encode("utf-32-le")
    (tmp_path / "u32.txt").write_bytes(data)
    r = app.compute(base(folder=str(tmp_path), apply=True))
    assert r.rows[0][3].startswith("skip: UTF-32")
    assert (tmp_path / "u32.txt").read_bytes() == data
