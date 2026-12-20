from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

LOG = """2024-01-01 10:00:00 INFO Server started
2024-01-01 10:00:01 DEBUG cache warm
2024-01-01 10:00:02 WARN disk 91% full
2024-01-01 10:00:03 ERROR Payment failed for order 17
Traceback (most recent call last):
  File "pay.py", line 3
2024-01-01 10:00:04 INFO GET /health 200
plain text line
2024-01-01 10:00:05 error timeout talking to bank
2024-01-01 10:00:06 INFO user ali logged in
"""


def run(tmp_path, text=LOG, encoding="utf-8", **kw):
    f = tmp_path / "app.log"
    f.write_bytes(text.encode(encoding))
    v = {"file": str(f), "last": "200", "level": "All lines", "contains": "", "hide": "", "regex": False,
         "match_case": False}
    v.update(kw)
    return app.compute(v)


def test_levels_counted_with_stack_trace_kept_with_error(tmp_path):
    # errors: line 4, its traceback lines 5-6, and the lower-case 'error' on line 9 = 4; one WARN
    r = run(tmp_path)
    items = dict(r.items)
    assert items["Matching lines"] == "10 of 10"
    assert items["Errors and worse in file"] == "4"
    assert items["Warnings in file"] == "1"
    errs = run(tmp_path, level="Errors only")
    assert [row[0] for row in errs.rows] == [4, 5, 6, 9]
    assert errs.rows[1][1] == "ERROR"
    assert len(run(tmp_path, level="Warnings and errors").rows) == 5


def test_tail_keeps_newest_lines_in_order(tmp_path):
    r = run(tmp_path, level="Errors only", last="2")
    assert [row[0] for row in r.rows] == [6, 9]
    assert "last 2 of 4 matching" in r.note
    big = "".join(f"line {i}\n" for i in range(1, 200001))
    r = run(tmp_path, big, last="3")
    assert [row[2] for row in r.rows] == ["line 199998", "line 199999", "line 200000"]
    assert r.rows[-1][0] == 200000


def test_contains_hide_and_regex(tmp_path):
    assert [row[0] for row in run(tmp_path, contains="ORDER").rows] == [4]
    assert len(run(tmp_path, hide="health").rows) == 9
    assert [row[0] for row in run(tmp_path, contains=r"user \w+ logged", regex=True).rows] == [10]
    assert run(tmp_path, contains="ORDER", match_case=True).rows == []


def test_windows_line_endings_and_utf16(tmp_path):
    r = run(tmp_path, "INFO one\r\nERROR two\r\n", encoding="utf-8")
    assert r.rows == [[1, "INFO", "INFO one"], [2, "ERROR", "ERROR two"]]
    r = run(tmp_path, "INFO shuru\r\nERROR خرابی\r\n", encoding="utf-16")
    assert r.rows[1] == [2, "ERROR", "ERROR خرابی"]
    assert core.level_of("errors were not found") == 0  # 'errors' is not the level word ERROR


def test_bad_input_refused_with_friendly_message(tmp_path):
    with pytest.raises(InputError, match="valid regular expression"):
        run(tmp_path, contains="(oops", regex=True)
    with pytest.raises(InputError, match="matches empty text"):
        run(tmp_path, contains="x*", regex=True)
    with pytest.raises(InputError, match="at most 5000"):
        run(tmp_path, last="999999")
    with pytest.raises(InputError, match="valid number"):
        run(tmp_path, last="lots")
    with pytest.raises(InputError, match="File not found"):
        app.compute({"file": str(tmp_path / "x.log"), "last": "5", "level": "All lines", "contains": "", "hide": "",
                     "regex": False, "match_case": False})
    assert "empty" in run(tmp_path, "").note
