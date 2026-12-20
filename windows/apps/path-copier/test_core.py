import os
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
NL = core.SEPARATORS["One per line"]


@pytest.fixture
def clip(monkeypatch):
    got = []
    monkeypatch.setattr(core, "to_clipboard", lambda text: got.append(text) or True)
    return got


def make(tmp_path):
    d = tmp_path / "Client Files"
    (d / "sub").mkdir(parents=True)
    for rel in ("b report.pdf", "a.txt", "sub/c.pdf"):
        (d / rel).write_text("x")
    return d


def base(**kw):
    return {"files": "", "folder": "", "pattern": "*", "recursive": False, "format": "Full path",
            "separator": "One per line", "sort": "As picked", "clipboard": True, **kw}


def test_picked_files_full_paths_on_clipboard(tmp_path, clip):
    d = make(tmp_path)
    b, a = d / "b report.pdf", d / "a.txt"
    r = app.compute(base(files=f"{b};{a}"))
    want = os.path.abspath(b) + NL + os.path.abspath(a)            # kept in the order picked
    assert r.text == want and clip == [want]
    assert dict(r.items)["Paths"] == "2" and dict(r.items)["On the clipboard"] == "Yes"
    assert dict(r.items)["Characters"] == str(len(want))
    r = app.compute(base(files=f"{b};{a}", sort="Name A to Z", format="Full path in quotes", separator="Semicolons"))
    assert r.text == f'"{os.path.abspath(a)}";"{os.path.abspath(b)}"'


def test_names_relative_and_links(tmp_path, clip):
    d = make(tmp_path)
    v = base(folder=str(d), recursive=True, sort="Folder, then name")
    assert app.compute({**v, "format": "File name only", "separator": "Commas"}).text == "a.txt, b report.pdf, c.pdf"
    assert app.compute({**v, "format": "Name without extension", "separator": "Commas"}).text == "a, b report, c"
    rel = app.compute({**v, "format": "Path relative to the folder"}).text
    assert rel == NL.join(["a.txt", "b report.pdf", os.path.join("sub", "c.pdf")])
    slash = app.compute({**v, "format": "Forward slashes", "pattern": "c.pdf"}).text
    assert slash == os.path.abspath(d / "sub" / "c.pdf").replace("\\", "/") and "\\" not in slash
    url = app.compute({**v, "format": "File link (file:///)", "pattern": "b*"}).text
    assert url.startswith("file:///") and url.endswith("/Client%20Files/b%20report.pdf")


def test_spaces_separator_quotes_only_when_needed(tmp_path, clip):
    d = make(tmp_path)
    r = app.compute(base(folder=str(d), format="File name only", separator="Spaces (quoted when needed)"))
    assert r.text == 'a.txt "b report.pdf"'
    # picked files with no folder: relative to the folder they share
    r = app.compute(base(files=f"{d / 'a.txt'};{d / 'sub' / 'c.pdf'}", format="Path relative to the folder"))
    assert r.text == NL.join(["a.txt", os.path.join("sub", "c.pdf")])


def test_clipboard_off_and_duplicates(tmp_path, clip):
    d = make(tmp_path)
    a = d / "a.txt"
    r = app.compute(base(files=f"{a};{a}", clipboard=False))
    assert r.text == os.path.abspath(a) and clip == []
    assert dict(r.items)["On the clipboard"] == "No (not asked)"
    assert dict(r.items)["Longest full path"] == f"{len(os.path.abspath(a))} characters"


def test_bad_inputs_are_refused(tmp_path, clip):
    d = make(tmp_path)
    with pytest.raises(InputError, match="Choose some files or a folder"):
        app.compute(base())
    with pytest.raises(InputError, match="File not found"):
        app.compute(base(files=str(d / "missing.pdf")))
    with pytest.raises(InputError, match="No files match"):
        app.compute(base(folder=str(d), pattern="*.xlsx"))
    with pytest.raises(InputError, match="path format"):
        app.compute(base(folder=str(d), format="Shortest"))
    with pytest.raises(InputError, match="sort"):
        app.compute(base(folder=str(d), sort="Random"))
    assert clip == []
