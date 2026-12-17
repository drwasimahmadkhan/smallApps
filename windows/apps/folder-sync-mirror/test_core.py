import os
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

T = 1_700_000_000
NOW = datetime(2026, 12, 16, 10, 30, 0)


def put(p: Path, data: bytes, t: float = T):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    os.utime(p, (t, t))


def setup(tmp_path):
    src, bak = tmp_path / "src", tmp_path / "bak"
    put(src / "a.txt", b"aaa")                     # new
    put(src / "b.txt", b"bbbb")                    # changed size
    put(bak / "b.txt", b"bb")
    put(src / "c.txt", b"same")                    # same
    put(bak / "c.txt", b"same")
    put(src / "d.txt", b"dddd", T + 3600)          # saved an hour later
    put(bak / "d.txt", b"dddd")
    put(src / "sub" / "e.txt", b"eeeee")           # new, in a new folder
    (src / "emptydir").mkdir()
    put(src / "Thumbs.db", b"skip")
    put(bak / "old.txt", b"zzz")                   # only in the backup
    put(bak / "gone" / "f.txt", b"f")
    put(bak / "Thumbs.db", b"keep")
    return src, bak


def base(src, bak, **kw):
    return {"source": str(src), "backup": str(bak), "compare": core.COMPARE[0], "extras": core.EXTRAS[1],
            "skip": "Thumbs.db", "action": "Preview", **kw}


def test_preview_counts_by_hand(tmp_path):
    src, bak = setup(tmp_path)
    r = app.compute(base(src, bak), now=NOW)
    items = dict(r.items)
    assert items["New files"] == "2" and items["Changed files"] == "2"
    assert items["Only in the backup"] == "2 file(s), 1 folder(s)"
    assert items["Already the same"] == "1"
    assert items["To copy"] == "16 B"                         # a 3 + e 5 + b 4 + d 4
    got = {row[1].replace("\\", "/"): (row[0], row[2]) for row in r.rows}
    assert got["b.txt"] == ("Update", "size 2 -> 4 bytes; will update")
    assert got["d.txt"] == ("Update", "date differs; will update")
    assert got["old.txt"][1] == "not in the source; will move to _removed by mirror"
    assert got["emptydir"][0] == "Create folder"
    assert (bak / "b.txt").read_bytes() == b"bb"                # preview changed nothing


def test_mirror_moves_extras_and_is_idempotent(tmp_path):
    src, bak = setup(tmp_path)
    r = app.compute(base(src, bak, action="Mirror now"), now=NOW)
    assert dict(r.items)["Failed"] == "0" and "now mirrors" in r.note
    assert (bak / "b.txt").read_bytes() == b"bbbb" and (bak / "sub" / "e.txt").read_bytes() == b"eeeee"
    assert (bak / "d.txt").stat().st_mtime == pytest.approx(T + 3600)
    assert (bak / "emptydir").is_dir() and not (bak / "old.txt").exists() and not (bak / "gone").exists()
    trash = bak / core.REMOVED / "2026-12-16 103000"
    assert (trash / "old.txt").read_bytes() == b"zzz" and (trash / "gone" / "f.txt").exists()
    assert (bak / "Thumbs.db").read_bytes() == b"keep"          # skipped names are left alone
    assert not list(bak.rglob("*.mirror-part"))
    r = app.compute(base(src, bak), now=NOW)
    assert r.rows == [] and dict(r.items)["Already the same"] == "5"   # the _removed folder is not an extra


def test_keep_delete_and_content_compare(tmp_path):
    src, bak = setup(tmp_path)
    app.compute(base(src, bak, extras=core.EXTRAS[0], action="Mirror now"), now=NOW)
    assert (bak / "old.txt").exists() and (bak / "gone" / "f.txt").exists()
    app.compute(base(src, bak, extras=core.EXTRAS[2], action="Mirror now"), now=NOW)
    assert not (bak / "old.txt").exists() and not (bak / "gone").exists() and not (bak / core.REMOVED).exists()
    put(bak / "c.txt", b"sAme")                                 # same size and date, one byte differs
    assert dict(app.compute(base(src, bak)).items)["Changed files"] == "0"
    r = app.compute(base(src, bak, compare=core.COMPARE[1], action="Mirror now"), now=NOW)
    assert dict(r.items)["Changed files"] == "1" and (bak / "c.txt").read_bytes() == b"same"


