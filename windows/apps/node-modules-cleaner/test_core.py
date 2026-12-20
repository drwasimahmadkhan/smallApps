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

NOW = 1_700_000_000.0  # fixed clock: 14 Nov 2023
DAY = 86400


def put(path: Path, size: int = 0, age_days: float | None = None):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    if age_days is not None:
        os.utime(path, (NOW - age_days * DAY, NOW - age_days * DAY))


def projects(tmp):
    put(tmp / "old-shop" / "package.json", age_days=100)
    tmp.joinpath("old-shop", "package.json").write_text('{"name": "dukaan"}')
    os.utime(tmp / "old-shop" / "package.json", (NOW - 100 * DAY, NOW - 100 * DAY))
    put(tmp / "old-shop" / "src" / "index.js", 10, age_days=90)          # newest own file: 90 days ago
    put(tmp / "old-shop" / "node_modules" / "react" / "index.js", 3000, age_days=1)  # npm's dates do not count
    put(tmp / "old-shop" / "node_modules" / "a" / "node_modules" / "b.js", 1000)    # nested: part of the same folder
    put(tmp / "new-app" / "package.json", age_days=2)
    put(tmp / "new-app" / "node_modules" / "x.js", 500)
    put(tmp / "tools" / "node_modules" / "cli.js", 200)                 # no package.json: like the global npm folder
    os.utime(tmp / "tools" / "node_modules", (NOW - 400 * DAY, NOW - 400 * DAY))
    return tmp


def run(folder, **kw):
    v = {"folder": str(folder), "days": "30", "min_mb": "0", "delete": False}
    v.update(kw)
    return app.compute(v, now=NOW)


def test_lists_old_projects_by_size_with_age(tmp_path):
    r = run(projects(tmp_path))
    # old-shop: 3000 + 1000 bytes, unused 90 days; new-app (2 days) is left out; tools listed but kept
    assert [row[0] for row in r.rows] == ["dukaan", "tools"]
    assert r.rows[0][2:4] == ["3.9 KB", "2"] and r.rows[0][5] == "90 days"
    assert r.rows[1][6].startswith("Kept: no package.json")
    assert r.items[0] == ("Space you can free", "3.9 KB")     # 4000 / 1024 = 3.9; the kept folder is not counted
    assert "1 node_modules folder(s) were left out" in r.note
    assert [row[0] for row in run(tmp_path, days="0").rows] == ["dukaan", "new-app", "tools"]


def test_size_limit(tmp_path):
    projects(tmp_path)
    r = run(tmp_path, days="0", min_mb="0.002")   # 0.002 MB = 2097 bytes: only old-shop (4000) is big enough
    assert [row[0] for row in r.rows] == ["dukaan"]


def test_delete_only_with_package_json_and_not_through_links(tmp_path):
    projects(tmp_path)
    outside = tmp_path.parent / (tmp_path.name + "_global")
    put(outside / "keep.js", 4)
    link_folder(outside, tmp_path / "old-shop" / "node_modules" / "linked")
    r = run(tmp_path, delete=True)
    assert dict(r.items)["Deleted"] == "1" and r.items[0] == ("Space freed", "3.9 KB")
    assert not (tmp_path / "old-shop" / "node_modules").exists()
    assert (tmp_path / "old-shop" / "src" / "index.js").exists()
    assert (tmp_path / "tools" / "node_modules" / "cli.js").exists()      # never deleted
    assert (tmp_path / "new-app" / "node_modules" / "x.js").exists()      # too recent
    assert (outside / "keep.js").exists()                                 # a linked package is unlinked only


def test_bad_input_refused_with_friendly_message(tmp_path):
    with pytest.raises(InputError, match="whole number"):
        run(tmp_path, days="2.5")
    with pytest.raises(InputError, match="at least 0"):
        run(tmp_path, min_mb="-1")
    with pytest.raises(InputError, match="valid number"):
        run(tmp_path, days="month")
    with pytest.raises(InputError, match="Folder not found"):
        run(tmp_path / "none")
    assert "No node_modules folders found" in run(tmp_path).note
    assert "npm install" in app.confirm({"delete": True})


def test_day_boundary_read_only_files_and_link_tags(tmp_path):
    import stat
    from types import SimpleNamespace
    put(tmp_path / "p" / "package.json", age_days=30)                 # exactly 30 days: counts as unused 30 days
    ro = tmp_path / "p" / "node_modules" / "esbuild" / "bin" / "esbuild.exe"
    put(ro, 2048)
    os.chmod(ro, stat.S_IREAD)                                          # npm leaves read-only files like this
    r = run(tmp_path, days="30")
    assert [row[5] for row in r.rows] == ["30 days"] and r.rows[0][2] == "2.0 KB"
    assert run(tmp_path, days="31").rows == []                          # 30 < 31: left out
    r = run(tmp_path, days="30", delete=True)
    assert dict(r.items)["Deleted"] == "1" and not (tmp_path / "p" / "node_modules").exists()
    assert (tmp_path / "p" / "package.json").exists()
    jun = SimpleNamespace(st_mode=stat.S_IFDIR, st_reparse_tag=0xA0000003, st_file_attributes=0x410)
    sym = SimpleNamespace(st_mode=stat.S_IFDIR, st_reparse_tag=0xA000000C, st_file_attributes=0x410)
    assert core.is_link("j", jun) and core.is_link("s", sym)
    with pytest.raises(InputError, match="at most"):
        run(tmp_path, days="99999")
