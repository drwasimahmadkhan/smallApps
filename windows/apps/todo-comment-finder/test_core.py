from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

PY = '''# TODO(ali): handle Urdu names
print('TODO list')  # not a note: the tag is in a string, before any comment mark
x = 1  # FIXME - off by one
# todo lower case is not a tag when matching case
# TODOS is a different word
'''
JS = '''/* HACK: works around a bug in IE */
const a = 1; // XXX
/**
 * BUG[sara] crashes on empty input
 */
'''


def run(folder, **kw):
    v = {"folder": str(folder), "tags": core.DEFAULT_TAGS, "types": core.DEFAULT_TYPES, "skip": core.DEFAULT_SKIP,
         "comments_only": True, "match_case": True}
    v.update(kw)
    return app.compute(v)


def make(tmp_path):
    (tmp_path / "a.py").write_text(PY, encoding="utf-8")
    (tmp_path / "web").mkdir()
    (tmp_path / "web" / "b.js").write_text(JS, encoding="utf-8")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "c.js").write_text("// TODO library note", encoding="utf-8")
    return tmp_path


def test_finds_tags_with_author_and_note(tmp_path):
    r = run(make(tmp_path))
    js = str(Path("web") / "b.js")
    assert r.rows == [["TODO", "a.py", 1, "ali", "handle Urdu names"], ["FIXME", "a.py", 3, "", "off by one"],
                      ["HACK", js, 1, "", "works around a bug in IE"], ["XXX", js, 2, "", ""],
                      ["BUG", js, 4, "sara", "crashes on empty input"]]
    items = dict(r.items)
    assert items["Notes found"] == "5"
    assert items["Files with notes"] == "2 of 2 searched"
    assert items["Most notes in"] == f"{js} (3)"


def test_case_and_comment_options(tmp_path):
    make(tmp_path)
    r = run(tmp_path, match_case=False)
    assert [row[2] for row in r.rows if row[1] == "a.py"] == [1, 3, 4]  # 'todo lower case' now counts; TODOS never
    r = run(tmp_path, comments_only=False)
    assert [row[2] for row in r.rows if row[1] == "a.py"] == [1, 2, 3]  # the string on line 2 now counts
    r = run(tmp_path, tags="FIXME")
    assert dict(r.items)["By tag"] == "FIXME 1"


def test_types_and_skip_folders(tmp_path):
    make(tmp_path)
    assert {row[1] for row in run(tmp_path, types="py").rows} == {"a.py"}
    r = run(tmp_path, skip="")
    assert str(Path("node_modules") / "c.js") in {row[1] for row in r.rows}
    (tmp_path / "pic.py").write_bytes(b"\x00\x01# TODO")
    assert "1 file(s) were skipped" in run(tmp_path).note
    assert core.find_in_text("SELECT 1 -- TODO index", core.make_tag_pattern("TODO", True), True, ".sql")[0][3] == "index"
    assert core.find_in_text("x = a -- TODO", core.make_tag_pattern("TODO", True), True, ".py") == []


def test_bad_input_refused_with_friendly_message(tmp_path):
    with pytest.raises(InputError, match="at least one tag"):
        run(tmp_path, tags=" , ")
    with pytest.raises(InputError, match="is not a tag"):
        run(tmp_path, tags="TO DO")
    with pytest.raises(InputError, match="not a file type"):
        run(tmp_path, types="p/y")
    with pytest.raises(InputError, match="Folder not found"):
        run(tmp_path / "none")
    assert "No tagged notes" in run(tmp_path).note
