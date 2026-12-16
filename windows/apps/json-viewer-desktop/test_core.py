import json
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

DOC = '{"name": "Ali", "items": [{"id": 1, "price": 1.10}, {"id": 2}], "ok": true, "x": null}'


def run(tmp_path, text=DOC, name="d.json", **kw):
    f = tmp_path / name
    f.write_text(text, encoding="utf-8")
    v = {"file": str(f), "start": "", "depth": "1", "find": "", "max_rows": "2000"}
    v.update(kw)
    return app.compute(v)


def test_tree_counts_and_depth_by_hand(tmp_path):
    # values: root, name, items, items[0], id, price, items[1], id, ok, x = 10; deepest: $.items[0].id = level 3
    r = run(tmp_path)
    items = dict(r.items)
    assert items["Values in the file"] == "10"
    assert items["Deepest nesting"] == "3 levels"
    assert items["Top level"] == "{4 keys}"
    assert [row[0] for row in r.rows] == ["$", "$.name", "$.items", "$.ok", "$.x"]
    assert r.rows[2] == ["$.items", "    items", "array", "[2 items]"]
    assert r.rows[1][3] == '"Ali"' and r.rows[3][3] == "true" and r.rows[4][3] == "null"
    assert len(run(tmp_path, depth="2").rows) == 7  # the 5 above plus items[0] and items[1]


def test_start_path_last_item_and_numbers_kept_exactly(tmp_path):
    r = run(tmp_path, start="$.items[-1]")
    assert r.rows == [["$.items[1]", "[1]", "object", "{1 key}"], ["$.items[1].id", "    id", "number", "2"]]
    r = run(tmp_path, start="items[0].price", depth="0")
    assert r.rows[0][3] == "1.10"  # not 1.1
    big = "9" * 5000  # longer than Python's default int-to-text limit
    assert core.parse('{"n": %s}' % big).data["n"] == big
    assert core.parse_path('a["full name"][2].b') == ["a", "full name", 2, "b"]


def test_find_keys_and_values(tmp_path):
    r = run(tmp_path, find="ID")
    assert r.items[0] == ("Showing", "2 matches")
    assert [row[0] for row in r.rows] == ["$.items[0].id", "$.items[1].id"]
    assert [row[0] for row in run(tmp_path, find="ali").rows] == ["$.name"]
    assert run(tmp_path, find="zzz").rows == []


def test_json_lines_duplicates_and_utf16(tmp_path):
    r = run(tmp_path, '{"a": 1}\n\n{"a": 2, "a": 3}\n', name="d.jsonl")
    assert r.items[3] == ("Top level", "[2 items]")
    assert "JSON Lines" in r.note and "1 key(s) appear twice" in r.note
    assert core.parse('{"a": 1, "a": 2}').data == {"a": "2"}
    f = tmp_path / "u.json"
    f.write_bytes(json.dumps({"shehar": "لاہور"}, ensure_ascii=False).encode("utf-16"))
    assert core.load(f).data == {"shehar": "لاہور"}


def test_rows_capped(tmp_path):
    r = run(tmp_path, json.dumps(list(range(100))), max_rows="10")
    assert len(r.rows) == 10 and "Only the first 10 rows" in r.note


def test_bad_input_refused_with_friendly_message(tmp_path):
    with pytest.raises(InputError, match=r"line 2, column [89]\b"):  # Python 3.13+ points at the comma (8), older versions at the brace (9)
        run(tmp_path, '{"a": 1,\n "b": 2,}')  # the stray comma is the 8th character of line 2
    with pytest.raises(InputError, match="has 2 item"):
        run(tmp_path, start="items[5]")
    with pytest.raises(InputError, match="no key"):
        run(tmp_path, start="items[0].nope")
    with pytest.raises(InputError, match="Cannot read the path"):
        run(tmp_path, start="items[x")
    with pytest.raises(InputError, match="empty"):
        run(tmp_path, "  \n")
    with pytest.raises(InputError, match="Levels to show"):
        run(tmp_path, depth="-1")
    with pytest.raises(InputError, match="File not found"):
        app.compute({"file": str(tmp_path / "none.json"), "start": "", "depth": "1", "find": "", "max_rows": "10"})
    with pytest.raises(InputError, match="nested too deeply"):
        core.parse("[" * 100000 + "]" * 100000)
