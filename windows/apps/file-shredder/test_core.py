import os
import stat
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def run(files, passes="1", wipe=True, env=None):
    return app.compute({"files": files, "passes": passes, "wipe_name": wipe}, env=env or {})


def test_pass_plans():
    assert core.pass_plan("1") == ["random"]
    assert core.pass_plan("3") == ["zeros", "0xFF", "random"]          # the classic three passes
    assert core.pass_plan(" 4 ") == ["zeros", "0xFF", "zeros", "random"]
    for bad in ("0", "8", "two", "1.5", ""):
        with pytest.raises(InputError):
            core.pass_plan(bad)


def test_every_pass_reaches_the_disk(tmp_path, monkeypatch):
    f = tmp_path / "cnic scan.jpg"
    secret = b"SECRET-35202-1234567-1 " * 300  # 6,900 bytes
    f.write_bytes(secret)
    seen = []
    real_fsync = os.fsync

    def snapshot(fd):
        real_fsync(fd)
        seen.append(f.read_bytes())

    monkeypatch.setattr(core.os, "fsync", snapshot)
    assert core.overwrite(f, ["zeros", "0xFF", "random"], chunk=1000) == 6900
    assert seen[0] == bytes(6900)
    assert seen[1] == b"\xff" * 6900
    assert len(seen[2]) == 6900 and seen[2] != secret and b"SECRET" not in seen[2]
    assert seen[3] == b"" and f.read_bytes() == b""  # cut to 0 bytes after the last pass


def test_shred_picked_files_and_nothing_else(tmp_path):
    a, b, keep = tmp_path / "salary slip.pdf", tmp_path / "bank statement.csv", tmp_path / "keep.txt"
    a.write_bytes(b"a" * 2048)
    b.write_bytes(b"b" * 10)
    keep.write_bytes(b"keep me")
    q = app.confirm({"files": f"{a};{b}", "passes": "3"}, env={})
    assert "these 2 file(s)" in q and "overwritten 3 time(s)" in q
    assert f"{a}  (2.0 KB)" in q and f"{b}  (10 B)" in q
    r = run(f"{a}\n{b}", passes="3")
    items = dict(r.items)
    assert items["Files shredded"] == "2 of 2" and items["Data overwritten"] == "2.0 KB"
    assert items["Passes"] == "3: zeros, then 0xFF, then random"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["keep.txt"]  # no renamed leftovers
    assert keep.read_bytes() == b"keep me"
    assert all(row[2] == "shredded (3 passes)" for row in r.rows)


def test_bad_choices_are_refused(tmp_path):
    with pytest.raises(InputError, match="Choose the files"):
        run("  ")
    with pytest.raises(InputError, match="not found"):
        run(str(tmp_path / "missing.docx"))
    with pytest.raises(InputError, match="is a folder"):
        run(str(tmp_path))
    win = tmp_path / "Windows" / "System32"
    win.mkdir(parents=True)
    (win / "drivers.sys").write_bytes(b"x")
    with pytest.raises(InputError, match="Windows or program folder"):
        run(str(win / "drivers.sys"), env={"SystemRoot": str(tmp_path / "Windows")})
    many = ";".join(str(tmp_path / f"{i}.txt") for i in range(core.MAX_FILES + 1))
    with pytest.raises(InputError, match="at most 100"):
        run(many)
    (tmp_path / "x.txt").write_bytes(b"x")
    with pytest.raises(InputError, match="passes"):
        run(str(tmp_path / "x.txt"), passes="100")
    assert (tmp_path / "x.txt").read_bytes() == b"x"


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="needs links")
def test_links_hard_links_and_read_only_files_are_left_alone(tmp_path):
    target = tmp_path / "real.txt"
    target.write_bytes(b"real data")
    try:
        os.symlink(target, tmp_path / "shortcut.txt")
        os.link(target, tmp_path / "second name.txt")
    except OSError:
        pytest.skip("cannot make links here")
    with pytest.raises(InputError, match="link"):
        run(str(tmp_path / "shortcut.txt"))
    r = run(str(target))
    assert r.rows[0][2].startswith("skipped: the file has other names")
    ro = tmp_path / "read only.txt"
    ro.write_bytes(b"ro")
    os.chmod(ro, stat.S_IREAD)
    try:
        r = run(str(ro))
        assert r.rows[0][2].startswith("skipped: the file is read-only")
        assert ro.read_bytes() == b"ro"
    finally:
        if ro.exists():
            os.chmod(ro, stat.S_IREAD | stat.S_IWRITE)
    assert target.read_bytes() == b"real data" and dict(r.items)["Not shredded"] == "1"


def test_cloud_folder_warning(tmp_path):
    d = tmp_path / "OneDrive" / "Documents"
    d.mkdir(parents=True)
    (d / "cv.docx").write_bytes(b"cv")
    q = app.confirm({"files": str(d / "cv.docx"), "passes": "1"}, env={})
    assert "cloud-synced" in q
    r = run(str(d / "cv.docx"))
    assert "delete them on the website too" in r.note and not (d / "cv.docx").exists()
