import os
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.images import make_test_image
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

T0 = datetime(2020, 3, 1, 12, 0, 0).timestamp()


def put(p: Path, t: float = T0) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("x")
    os.utime(p, (t, t))
    return p


def base(**kw):
    return {"files": "", "folder": "", "pattern": "*", "recursive": False, "mode": "Set to a date and time",
            "which": "Modified only", "when": "2024-05-06 14:30", "shift": "+1 hour", "action": "Preview", **kw}


def test_parse_dates_and_shifts_by_hand():
    assert core.parse_when("2024-05-06 14:30") == datetime(2024, 5, 6, 14, 30)
    assert core.parse_when("06/05/2024 2:30 pm") == datetime(2024, 5, 6, 14, 30)   # day first
    assert core.parse_when(" 25-12-2023 ") == datetime(2023, 12, 25)
    assert core.parse_shift("+2 days") == 2 * 86400
    assert core.parse_shift("-1d 3h") == -(86400 + 3 * 3600)                        # -97,200 s
    assert core.parse_shift("-1:30") == -5400
    assert core.parse_shift("45 min") == 2700
    assert core.parse_shift("+1 week, 2 days") == 9 * 86400


def test_set_modified_preview_then_apply(tmp_path):
    a, b = put(tmp_path / "a.txt"), put(tmp_path / "b.txt")
    v = base(files=f"{a};{b}")
    r = app.compute(v)
    assert dict(r.items)["Will change"] == "2"
    assert a.stat().st_mtime == pytest.approx(T0)                     # preview changes nothing
    assert r.rows[0][1:3] == ["2020-03-01 12:00:00", "2024-05-06 14:30:00"]
    r = app.compute({**v, "action": "Apply changes"})
    assert dict(r.items)["Changed"] == "2"
    want = datetime(2024, 5, 6, 14, 30).timestamp()
    assert a.stat().st_mtime == pytest.approx(want) and b.stat().st_mtime == pytest.approx(want)
    assert dict(app.compute(v).items)["Already right"] == "2"


def test_shift_a_folder_of_camera_files(tmp_path):
    put(tmp_path / "IMG_1.JPG")
    put(tmp_path / "sub" / "IMG_2.jpg", T0 + 60)
    put(tmp_path / "notes.txt")
    v = base(folder=str(tmp_path), pattern="*.jpg", recursive=True, mode="Shift by an amount",
             shift="-1d 3h", action="Apply changes")
    r = app.compute(v)
    assert [row[0].replace("\\", "/") for row in r.rows] == ["IMG_1.JPG", "sub/IMG_2.jpg"]
    assert (tmp_path / "IMG_1.JPG").stat().st_mtime == pytest.approx(T0 - 97200)
    assert (tmp_path / "sub" / "IMG_2.jpg").stat().st_mtime == pytest.approx(T0 + 60 - 97200)
    assert (tmp_path / "notes.txt").stat().st_mtime == pytest.approx(T0)          # not matching, untouched
    r = app.compute({**v, "shift": "-15000 days"})          # 41 years back lands in 1979
    assert dict(r.items)["Skipped"] == "2" and "outside 1980" in r.rows[0][5]


def test_photo_taken_date(tmp_path):
    photo = make_test_image(tmp_path / "p.jpg", exif_orientation=1, taken="2023:12:25 08:15:00")
    os.utime(photo, (T0, T0))
    put(tmp_path / "doc.txt")
    r = app.compute(base(folder=str(tmp_path), mode="Photo's taken date (EXIF)", action="Apply changes"))
    assert photo.stat().st_mtime == pytest.approx(datetime(2023, 12, 25, 8, 15).timestamp())
    assert [row[5] for row in r.rows] == ["skipped: no photo taken date", "changed"]   # doc.txt, p.jpg


@pytest.mark.skipif(os.name != "nt", reason="only Windows can change the created date")
def test_created_date_on_windows(tmp_path):
    a = put(tmp_path / "a.txt")
    app.compute(base(files=str(a), which="Created only", when="2021-02-03 04:05", action="Apply changes"))
    assert core.created_of(a.stat()) == pytest.approx(datetime(2021, 2, 3, 4, 5).timestamp())
    assert a.stat().st_mtime == pytest.approx(T0)
    app.compute(base(files=str(a), mode="Created date = modified date", action="Apply changes"))
    assert core.created_of(a.stat()) == pytest.approx(T0)


def test_bad_inputs_are_refused(tmp_path):
    a = put(tmp_path / "a.txt")
    with pytest.raises(InputError, match="Choose some files or a folder"):
        app.compute(base())
    with pytest.raises(InputError, match="is not a date"):
        app.compute(base(files=str(a), when="next friday"))
    with pytest.raises(InputError, match="between 1980 and 2099"):
        app.compute(base(files=str(a), when="1975-01-01"))
    with pytest.raises(InputError, match="is not a shift"):
        app.compute(base(files=str(a), mode="Shift by an amount", shift="+2 fortnights"))
    with pytest.raises(InputError, match="zero"):
        app.compute(base(files=str(a), mode="Shift by an amount", shift="+0h"))
    with pytest.raises(InputError, match="No files match"):
        app.compute(base(folder=str(tmp_path), pattern="*.mp4"))
    with pytest.raises(InputError, match="File not found"):
        app.compute(base(files=str(tmp_path / "gone.txt")))
    if os.name != "nt":
        with pytest.raises(InputError, match="only on Windows"):
            app.compute(base(files=str(a), which="Created only"))


def _symlink(target: Path, link: Path, is_dir: bool = False) -> bool:
    try:
        os.symlink(target, link, target_is_directory=is_dir)
        return True
    except (OSError, NotImplementedError):
        return False


def test_links_are_never_followed_and_are_reported(tmp_path):
    outside = tmp_path / "outside"
    put(outside / "secret.txt")
    root = tmp_path / "root"
    put(root / "a.txt")
    if not (_symlink(outside, root / "linked_dir", True) and _symlink(outside / "secret.txt", root / "l.txt")):
        pytest.skip("cannot make symlinks here")
    v = base(folder=str(root), recursive=True, action="Apply changes")
    r = app.compute(v)
    items = dict(r.items)
    assert items["Changed"] == "1" and items["Links and junctions not followed"] == "2"
    assert (outside / "secret.txt").stat().st_mtime == pytest.approx(T0)          # target untouched
    # a link picked by hand is skipped too, and its target keeps its date
    r = app.compute(base(files=str(root / "l.txt"), action="Apply changes"))
    assert r.rows[0][5].startswith("skipped: a link")
    assert (outside / "secret.txt").stat().st_mtime == pytest.approx(T0)
