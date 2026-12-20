import csv
import os
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
ONE_PASS, THREE = core.METHOD_NAMES[0], core.METHOD_NAMES[1]


def run(folder, env=None, **kw):
    v = {"action": core.DRY, "folder": str(folder), "subfolders": True, "types": "", "method": ONE_PASS,
         "count": "", "remove_folders": True, "report": ""}
    v.update(kw)
    return app.compute(v, env=env or {})


def make_tree(root: Path) -> Path:
    d = root / "Old client files"
    (d / "2025" / "invoices").mkdir(parents=True)
    (d / "notes.txt").write_bytes(b"n" * 1024)
    (d / "2025" / "ledger.xlsx").write_bytes(b"x" * 3072)
    (d / "2025" / "invoices" / "inv-001.pdf").write_bytes(b"p" * 2048)
    (d / "=cmd.pdf").write_bytes(b"q" * 10)
    return d


def test_type_filter_and_pass_plans():
    assert core.type_filter("pdf, *.DOCX .jpg;txt") == {".pdf", ".docx", ".jpg", ".txt"}
    assert core.type_filter("  ") == set()
    with pytest.raises(InputError, match="not a file type"):
        core.type_filter("pdf, a/b")
    assert core.plan_for(ONE_PASS) == ["random"]
    assert core.plan_for(THREE) == ["zeros", "0xFF", "random"]
    assert core.plan_for(core.METHOD_NAMES[2]) == ["zeros", "0xFF", "zeros", "0xFF", "zeros", "0xFF", "random"]


def test_dry_run_changes_nothing_and_writes_a_safe_report(tmp_path):
    d = make_tree(tmp_path)
    r = run(d, method=THREE, report=str(tmp_path / "report"))
    items = dict(r.items)
    assert items["Files that would be shredded"] == "4 of 4"
    # 1024 + 3072 + 2048 + 10 = 6154 bytes = 6.0 KB, three passes = 18462 bytes = 18.0 KB
    assert items["Data to overwrite"] == "6.0 KB × 3 passes = 18.0 KB"
    assert [row[0] for row in r.rows] == ["=cmd.pdf", "notes.txt", "2025/ledger.xlsx", "2025/invoices/inv-001.pdf"]
    assert (d / "2025" / "invoices" / "inv-001.pdf").read_bytes() == b"p" * 2048
    with open(tmp_path / "report.csv", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == app.REPORT_HEADER and rows[1][0] == "'=cmd.pdf" and rows[1][2] == "would be shredded"
    r = run(d, types="pdf", subfolders=False)
    assert [row[0] for row in r.rows] == ["=cmd.pdf"]
    # top level only: subfolders (even empty ones) are left as they are
    (d / "empty sub").mkdir()
    r = run(d, action=core.SHRED, types="pdf", subfolders=False, count="1")
    assert dict(r.items)["Files shredded"] == "1 of 1" and dict(r.items)["Empty folders removed"] == "0"
    assert (d / "empty sub").is_dir() and (d / "notes.txt").exists() and not (d / "=cmd.pdf").exists()


def test_shred_needs_the_right_count_then_destroys_only_that_folder(tmp_path):
    d = make_tree(tmp_path)
    keep = tmp_path / "keep.txt"
    keep.write_bytes(b"keep")
    with pytest.raises(InputError, match="Run the dry run first"):
        run(d, action=core.SHRED)
    with pytest.raises(InputError, match="now has 4 matching files, not 3"):
        run(d, action=core.SHRED, count="3")
    with pytest.raises(InputError, match="now has 4"):
        app.confirm({"action": core.SHRED, "folder": str(d), "method": ONE_PASS, "count": "5"}, env={})
    q = app.confirm({"action": core.SHRED, "folder": str(d), "subfolders": True, "method": THREE, "count": "4"}, env={})
    assert "4 file(s), 6.0 KB, overwritten 3 time(s)" in q and "2025/invoices/inv-001.pdf  (2.0 KB)" in q
    assert (d / "notes.txt").exists()  # asking changed nothing
    r = run(d, action=core.SHRED, count="4", method=THREE)
    items = dict(r.items)
    assert items["Files shredded"] == "4 of 4" and items["Read-back check"] == "every shredded file matched"
    assert items["Empty folders removed"] == "3"  # invoices, 2025 and the folder itself
    assert not d.exists() and keep.read_bytes() == b"keep"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["keep.txt"]


def test_unsafe_folders_and_inputs_are_refused(tmp_path):
    with pytest.raises(InputError, match="whole drive"):
        run(Path(tmp_path.anchor))
    win = tmp_path / "Windows"
    (win / "Temp").mkdir(parents=True)
    (win / "Temp" / "a.log").write_bytes(b"a")
    with pytest.raises(InputError, match="Windows, program or app-data"):
        run(win / "Temp", env={"SystemRoot": str(win)})
    with pytest.raises(InputError, match="Windows, program or app-data"):
        run(tmp_path, env={"SystemRoot": str(win)})  # a folder that holds the Windows folder
    with pytest.raises(InputError, match="whole user folder"):
        run(tmp_path, env={"USERPROFILE": str(tmp_path)})
    (tmp_path / "empty").mkdir()
    with pytest.raises(InputError, match="No files found"):
        run(tmp_path / "empty")
    with pytest.raises(InputError, match="outside the folder"):
        run(win / "Temp", report=str(win / "Temp" / "r.csv"))
    with pytest.raises(InputError, match="Enter a valid number"):
        run(win / "Temp", action=core.SHRED, count="all")
    assert (win / "Temp" / "a.log").read_bytes() == b"a"


def test_the_read_back_catches_a_last_pass_that_did_not_stick(tmp_path, monkeypatch):
    f = tmp_path / "secret.bin"
    f.write_bytes(b"S" * 5000)
    calls = []
    real = os.fsync

    def meddle(fd):
        real(fd)
        calls.append(f.read_bytes())
        if len(calls) == 3:  # after the third (last) pass, something else writes over it
            with open(f, "r+b") as g:
                g.write(b"S" * 10)

    monkeypatch.setattr(core.os, "fsync", meddle)
    size, ok = core.overwrite_and_check(f, ["zeros", "0xFF", "random"], chunk=999)
    assert size == 5000 and ok is False
    assert calls[0] == bytes(5000) and calls[1] == b"\xff" * 5000 and calls[2][:1000].count(b"S") < 200
    monkeypatch.undo()
    f.write_bytes(b"S" * 5000)
    assert core.overwrite_and_check(f, ["random"]) == (5000, True) and f.read_bytes() == b""


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="needs links")
def test_links_are_never_followed(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "family photos.jpg").write_bytes(b"precious")
    d = tmp_path / "junk"
    d.mkdir()
    (d / "a.tmp").write_bytes(b"a")
    try:
        os.symlink(outside, d / "photos link", target_is_directory=True)
        os.symlink(outside / "family photos.jpg", d / "photo.jpg")
    except OSError:
        pytest.skip("cannot make links here")
    other = outside / "same file, second name.txt"
    os.link(d / "a.tmp", other)
    r = run(d, action=core.SHRED, count="1")
    assert dict(r.items)["Files shredded"] == "0 of 1" and "2 link(s)" in r.note
    assert r.rows[0][2] == "skipped: has other names (hard links) that would be wiped too"
    assert other.read_bytes() == b"a"
    other.unlink()
    r = run(d, action=core.SHRED, count="1")
    assert dict(r.items)["Files shredded"] == "1 of 1"
    assert (outside / "family photos.jpg").read_bytes() == b"precious"
    with pytest.raises(InputError, match="link or junction"):
        run(d / "photos link")
