from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_nested_empty_and_junk(tmp_path):
    (tmp_path / "a" / "b" / "c").mkdir(parents=True)
    (tmp_path / "keep").mkdir()
    (tmp_path / "keep" / "file.txt").write_text("x")
    (tmp_path / "junk").mkdir()
    (tmp_path / "junk" / "Thumbs.db").write_text("x")
    found = {p.relative_to(tmp_path).as_posix() for p in core.find_empty(tmp_path)}
    assert found == {"a", "a/b", "a/b/c", "junk"}
    assert {p.name for p in core.find_empty(tmp_path, ignore_junk=False)} == {"a", "b", "c"}


def test_remove(tmp_path):
    (tmp_path / "a" / "b").mkdir(parents=True)
    (tmp_path / "x").mkdir()
    (tmp_path / "x" / "desktop.ini").write_text("x")
    r = app.compute({"folder": str(tmp_path), "junk": True, "remove": True})
    assert r.items[0] == ("Folders removed", "3")
    assert r.items[1] == ("Could not remove", "0")
    assert list(tmp_path.iterdir()) == []


def test_root_never_removed(tmp_path):
    assert core.find_empty(tmp_path) == []


def test_preview_counts_and_depth(tmp_path):
    (tmp_path / "a" / "b" / "c").mkdir(parents=True)
    (tmp_path / "d").mkdir()
    (tmp_path / "full" / "e").mkdir(parents=True)
    (tmp_path / "full" / "x.txt").write_text("x")
    r = app.compute({"folder": str(tmp_path), "junk": True, "remove": False})
    # a, a/b, a/b/c, d, full/e are empty; full is not. Top-level groups: a, d, full/e
    assert r.items == [("Empty folders found", "5"), ("Top-level empty folders", "3")]
    assert r.rows[0][1] == 3  # deepest first
    assert (tmp_path / "a" / "b" / "c").is_dir()  # preview changes nothing


def test_bad_folder_and_drive_root(tmp_path):
    with pytest.raises(InputError, match="Choose a folder"):
        app.compute({"folder": " ", "junk": True, "remove": False})
    with pytest.raises(InputError, match="not found"):
        app.compute({"folder": str(tmp_path / "missing"), "junk": True, "remove": False})
    root = Path(tmp_path.resolve().anchor)
    with pytest.raises(InputError, match="whole drive"):
        app.compute({"folder": str(root), "junk": True, "remove": True})


def test_links_are_content_and_never_followed(tmp_path):
    outside = tmp_path / "outside"
    (outside / "empty-inside").mkdir(parents=True)
    root = tmp_path / "root"
    (root / "holder").mkdir(parents=True)
    (root / "plain").mkdir()
    try:
        (root / "holder" / "link").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("this system does not allow symbolic links")
    found = core.find_empty(root)
    assert found == [root / "plain"]                        # holder keeps its link, so it is not empty
    app.compute({"folder": str(root), "junk": True, "remove": True})
    assert (outside / "empty-inside").is_dir()              # nothing outside the chosen folder is removed
    assert (root / "holder" / "link").is_symlink()
