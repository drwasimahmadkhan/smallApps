import os
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

T = 1_700_000_000


def put(p: Path, size: int, t: float = T, fill: bytes = b"x"):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(fill * size)
    os.utime(p, (t, t))


def tree(tmp_path):
    src = tmp_path / "src"
    put(src / "a.pdf", 100)
    put(src / "b.docx", 200)
    put(src / "c.txt", 50)
    put(src / "~$b.docx", 10)                 # Office lock file: excluded
    put(src / "sub" / "d.pdf", 300)
    put(src / "sub" / "deeper" / "a.pdf", 400, fill=b"y")
    return src, tmp_path / "out"


def base(src, out, **kw):
    return {"source": str(src), "patterns": "*.pdf; *.DOCX", "exclude": "~$*", "target": str(out),
            "recursive": True, "keep_structure": True, "exists": "Skip", "action": "Preview", **kw}


def test_preview_then_copy_keeps_structure_and_dates(tmp_path):
    src, out = tree(tmp_path)
    r = app.compute(base(src, out))
    assert not out.exists()                                  # preview copies nothing
    assert [row[0].replace("\\", "/") for row in r.rows] == ["a.pdf", "b.docx", "sub/d.pdf", "sub/deeper/a.pdf"]
    # 100 + 200 + 300 + 400 = 1000 bytes
    assert dict(r.items) == {"Will copy": "4", "Size": "1000 B", "Skipped": "0", "Failed": "0",
                             "Matching files": "4"}
    r = app.compute(base(src, out, action="Copy files"))
    assert dict(r.items)["Copied"] == "4"
    assert (out / "sub" / "deeper" / "a.pdf").read_bytes() == b"y" * 400
    assert (out / "b.docx").stat().st_mtime == pytest.approx(T)
    assert not (out / "c.txt").exists() and not (out / "~$b.docx").exists()
    assert not list(out.rglob("*.copying"))


def test_flat_copy_name_clashes(tmp_path):
    src, out = tree(tmp_path)
    r = app.compute(base(src, out, keep_structure=False, exists="Keep both (add a number)", action="Copy files"))
    assert sorted(p.name for p in out.iterdir()) == ["a (2).pdf", "a.pdf", "b.docx", "d.pdf"]
    assert (out / "a (2).pdf").read_bytes() == b"y" * 400
    out2 = tmp_path / "out2"
    r = app.compute(base(src, out2, keep_structure=False, action="Copy files"))
    assert r.rows[3][3] == "skipped: same name as a.pdf"
    assert dict(r.items)["Copied"] == "3"


def test_existing_files_rules(tmp_path):
    src, out = tree(tmp_path)
    app.compute(base(src, out, action="Copy files"))
    r = app.compute(base(src, out, action="Copy files"))
    assert dict(r.items)["Skipped"] == "4" and dict(r.items)["Copied"] == "0"
    put(src / "a.pdf", 150, T + 3600)                       # edited an hour later
    put(src / "b.docx", 200, T + 1)                         # within the 2-second slack: not newer
    r = app.compute(base(src, out, exists="Replace if the source is newer", action="Copy files"))
    assert [row[3] for row in r.rows][:2] == ["replaced", "skipped: the target copy is as new or newer"]
    assert (out / "a.pdf").stat().st_size == 150
    r = app.compute(base(src, out, exists="Keep both (add a number)", action="Copy files"))
    assert (out / "sub" / "d (2).pdf").exists() and dict(r.items)["Copied"] == "4"


def test_target_inside_source_is_not_copied_again(tmp_path):
    src, _ = tree(tmp_path)
    out = src / "backup"
    app.compute(base(src, out, action="Copy files"))
    r = app.compute(base(src, out, action="Copy files"))
    assert dict(r.items)["Matching files"] == "4"            # backup/*.pdf is not searched
    assert "left out of the search" in r.note
    assert not (out / "backup").exists()


def test_links_not_followed(tmp_path):
    src, out = tree(tmp_path)
    outside = tmp_path / "outside"
    put(outside / "secret.pdf", 5)
    try:
        (src / "link").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("this system does not allow symbolic links")
    r = app.compute(base(src, out))
    assert "link/secret.pdf" not in [row[0].replace("\\", "/") for row in r.rows]
    assert "1 link(s) or junction(s) were not followed" in r.note


def test_bad_inputs_are_refused(tmp_path):
    src, out = tree(tmp_path)
    with pytest.raises(InputError, match="same as|is the source"):
        app.compute(base(src, src))
    with pytest.raises(InputError, match="contains a folder"):
        app.compute(base(src, out, patterns="sub/*.pdf"))
    with pytest.raises(InputError, match="No files match"):
        app.compute(base(src, out, patterns="*.mp4"))
    with pytest.raises(InputError, match="Choose the target"):
        app.compute(base(src, " "))
    with pytest.raises(InputError, match="is a file"):
        app.compute(base(src, src / "a.pdf"))
    with pytest.raises(InputError, match="Folder not found"):
        app.compute(base(tmp_path / "nope", out))
    with pytest.raises(InputError, match="already in the target"):
        app.compute(base(src, out, exists="Overwrite all"))


def test_file_that_appears_meanwhile_is_never_overwritten(tmp_path):
    src, out = tree(tmp_path)
    found, stats = core.find(src, ["*.pdf"], [], False, None)
    entries = core.plan(found, out, True, "Skip")
    assert [e["status"] for e in entries] == ["will copy"]
    put(out / "a.pdf", 7, fill=b"z")                         # someone saves a.pdf in the target now
    core.copy_all(entries)
    assert entries[0]["status"] == "skipped: appeared in the target meanwhile"
    assert (out / "a.pdf").read_bytes() == b"z" * 7          # their file is untouched
    assert not list(out.glob("*.copying"))


def test_read_only_source_copies_cleanly(tmp_path):
    import stat as st_
    src, out = tree(tmp_path)
    ro = src / "a.pdf"
    os.chmod(ro, st_.S_IREAD)
    try:
        r = app.compute(base(src, out, patterns="a.pdf", recursive=False, action="Copy files"))
        assert dict(r.items)["Copied"] == "1"
        assert (out / "a.pdf").read_bytes() == b"x" * 100
        assert not (out / "a.pdf").stat().st_mode & st_.S_IWUSR       # stays read-only like the source
        assert [p.name for p in out.iterdir()] == ["a.pdf"]            # no .copying file left behind
    finally:
        os.chmod(ro, st_.S_IREAD | st_.S_IWRITE)
        if (out / "a.pdf").exists():
            os.chmod(out / "a.pdf", st_.S_IREAD | st_.S_IWRITE)
