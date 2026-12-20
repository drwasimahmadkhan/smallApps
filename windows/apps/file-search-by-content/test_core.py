from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def setup(tmp_path):
    (tmp_path / "notes.txt").write_bytes(b"Invoice 101\n  total due: Rs 5,000\nNo invoice here? yes invoice\n")
    (tmp_path / "ansi.txt").write_bytes("Café invoices\r\n".encode("cp1252"))        # old Notepad ANSI file
    (tmp_path / "unicode.txt").write_bytes("first\r\nsecond Invoice\r\n".encode("utf-16"))  # Notepad 'Unicode'
    (tmp_path / "urdu.txt").write_text("قیمت ۵۰۰ روپے\nanother line", encoding="utf-8")
    (tmp_path / "mac.txt").write_bytes(b"line one\rline two invoice")             # old Mac line ends
    (tmp_path / "image.png").write_bytes(b"\x89PNG\0\0invoice")                   # binary
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "old.log").write_text("INVOICE paid\n", encoding="utf-8")


def base(folder, **kw):
    return {"folder": str(folder), "text": "invoice", "types": "", "match_case": False, "whole_word": False,
            "regex": False, "recursive": True, "max_mb": "20", **kw}


def test_finds_lines_in_every_encoding_by_hand(tmp_path):
    setup(tmp_path)
    r = app.compute(base(tmp_path))
    found = {(row[0].replace("\\", "/"), row[1]): row[2] for row in r.rows}
    assert found == {("ansi.txt", 1): 1, ("mac.txt", 2): 1, ("notes.txt", 1): 1, ("notes.txt", 3): 2,
                     ("sub/old.log", 1): 1, ("unicode.txt", 2): 1}
    items = dict(r.items)
    assert items["Files with matches"] == "5" and items["Matching lines"] == "6" and items["Matches"] == "7"
    assert items["Files searched"] == "6"  # image.png skipped as binary
    assert "1 binary file(s)" in r.note
    assert [row[3] for row in r.rows if row[0] == "ansi.txt"] == ["Café invoices"]


def test_case_whole_word_and_urdu(tmp_path):
    setup(tmp_path)
    r = app.compute(base(tmp_path, text="Invoice", match_case=True))
    assert sorted((row[0], row[1]) for row in r.rows) == [("notes.txt", 1), ("unicode.txt", 2)]
    r = app.compute(base(tmp_path, whole_word=True))
    assert "ansi.txt" not in [row[0] for row in r.rows]  # 'invoices' is not the whole word
    r = app.compute(base(tmp_path, text="روپے"))
    assert [(row[0], row[1]) for row in r.rows] == [("urdu.txt", 1)]


def test_regex_types_and_subfolders(tmp_path):
    setup(tmp_path)
    r = app.compute(base(tmp_path, text=r"Rs\s*[\d,]+", regex=True))
    assert [(row[0], row[1], row[3]) for row in r.rows] == [("notes.txt", 2, "total due: Rs 5,000")]
    r = app.compute(base(tmp_path, types="log"))
    assert len(r.rows) == 1 and r.rows[0][3] == "INVOICE paid"
    r = app.compute(base(tmp_path, recursive=False, types="log"))
    assert r.rows == [] and "No matches" in r.note


def test_long_line_keeps_the_match_visible():
    pat = core.make_pattern("needle", False, False, False)
    line = "a" * 500 + "needle" + "b" * 500
    short = core.shorten(line, pat)
    assert "needle" in short and short.startswith("…") and short.endswith("…")
    assert len(short) == 200 + 2


def test_big_files_skipped(tmp_path):
    (tmp_path / "big.txt").write_bytes(b"invoice\n" * 200_000)  # 1.6 MB
    r = app.compute(base(tmp_path, max_mb="1"))
    assert r.rows == [] and "over 1 MB" in r.note


def test_bad_inputs_are_refused(tmp_path):
    with pytest.raises(InputError, match="Enter the text"):
        app.compute(base(tmp_path, text="   "))
    with pytest.raises(InputError, match="valid regular expression"):
        app.compute(base(tmp_path, text="(", regex=True))
    with pytest.raises(InputError, match="matches empty text"):
        app.compute(base(tmp_path, text="x*", regex=True))
    with pytest.raises(InputError, match="greater than 0"):
        app.compute(base(tmp_path, max_mb="0"))
    with pytest.raises(InputError, match="at most 500"):
        app.compute(base(tmp_path, max_mb="5000"))
    with pytest.raises(InputError, match="not found"):
        app.compute(base(tmp_path / "missing"))
    with pytest.raises(InputError, match="not a file type"):
        app.compute(base(tmp_path, types="t?t"))


def test_junctions_and_links_not_searched(tmp_path):
    import stat
    from types import SimpleNamespace
    assert core.is_link("j", SimpleNamespace(st_mode=stat.S_IFDIR, st_reparse_tag=0xA0000003))   # a junction
    assert not core.is_link("d", SimpleNamespace(st_mode=stat.S_IFDIR, st_reparse_tag=0))
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("invoice outside", encoding="utf-8")
    root = tmp_path / "root"
    root.mkdir()
    (root / "a.txt").write_text("invoice inside", encoding="utf-8")
    try:
        (root / "link").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("this system does not allow symbolic links")
    r = app.compute(base(root))
    assert [row[0] for row in r.rows] == ["a.txt"]


def test_utf8_file_with_one_damaged_byte_keeps_urdu():
    data = "قیمت invoice".encode("utf-8") + b"\xff" + " ok".encode()
    assert core.decode(data).startswith("قیمت invoice")
    assert core.decode("Café".encode("cp1252")) == "Café"        # old ANSI text still read as Windows-1252
