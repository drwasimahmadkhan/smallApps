from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)
PY = "import csv\n\ndef rows(path):\n\twith open(path, newline='') as f:\n\t\treturn list(csv.reader(f))"
SQL = "SELECT name, SUM(amount)\nFROM sales\nGROUP BY name;"


def form(path, **kw):
    v = {"book": str(path), "action": core.SEARCH, "title": "", "language": "", "tags": "", "code": "",
         "source": "", "words": ""}
    v.update(kw)
    return v


def library(tmp_path):
    p = tmp_path / "snippets.csv"
    core.run(form(p, action=core.ADD, title="Read a CSV", code=PY, tags="csv, files"), TODAY)
    core.run(form(p, action=core.ADD, title="Sales by name", code=SQL, tags="report"), TODAY)
    core.run(form(p, action=core.ADD, title="Excel-safe minus", code="-- comment first\n=SUM(A1:A3)", language="SQL"),
             TODAY)
    return p


def test_add_show_exact_code_and_guess(tmp_path):
    p = library(tmp_path)
    r = core.run(form(p, action=core.SHOW, title="read a csv"), TODAY)
    assert r.text == PY                                   # tabs and blank line kept exactly
    assert dict(r.items)["Language"] == "Python"           # guessed from "import csv" / "def"
    assert dict(r.items)["Lines"] == "5"
    r = core.run(form(p, action=core.SHOW, title="Excel-safe minus"), TODAY)
    assert r.text == "-- comment first\n=SUM(A1:A3)"
    assert "\"'-- comment first" in p.read_text(encoding="utf-8-sig")   # stored so Excel will not run it
    assert core.guess(SQL) == "SQL" and core.guess("#include <stdio.h>\nint main(){}") == "C"
    assert core.guess("const x = 1;\nconsole.log(x)") == "JavaScript" and core.guess("hello there") == "Text"


def test_search_by_words_language_and_tag(tmp_path):
    p = library(tmp_path)
    r = core.run(form(p, words="csv"), TODAY)
    assert [row[0] for row in r.rows] == ["Read a CSV"]
    r = core.run(form(p, language="sql"), TODAY)
    assert [row[0] for row in r.rows] == ["Excel-safe minus", "Sales by name"]
    r = core.run(form(p, words="#report sum"), TODAY)
    assert r.rows == [["Sales by name", "SQL", "#report", 3, "16-Dec-2026", "SELECT name, SUM(amount)"]]
    items = dict(core.run(form(p), TODAY).items)
    assert items["Snippets found"] == "3 of 3" and items["Languages"] == "SQL (2), Python (1)"
    assert items["Lines of code found"] == "10"           # 5 + 3 + 2


def test_replace_remove_and_add_from_file(tmp_path):
    p = library(tmp_path)
    core.run(form(p, action=core.REPLACE, title="sales by NAME", code=SQL.replace("SUM", "COUNT")), date(2026, 12, 17))
    r = core.run(form(p, action=core.SHOW, title="Sales by name"), TODAY)
    assert "COUNT(amount)" in r.text and dict(r.items)["Last changed"] == "17-Dec-2026 (version 2)"
    assert dict(r.items)["Tags"] == "#report"              # empty Tags box keeps the old tags
    r = core.run(form(p, action=core.REMOVE, title="Excel-safe minus"), TODAY)
    assert [row[0] for row in r.rows] == ["Read a CSV", "Sales by name"]
    src = tmp_path / "Backup Script.ps1"
    src.write_bytes("\ufeffGet-ChildItem C:\\Data\r\nWrite-Host 'done'\r\n".encode("utf-8"))
    r = core.run(form(p, action=core.ADD_FILE, source=str(src)), TODAY)
    assert r.note.startswith('Added "Backup Script" (PowerShell).')
    r = core.run(form(p, action=core.SHOW, title="Backup Script"), TODAY)
    assert r.text == "Get-ChildItem C:\\Data\nWrite-Host 'done'"


def test_bad_input_is_refused(tmp_path):
    p = library(tmp_path)
    with pytest.raises(InputError, match="already a snippet"):
        core.run(form(p, action=core.ADD, title="READ A CSV", code="x"), TODAY)
    with pytest.raises(InputError, match="Enter the code"):
        core.run(form(p, action=core.ADD, title="Empty", code="\n\n  "), TODAY)
    with pytest.raises(InputError, match="too long"):
        core.run(form(p, action=core.ADD, title="Huge", code="x" * 32001), TODAY)
    with pytest.raises(InputError, match="Did you mean Read a CSV"):
        core.run(form(p, action=core.SHOW, title="read csv"), TODAY)
    with pytest.raises(InputError, match="Nothing to change"):
        core.run(form(p, action=core.REPLACE, title="Read a CSV"), TODAY)
    exe = tmp_path / "tool.exe"
    exe.write_bytes(b"MZ\x00\x00\x90")
    with pytest.raises(InputError, match="not a text file"):
        core.run(form(p, action=core.ADD_FILE, source=str(exe)), TODAY)
    with pytest.raises(InputError, match="Language"):
        core.run(form(p, action=core.ADD, title="X", code="y", language="py<script>"), TODAY)
    with pytest.raises(InputError, match="no snippet library"):
        core.run(form(tmp_path / "none.csv"), TODAY)


def test_spec_matches_catalog():
    assert app.SPEC["name"] == "Snippet Library" and app.SPEC["tagline"] == "Store code snippets offline"
