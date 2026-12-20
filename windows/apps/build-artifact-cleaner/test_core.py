import os
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def link_folder(target, link):
    """A Windows junction (what the apps must not follow; needs no admin rights) or, elsewhere, a symlink."""
    import os
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
        return
    try:
        os.symlink(target, link, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("this system does not allow folder links")


def put(path: Path, size: int = 0):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)


def tree(tmp):
    put(tmp / "proj_py" / "setup.py")
    put(tmp / "proj_py" / "build" / "lib" / "x.py", 8)
    put(tmp / "proj_py" / "__pycache__" / "a.pyc", 100)
    put(tmp / "proj_py" / "pkg.egg-info" / "PKG-INFO", 2)
    put(tmp / "docs" / "build" / "report.docx", 500)          # no project file next to it: not output
    put(tmp / "net" / "App.csproj")
    put(tmp / "net" / "bin" / "Debug" / "app.dll", 1000)
    put(tmp / "net" / "obj" / "x", 10)
    put(tmp / "rust" / "Cargo.toml")
    put(tmp / "rust" / "target" / "debug" / "x", 50)
    put(tmp / "web" / "package.json")
    put(tmp / "web" / "dist" / "package.json")                 # a whole project inside dist: left alone
    put(tmp / "node_modules" / "lib" / "__pycache__" / "z.pyc", 7)
    return tmp


def run(folder, **kw):
    v = {"folder": str(folder), "kind": "All kinds", "extra": "", "delete": False}
    v.update(kw)
    return app.compute(v)


def test_lists_only_real_artifacts(tmp_path):
    r = run(tree(tmp_path))
    j = os.path.join
    assert [row[1] for row in r.rows] == [j("net", "bin"), j("net", "obj"), j("proj_py", "__pycache__"),
                                          j("proj_py", "build"), j("proj_py", "pkg.egg-info"), j("rust", "target"),
                                          j("web", "dist")]
    assert r.rows[0][4] == "next to App.csproj" and r.rows[5][0] == "Rust"
    assert r.rows[-1][5] == "Kept" and "package.json" in r.rows[-1][4]
    # 1000 + 10 + 100 + 8 + 2 + 50 = 1170 bytes = 1.14 KB
    assert r.items[0] == ("Space you can free", "1.1 KB")
    assert dict(r.items)["Folders found"] == "6"
    assert (tmp_path / "net" / "bin").exists()  # listing deletes nothing


def test_kind_filter_and_extra_names(tmp_path):
    tree(tmp_path)
    assert [row[1] for row in run(tmp_path, kind="Rust").rows] == [os.path.join("rust", "target")]
    put(tmp_path / "web" / ".cache" / "c", 3)
    r = run(tmp_path, kind="Rust", extra=".cache")
    assert [row[0] for row in r.rows] == ["Rust", "Extra"]  # rust/ is walked before web/


def test_delete_removes_folders_but_never_follows_links(tmp_path):
    tree(tmp_path)
    outside = tmp_path.parent / (tmp_path.name + "_outside")
    put(outside / "precious.txt", 5)
    link_folder(outside, tmp_path / "proj_py" / "__pycache__" / "link")
    r = run(tmp_path, delete=True)
    assert dict(r.items)["Deleted"] == "6" and dict(r.items)["Could not delete"] == "0"
    assert r.items[0] == ("Space freed", "1.1 KB")
    assert not (tmp_path / "net" / "bin").exists() and not (tmp_path / "proj_py" / "__pycache__").exists()
    assert (outside / "precious.txt").read_bytes() == b"xxxxx"   # the link was removed, not what it pointed to
    assert (tmp_path / "docs" / "build" / "report.docx").exists() and (tmp_path / "web" / "dist").exists()
    assert (tmp_path / "proj_py" / "setup.py").exists()
    assert all(row[5] in ("Deleted", "Kept") for row in r.rows)


def test_remove_tree_reports_a_missing_folder(tmp_path):
    assert core.remove_tree(str(tmp_path / "gone"))  # a problem is reported, nothing crashes
    put(tmp_path / "t" / "a" / "b" / "c.txt", 1)
    assert core.remove_tree(str(tmp_path / "t")) == [] and not (tmp_path / "t").exists()
    assert core.tree_size(str(tmp_path)) == (0, 0)


def test_bad_input_refused_with_friendly_message(tmp_path):
    with pytest.raises(InputError, match="not a folder name"):
        run(tmp_path, extra="..\\Windows")
    with pytest.raises(InputError, match="too risky"):
        run(tmp_path, extra="src")
    with pytest.raises(InputError, match="Choose which kinds"):
        run(tmp_path, kind="Everything")
    with pytest.raises(InputError, match="Folder not found"):
        run(tmp_path / "nope")
    assert "No build or cache folders" in run(tmp_path).note
    assert "Permanently delete" in app.confirm({"delete": True})


def test_read_only_files_inside_go_and_symlink_tags_count_as_links(tmp_path):
    import stat
    from types import SimpleNamespace
    put(tmp_path / "p" / "pyproject.toml")
    ro = tmp_path / "p" / "dist" / "pkg-1.0.whl"
    put(ro, 40)
    os.chmod(ro, stat.S_IREAD)
    put(tmp_path / "p" / "dist" / "sub" / "x.tar.gz", 60)
    r = run(tmp_path, delete=True)
    assert r.rows == [["Python", os.path.join("p", "dist"), "100 B", "2", "next to pyproject.toml", "Deleted"]]
    assert not (tmp_path / "p" / "dist").exists() and (tmp_path / "p" / "pyproject.toml").exists()
    sym = SimpleNamespace(st_mode=stat.S_IFREG, st_reparse_tag=0xA000000C, st_file_attributes=0x400)
    jun = SimpleNamespace(st_mode=stat.S_IFDIR, st_reparse_tag=0xA0000003, st_file_attributes=0x410)
    plain = SimpleNamespace(st_mode=stat.S_IFDIR, st_reparse_tag=0, st_file_attributes=0x10)
    assert core.is_link("s", sym) and core.is_link("j", jun) and not core.is_link("d", plain)
