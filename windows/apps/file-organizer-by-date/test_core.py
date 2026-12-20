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
import os
from datetime import datetime


def touch(p, y, m, d):
    p.write_text(p.name)
    t = datetime(y, m, d, 12).timestamp()
    os.utime(p, (t, t))


def test_layouts():
    dt = datetime(2024, 3, 9)
    assert core.folder_for(dt, "Year / Month") == "2024/03-March"
    assert core.folder_for(dt, "Year-Month (one level)") == "2024-03"
    assert core.folder_for(dt, "Year") == "2024"


def test_move_by_modified_date(tmp_path):
    touch(tmp_path / "a.txt", 2023, 1, 5)
    touch(tmp_path / "b.txt", 2024, 12, 31)
    r = app.compute({"folder": str(tmp_path), "dest": "", "layout": "Year / Month", "exif": True,
                     "recursive": False, "copy": False, "apply": True})
    assert r.items[0] == ("Files moved", "2")
    assert (tmp_path / "2023" / "01-January" / "a.txt").exists()
    assert (tmp_path / "2024" / "12-December" / "b.txt").exists()


def test_exif_date_wins(tmp_path):
    PIL = pytest.importorskip("PIL.Image")
    img = PIL.new("RGB", (4, 4))
    exif = PIL.Exif()
    exif[306] = "2019:07:04 10:00:00"
    p = tmp_path / "photo.jpg"
    img.save(p, exif=exif)
    t = datetime(2021, 2, 3, 12).timestamp()
    os.utime(p, (t, t))
    assert core.file_date(p) == datetime(2019, 7, 4, 10, 0, 0)
    assert core.file_date(p, use_exif=False) == datetime(2021, 2, 3, 12)


def test_copy_keeps_original(tmp_path):
    touch(tmp_path / "a.txt", 2022, 6, 1)
    dest = tmp_path / "out"
    app.compute({"folder": str(tmp_path), "dest": str(dest), "layout": "Year", "exif": False,
                 "recursive": False, "copy": True, "apply": True})
    assert (tmp_path / "a.txt").exists() and (dest / "2022" / "a.txt").exists()


BASE = {"dest": "", "layout": "Year-Month (one level)", "exif": True, "recursive": False, "copy": False}


def test_preview_lists_dates_and_range(tmp_path):
    touch(tmp_path / "a.txt", 2020, 2, 29)
    touch(tmp_path / "b.txt", 2020, 3, 1)
    touch(tmp_path / "c.txt", 2021, 3, 31)
    (tmp_path / "movie.mp4.crdownload").write_text("partial")
    r = app.compute({**BASE, "folder": str(tmp_path), "apply": False})
    assert r.items == [("Files found", "3"), ("Folders to create", "3"), ("Dates from photo 'date taken'", "0"),
                       ("Date range", "2020-02-29 to 2021-03-31")]
    assert [row[3] for row in r.rows] == ["2020-02", "2020-03", "2021-03"]
    assert (tmp_path / "a.txt").exists()


def test_recursive_rerun_and_name_clash(tmp_path):
    (tmp_path / "sub").mkdir()
    touch(tmp_path / "a.txt", 2022, 5, 1)
    touch(tmp_path / "sub" / "a.txt", 2022, 5, 2)
    v = {**BASE, "folder": str(tmp_path), "recursive": True, "apply": True}
    r = app.compute(v)
    assert r.items[0] == ("Files moved", "2")
    assert sorted(p.name for p in (tmp_path / "2022-05").iterdir()) == ["a (2).txt", "a.txt"]
    r = app.compute(v)  # running again moves nothing: files are already in place
    assert r.items[0] == ("Files moved", "0")


def test_bad_inputs(tmp_path):
    with pytest.raises(InputError, match="Choose a folder"):
        app.compute({**BASE, "folder": "", "apply": False})
    with pytest.raises(InputError, match="not found"):
        app.compute({**BASE, "folder": str(tmp_path / "missing"), "apply": False})
    (tmp_path / "file.txt").write_text("x")
    with pytest.raises(InputError, match="is a file"):
        app.compute({**BASE, "folder": str(tmp_path), "dest": str(tmp_path / "file.txt"), "apply": False})


def test_links_not_followed_and_copy_rerun_adds_nothing(tmp_path):
    src = tmp_path / "phone"
    src.mkdir()
    elsewhere = tmp_path / "documents"
    elsewhere.mkdir()
    touch(elsewhere / "tax.pdf", 2019, 4, 1)
    link_folder(elsewhere, src / "docs-link")
    touch(src / "a.jpg", 2023, 8, 14)
    v = {**BASE, "folder": str(src), "recursive": True, "copy": True, "apply": True}
    r = app.compute(v)
    assert r.items[0] == ("Files copied", "1") and "1 link(s) or junction(s) were not followed" in r.note
    assert (elsewhere / "tax.pdf").exists() and not (src / "2019-04").exists()
    r = app.compute(v)  # the copy from the first run is recognised: no 'a (2).jpg'
    assert r.items[0] == ("Files copied", "0")
    assert sorted(p.name for p in (src / "2023-08").iterdir()) == ["a.jpg"]
    touch(src / "a.jpg", 2023, 8, 14)
    (src / "a.jpg").write_text("changed content")
    os.utime(src / "a.jpg", (datetime(2023, 8, 14, 12).timestamp(),) * 2)
    app.compute(v)  # a different file with the same name is still kept as a second copy
    assert sorted(p.name for p in (src / "2023-08").iterdir()) == ["a (2).jpg", "a.jpg"]


def test_unknown_layout_refused(tmp_path):
    touch(tmp_path / "a.txt", 2022, 1, 1)
    with pytest.raises(InputError, match="Choose a folder layout"):
        app.compute({**BASE, "folder": str(tmp_path), "layout": "By week", "apply": False})
    with pytest.raises(InputError, match="Choose a folder layout"):
        core.folder_for(datetime(2024, 1, 1), "Decade")


def test_move_to_another_drive_never_leaves_two_copies(tmp_path, monkeypatch):
    import errno
    touch(tmp_path / "a.txt", 2021, 3, 9)
    touch(tmp_path / "b.txt", 2021, 3, 9)
    touch(tmp_path / "~$report.docx", 2021, 3, 9)                # Word's lock file: never moved
    out = tmp_path / "Organized"
    out.mkdir()
    touch(out / "old.txt", 2010, 1, 1)                          # destination inside the source: not searched
    real_unlink = core.os.unlink

    def other_drive(a, b):
        raise OSError(errno.EXDEV, "Invalid cross-device link")

    def unlink(p):
        if Path(p).name == "b.txt" and Path(p).parent == tmp_path:
            raise PermissionError(13, "The process cannot access the file")   # b.txt is open elsewhere
        real_unlink(p)

    monkeypatch.setattr(core.os, "rename", other_drive)
    monkeypatch.setattr(core.os, "unlink", unlink)
    r = app.compute({**BASE, "folder": str(tmp_path), "dest": str(out), "recursive": True, "apply": True})
    assert r.items[0] == ("Files moved", "1") and "1 file(s) could not be moved: b.txt" in r.note
    assert [row[0] for row in r.rows] == ["a.txt", "b.txt"]
    assert sorted(p.name for p in (out / "2021-03").iterdir()) == ["a.txt"]   # no stray copy of b.txt
    assert (tmp_path / "b.txt").exists() and not (tmp_path / "a.txt").exists()
    assert (tmp_path / "~$report.docx").exists() and (out / "old.txt").exists()
