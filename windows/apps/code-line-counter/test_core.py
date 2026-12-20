from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

PY = '''#!/usr/bin/env python3
"""Module docstring
spanning two lines."""

import os  # comment after code

def f():
    s = """not a
docstring"""
    return s
'''
JS = '''// header
/* block
   still */ let x = 1;
let s = "/* not a comment";
let y = 2; /* trailing
comment */

/* one */ /* two */
'''


def run(folder, **kw):
    v = {"folder": str(folder), "skip": core.DEFAULT_SKIP, "only": "", "skip_min": True, "max_mb": "5"}
    v.update(kw)
    return app.compute(v)


def test_python_counted_by_hand():
    # lines 1-3 comment (shebang, 2-line docstring); 4, 6 blank; 5, 7, 8, 9, 10 code (8-9 is a string, not a docstring)
    assert core.count_text(PY, core.LANGS["Python"]) == {"blank": 2, "comment": 3, "code": 5}


def test_c_style_blocks_strings_and_trailing_comments():
    # 1, 2, 6, 8 comment; 3 (code after */), 4 (/* inside a string), 5 (code before /*) code; 7 blank
    assert core.count_text(JS, core.LANGS["JavaScript"]) == {"blank": 1, "comment": 4, "code": 3}
    assert core.count_text("<!-- hi -->\n<p>don't</p>", core.LANGS["HTML"]) == {"blank": 0, "comment": 1, "code": 1}
    assert core.count_text("@echo off\r\nREM note\r\n:: note\r\nrem\r\n", core.LANGS["Batch"]) == \
        {"blank": 0, "comment": 3, "code": 1}
    assert core.count_text("--[[ a\nb ]]\n-- c\nprint(1)", core.LANGS["Lua"]) == {"blank": 0, "comment": 3, "code": 1}


def test_folder_table_skips_libraries_and_minified(tmp_path):
    (tmp_path / "app.py").write_text(PY, encoding="utf-8")
    (tmp_path / "web").mkdir()
    (tmp_path / "web" / "main.js").write_text(JS, encoding="utf-8")
    (tmp_path / "web" / "lib.min.js").write_text("var a=1;" * 10, encoding="utf-8")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "big.js").write_text("x\n" * 1000, encoding="utf-8")
    (tmp_path / "notes.docx").write_bytes(b"PK")  # unknown type, ignored
    r = run(tmp_path)
    assert r.rows == [["Python", 1, 2, 3, 5, "62.5%"], ["JavaScript", 1, 1, 4, 3, "37.5%"],
                      ["Total", 2, 3, 7, 8, "100%"]]
    assert dict(r.items)["Comment lines"] == "7 (88 per 100 code lines)"  # 7 / 8 = 0.875
    assert "1 minified" in r.note
    assert [row[0] for row in run(tmp_path, only="js").rows] == ["JavaScript", "Total"]


def test_line_endings_bom_and_empty_files(tmp_path):
    (tmp_path / "a.py").write_bytes(b"\xef\xbb\xbfx = 1\r\n\r\n# c\r\n")
    (tmp_path / "b.py").write_bytes(b"")
    r = run(tmp_path)
    assert r.rows[0] == ["Python", 2, 1, 1, 1, "100.0%"]
    assert core.count_text("a\nb", core.LANGS["Python"])["code"] == 2  # no line break at the end still 2 lines


def test_bad_input_refused_with_friendly_message(tmp_path):
    with pytest.raises(InputError, match="not a file type this counter knows"):
        run(tmp_path, only="docx")
    with pytest.raises(InputError, match="Folder not found"):
        run(tmp_path / "missing")
    with pytest.raises(InputError, match="greater than 0"):
        run(tmp_path, max_mb="0")
    with pytest.raises(InputError, match="project folder"):
        run("")
    assert "No source files found" in run(tmp_path).note
