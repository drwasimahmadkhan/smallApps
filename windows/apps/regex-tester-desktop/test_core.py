from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TEXT = "Call 0300-1234567 or 03211234567.\nOffice: 042-111-222\nAgain 0300-1234567\n"


def run(**kw):
    v = {"pattern": r"\b03\d{2}-?\d{7}\b", "files": "", "sample": TEXT, "ignore_case": False, "multiline": True,
         "dotall": False, "use_replace": False, "replace": "", "max": "1000"}
    v.update(kw)
    return app.compute(v)


def test_matches_with_line_and_column_by_hand():
    # 'Call ' is 5 characters -> column 6; 'Call 0300-1234567 or ' is 21 -> column 22; 'Again ' -> column 7
    r = run()
    assert [row[1:4] for row in r.rows] == [[1, 6, "0300-1234567"], [1, 22, "03211234567"], [3, 7, "0300-1234567"]]
    items = dict(r.items)
    assert items["Matches"] == "3" and items["Lines with a match"] == "2"
    assert items["Sources with a match"] == "1 of 1"


def test_named_groups_and_replacement_preview():
    r = run(pattern=r"(?P<net>03\d{2})-?(\d{7})", use_replace=True, replace=r"\g<net>-XXXXXXX")
    assert r.rows[0][4] == "net=0300; 2=1234567"
    assert r.rows[1][5] == "0321-XXXXXXX"
    assert "Call 0300-XXXXXXX or 0321-XXXXXXX." in r.text
    assert r.columns[-1] == "Replaced with"


def test_flags_change_results():
    assert run(pattern="error", sample="Error ERROR error").items[0] == ("Matches", "1")
    assert run(pattern="error", sample="Error ERROR error", ignore_case=True).items[0] == ("Matches", "3")
    assert run(pattern=r"^\w+", sample="a\nb", multiline=False).items[0] == ("Matches", "1")
    assert run(pattern=r"^\w+", sample="a\nb").items[0] == ("Matches", "2")
    assert run(pattern="a.b", sample="a\nb").items[0] == ("Matches", "0")
    assert run(pattern="a.b", sample="a\nb", dotall=True).items[0] == ("Matches", "1")


def test_files_crlf_binary_and_limit(tmp_path):
    a = tmp_path / "a.txt"
    a.write_bytes(b"x\r\nx\r\ny\r\n")
    b = tmp_path / "b.bin"
    b.write_bytes(b"\x00\x01x")
    r = run(pattern="x$", sample="", files=f"{a};{b}")
    assert [row[:3] for row in r.rows] == [["a.txt", 1, 1], ["a.txt", 2, 1]]  # Windows line ends do not hide $
    assert "Skipped 1 binary" in r.note
    r = run(pattern="o", sample="o" * 50, max="10")
    assert len(r.rows) == 10 and r.items[0] == ("Matches", "50")


def test_bad_input_refused_with_friendly_message(tmp_path):
    with pytest.raises(InputError, match="not a valid regular expression: missing \\), unterminated subpattern at position 1"):
        run(pattern="(abc")
    with pytest.raises(InputError, match="replacement is not valid"):
        run(pattern="(a)", use_replace=True, replace=r"\3")
    with pytest.raises(InputError, match="Enter a regular expression"):
        run(pattern="")
    with pytest.raises(InputError, match="paste some sample text"):
        run(sample="  ")
    with pytest.raises(InputError, match="File not found"):
        run(files=str(tmp_path / "gone.txt"))
    with pytest.raises(InputError, match="Most matches"):
        run(max="0")
