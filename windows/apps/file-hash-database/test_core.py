import os
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

T = 1_700_000_000
ABC = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"  # SHA-256("abc"), FIPS 180-2 example


def put(p: Path, data: bytes, t: float = T):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    os.utime(p, (t, t))


def setup(tmp_path):
    d = tmp_path / "docs"
    put(d / "a.txt", b"abc")
    put(d / "b.txt", b"hello")
    put(d / "c.txt", b"12345")
    put(d / "d.txt", b"delete me")
    put(d / "e.txt", b"rename me")
    put(d / "Thumbs.db", b"cache")
    return d


def base(folder, **kw):
    return {"folder": str(folder), "action": app.ACTIONS[1], "database": "", "recursive": True,
            "skip": "Thumbs.db; ~$*", "quick": False, "show_all": False, **kw}


def test_save_writes_reference_hashes(tmp_path):
    d = setup(tmp_path)
    r = app.compute(base(d))
    assert dict(r.items)["Files saved"] == "5"                 # Thumbs.db skipped
    db = d / "file-hashes.csv"
    text = db.read_text(encoding="utf-8")
    assert text.startswith(core.MAGIC)
    assert f"{ABC},3,{T}.000,a.txt" in text.splitlines()
    r = app.compute(base(d, action=app.ACTIONS[0]))
    assert dict(r.items)["Changes found"] == "0" and dict(r.items)["Unchanged"] == "5"
    assert r.rows == [] and "Every file matches" in r.note     # the list file itself is not a new file


def test_check_finds_each_kind_of_change_by_hand(tmp_path):
    d = setup(tmp_path)
    app.compute(base(d))
    put(d / "b.txt", b"hello world", T + 600)                  # edited: 5 -> 11 bytes, new date
    put(d / "c.txt", b"12346", T)                              # same size and date, one byte differs
    (d / "d.txt").unlink()
    (d / "sub").mkdir()
    (d / "e.txt").rename(d / "sub" / "e2.txt")
    put(d / "f.txt", b"brand new")
    r = app.compute(base(d, action=app.ACTIONS[0]))
    got = {row[1]: (row[0], row[2]) for row in r.rows}
    assert got == {"c.txt": ("Changed, date not", got["c.txt"][1]),
                   "b.txt": ("Changed", "size 5 -> 11 bytes"),
                   "d.txt": ("Missing", "deleted or moved out of the folder"),
                   "sub/e2.txt": ("Moved or renamed", "was e.txt"),
                   "f.txt": ("New", "not in the saved list")}
    assert [row[1] for row in r.rows][0] == "c.txt"            # possible damage listed first
    items = dict(r.items)
    assert items["Changes found"] == "5" and items["Unchanged"] == "1"
    assert items["New / missing / renamed"] == "1 / 1 / 1"
    assert "may be damaged" in r.note
    # a quick check trusts size and date, so it cannot see the damaged c.txt
    q = app.compute(base(d, action=app.ACTIONS[0], quick=True))
    assert "c.txt" not in [row[1] for row in q.rows] and dict(q.items)["Unchanged"] == "2"


def test_list_elsewhere_and_case_insensitive_names(tmp_path):
    d = setup(tmp_path)
    db = tmp_path / "lists" / "docs-hashes"
    db.parent.mkdir()
    app.compute(base(d, database=str(db)))
    assert (tmp_path / "lists" / "docs-hashes.csv").is_file() and not (d / "file-hashes.csv").exists()
    (d / "a.txt").rename(d / "A.TXT")                          # Windows sees the same file
    r = app.compute(base(d, action=app.ACTIONS[0], database=str(db) + ".csv", show_all=True))
    assert dict(r.items)["Changes found"] == "0"
    assert len(r.rows) == 5 and {row[0] for row in r.rows} == {"Unchanged"}


def test_bad_inputs_are_refused(tmp_path):
    d = setup(tmp_path)
    with pytest.raises(InputError, match="No saved list"):
        app.compute(base(d, action=app.ACTIONS[0]))
    junk = tmp_path / "junk.csv"
    junk.write_text("name,size\nx,1\n")
    with pytest.raises(InputError, match="not a list saved"):
        app.compute(base(d, action=app.ACTIONS[0], database=str(junk)))
    junk.write_text(core.MAGIC + "\nsha256,size,modified,path\nnot-a-hash,1,2,x.txt\n")
    with pytest.raises(InputError, match="Line 3 .* damaged"):
        app.compute(base(d, action=app.ACTIONS[0], database=str(junk)))
    with pytest.raises(InputError, match="Choose a folder"):
        app.compute(base(" "))
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(InputError, match="no files"):
        app.compute(base(empty))
    with pytest.raises(InputError, match="Folder not found"):
        app.compute(base(d, database=str(tmp_path / "nope" / "x.csv")))
