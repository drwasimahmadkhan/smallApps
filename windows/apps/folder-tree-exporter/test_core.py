from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def setup(tmp_path):
    root = tmp_path / "Project"
    (root / "A" / "deep").mkdir(parents=True)
    (root / "A" / "x.txt").write_bytes(b"x" * 100)
    (root / "A" / "deep" / "y.txt").write_bytes(b"y" * 200)
    (root / "b.txt").write_bytes(b"b" * 10)
    (root / "Z.doc").write_bytes(b"z")
    (root / ".hidden").write_bytes(b"h" * 5)
    return root


def base(folder, **kw):
    return {"folder": str(folder), "depth": "5", "files": True, "sizes": False, "hidden": False,
            "style": "Lines (├──)", "out": "", **kw}


def test_tree_lines_by_hand(tmp_path):
    root = setup(tmp_path)
    r = app.compute(base(root))
    lines = r.text.splitlines()
    assert lines[0] == str(root) + "\\"
    assert lines[1:] == ["├── A\\",
                         "│   ├── deep\\",
                         "│   │   └── y.txt",
                         "│   └── x.txt",
                         "├── b.txt",
                         "└── Z.doc"]  # folders first, then files, case ignored
    assert dict(r.items)["Folders"] == "2" and dict(r.items)["Files"] == "4"


def test_depth_limit_summarises_deeper_folders(tmp_path):
    root = setup(tmp_path)
    lines = app.compute(base(root, depth="1", style="Plain text (|--)")).text.splitlines()
    assert lines[1:] == ["|-- A\\  (2 file(s), 1 folder(s) inside, not shown)", "|-- b.txt", "`-- Z.doc"]
    lines = app.compute(base(root, files=False)).text.splitlines()
    assert lines[1:] == ["└── A\\", "    └── deep\\"]


def test_sizes_and_hidden(tmp_path):
    root = setup(tmp_path)
    r = app.compute(base(root, sizes=True))
    lines = r.text.splitlines()
    assert lines[0].endswith("[311 B]")       # 100 + 200 + 10 + 1
    assert lines[1] == "├── A\\  [300 B]"      # 100 + 200 inside A
    assert "Hidden files" in r.note
    r = app.compute(base(root, sizes=True, hidden=True))
    assert r.text.splitlines()[0].endswith("[316 B]") and ".hidden" in r.text


def test_save_as_text_never_overwrites(tmp_path):
    root = setup(tmp_path)
    out = tmp_path / "tree.txt"
    out.write_text("keep me")
    r = app.compute(base(root, out=str(out)))
    saved = Path(dict(r.items)["Saved as"])
    assert saved.name == "tree (2).txt" and out.read_text() == "keep me"
    data = saved.read_bytes()
    assert data.startswith(b"\xef\xbb\xbf") and b"\r\n" in data and "└── Z.doc".encode() in data
    r = app.compute(base(root, out=str(tmp_path / "plain")))
    assert Path(dict(r.items)["Saved as"]).name == "plain.txt"


def test_empty_folder(tmp_path):
    r = app.compute(base(tmp_path))
    assert r.text.splitlines() == [str(tmp_path) + "\\"] and dict(r.items)["Files"] == "0"


def test_bad_inputs_are_refused(tmp_path):
    with pytest.raises(InputError, match="Choose a folder"):
        app.compute(base(""))
    with pytest.raises(InputError, match="at least 1"):
        app.compute(base(tmp_path, depth="0"))
    with pytest.raises(InputError, match="whole number"):
        app.compute(base(tmp_path, depth="2.5"))
    with pytest.raises(InputError, match="tree style"):
        app.compute(base(tmp_path, style="Fancy"))
    with pytest.raises(InputError, match="Folder not found"):
        app.compute(base(tmp_path, out=str(tmp_path / "no" / "tree.txt")))


def test_very_deep_folders_stop_safely(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "MAX_LEVELS", 2)
    (tmp_path / "a" / "b" / "c").mkdir(parents=True)
    (tmp_path / "a" / "b" / "c" / "f.txt").write_text("x")
    r = app.compute(base(tmp_path, depth="10"))
    assert "more than 2 levels deep, not read" in r.text and "f.txt" not in r.text
    assert "could not be opened" in r.note