def test_conflicts_and_links_left_alone(tmp_path):
    src, bak = tmp_path / "src", tmp_path / "bak"
    put(src / "report", b"file in source")
    put(bak / "report" / "inside.txt", b"folder in backup")
    put(src / "x" / "y.txt", b"y")
    put(bak / "x", b"a file where the source has a folder")
    outside = tmp_path / "outside"
    put(outside / "secret.txt", b"s")
    try:
        (src / "link").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pass
    r = app.compute(base(src, bak, extras=core.EXTRAS[0], action="Mirror now"), now=NOW)
    kinds = {row[1].replace("\\", "/"): row[0] for row in r.rows}
    assert kinds["report"] == "Conflict" and kinds["x"] == "Conflict" and kinds["x/y.txt"] == "Conflict"
    assert (bak / "x").read_bytes() == b"a file where the source has a folder"
    assert not (bak / "link").exists()


def test_unreadable_source_folder_never_empties_its_backup(tmp_path, monkeypatch):
    src, bak = tmp_path / "src", tmp_path / "bak"
    put(src / "ok.txt", b"1")
    put(src / "locked" / "x.txt", b"x")
    put(bak / "locked" / "x.txt", b"x")
    put(bak / "locked" / "y.txt", b"y")
    real = os.scandir

    def scandir(path):
        if os.path.basename(str(path)) == "locked" and "src" in str(path):
            raise PermissionError(13, "Access is denied")      # e.g. a folder the user has no right to read
        return real(path)

    monkeypatch.setattr(core.os, "scandir", scandir)
    r = app.compute(base(src, bak, extras=core.EXTRAS[2], action="Mirror now"), now=NOW)
    assert (bak / "locked" / "x.txt").exists() and (bak / "locked" / "y.txt").exists()
    assert dict(r.items)["Only in the backup"] == "0 file(s), 0 folder(s)"
    assert "1 item(s) could not be read" in r.note and (bak / "ok.txt").exists()


def test_bad_inputs_are_refused(tmp_path):
    src, bak = setup(tmp_path)
    with pytest.raises(InputError, match="separate folders"):
        app.compute(base(src, src / "backup", extras=core.EXTRAS[0]))
    with pytest.raises(InputError, match="top of a drive"):
        app.compute(base(src, Path(tmp_path.anchor)))
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(InputError, match="would empty the backup"):
        app.compute(base(empty, bak, action="Mirror now"))
    assert (bak / "old.txt").exists()
    with pytest.raises(InputError, match="plugged in"):
        app.compute(base(src, tmp_path / "no-drive" / "bak"))
    with pytest.raises(InputError, match="Choose the backup"):
        app.compute(base(src, ""))
    with pytest.raises(InputError, match="contains a folder"):
        app.compute(base(src, bak, skip="sub\\*.txt"))
    with pytest.raises(InputError, match="only in the backup"):
        app.compute(base(src, bak, extras="Shred"))


def test_link_in_the_backup_is_never_written_through(tmp_path):
    src, bak = tmp_path / "src", tmp_path / "bak"
    put(src / "photos" / "p.jpg", b"new photo")
    put(src / "note.txt", b"note")
    elsewhere = tmp_path / "elsewhere"
    put(elsewhere / "keep.txt", b"k")
    put(elsewhere / "real-note.txt", b"theirs")
    bak.mkdir()
    try:
        (bak / "photos").symlink_to(elsewhere, target_is_directory=True)   # like a junction on Windows
        (bak / "note.txt").symlink_to(elsewhere / "real-note.txt")
    except (OSError, NotImplementedError):
        pytest.skip("this system does not allow symbolic links")
    r = app.compute(base(src, bak, extras=core.EXTRAS[2], action="Mirror now"), now=NOW)
    kinds = {row[1].replace("\\", "/"): (row[0], row[2]) for row in r.rows}
    assert kinds["photos/p.jpg"][0] == "Conflict" and "link or junction" in kinds["photos/p.jpg"][1]
    assert kinds["note.txt"][0] == "Conflict"
    assert sorted(p.name for p in elsewhere.iterdir()) == ["keep.txt", "real-note.txt"]   # nothing written there
    assert (elsewhere / "real-note.txt").read_bytes() == b"theirs" and (bak / "note.txt").is_symlink()
    assert "2 link(s) or junction(s)" in r.note


def test_names_differing_only_in_case_are_left_alone(tmp_path):
    src, bak = tmp_path / "src", tmp_path / "bak"
    put(src / "Report.txt", b"upper")
    put(src / "report.txt", b"lower")
    if len(list(src.iterdir())) < 2:
        pytest.skip("this folder does not keep names that differ only in case")
    put(src / "other.txt", b"o")
    r = app.compute(base(src, bak, action="Mirror now"), now=NOW)
    rows = {row[1]: (row[0], row[2]) for row in r.rows}
    assert rows["Report.txt | report.txt"][0] == "Conflict"
    assert dict(r.items)["New files"] == "1" and sorted(p.name for p in bak.iterdir()) == ["other.txt"]
