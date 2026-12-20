import os
import random
from datetime import datetime
from pathlib import Path

import pytest
from PIL import Image

from smallapps_win import loader
from smallapps_win.files import WalkStats
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))


def _pic(path: Path, color=(30, 60, 90)) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (16, 9), color).save(path)
    return path


def test_finds_pictures_by_name_and_skips_other_files(tmp_path):
    _pic(tmp_path / "b.jpg")
    _pic(tmp_path / "A.PNG")
    (tmp_path / "notes.txt").write_text("not a picture", encoding="utf-8")
    _pic(tmp_path / "sub" / "c.jpg")
    assert [p.name for p in core.pictures(str(tmp_path), False)] == ["A.PNG", "b.jpg"]
    assert [p.name for p in core.pictures(str(tmp_path), True)] == ["A.PNG", "b.jpg", "c.jpg"]


def test_linked_folders_are_not_followed(tmp_path):
    outside = tmp_path / "outside"
    _pic(outside / "secret.jpg")
    walls = tmp_path / "walls"
    _pic(walls / "one.jpg")
    try:
        os.symlink(outside, walls / "link", target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("this system cannot make folder links")
    stats = WalkStats()
    assert [p.name for p in core.pictures(str(walls), True, stats)] == ["one.jpg"]
    assert stats.links == 1


def test_name_order_goes_on_from_the_current_wallpaper_and_wraps(tmp_path):
    files = [_pic(tmp_path / n) for n in ("a.jpg", "b.jpg", "c.jpg")]
    ch = core.Chooser(files, core.BY_NAME, current=str(tmp_path / "b.jpg"))
    assert [ch.next().name for _ in range(3)] == ["c.jpg", "a.jpg", "b.jpg"]
    assert core.Chooser(files, core.BY_NAME, current=r"C:\Windows\Web\img0.jpg").next().name == "a.jpg"
    mtimes = {files[0]: 300, files[1]: 100, files[2]: 200}       # a newest, then c, then b
    assert [p.name for p in core.ordered(files, core.NEWEST, mtimes)] == ["a.jpg", "c.jpg", "b.jpg"]


def test_shuffle_shows_each_picture_once_per_round_and_not_the_current_first(tmp_path):
    files = [tmp_path / f"{i}.jpg" for i in range(5)]
    for seed in range(30):
        ch = core.Chooser(files, core.SHUFFLE, current=files[2], rng=random.Random(seed))
        first_round = [ch.next() for _ in range(5)]
        assert sorted(first_round) == sorted(files)          # every picture exactly once
        assert first_round[0] != files[2]                     # the picture already showing is not "next"


def test_broken_pictures_are_skipped(tmp_path):
    bad = tmp_path / "a.jpg"
    bad.write_bytes(b"this is not a jpeg")
    good = _pic(tmp_path / "b.jpg")
    p, skipped = core.pick_readable(core.Chooser([bad, good], core.BY_NAME))
    assert p == good
    assert skipped[0][0] == bad and "not a readable picture" in skipped[0][1]
    with pytest.raises(InputError, match="None of the pictures"):
        core.pick_readable(core.Chooser([bad], core.BY_NAME))


def test_bad_input_is_refused_with_a_message(tmp_path):
    with pytest.raises(InputError, match="at least 1"):
        core.minutes("0")
    with pytest.raises(InputError, match="at most 1440"):
        core.minutes("2000")
    with pytest.raises(InputError, match="valid number"):
        core.minutes("half an hour")
    with pytest.raises(InputError, match="fit the screen"):
        core.style("Zoom")
    with pytest.raises(InputError, match="Folder not found"):
        core.pictures(str(tmp_path / "missing"), False)
    (tmp_path / "x.txt").write_text("x", encoding="utf-8")
    with pytest.raises(InputError, match="No pictures found"):
        core.pictures(str(tmp_path), False)


def test_messages_list_and_status(tmp_path):
    files = [_pic(tmp_path / "a.jpg"), _pic(tmp_path / "b.png")]
    assert core.style("Tile") == ("0", "1") and core.style("Fill") == ("10", "0")
    assert core.describe_rotation(2, tmp_path, 1, core.BY_NAME, "Fill").startswith(
        "Change the desktop wallpaper every 1 minute, by name, from 2 pictures")
    res = core.listing(files, str(files[1]))
    assert res.rows[0][2] == "16 × 9" and res.rows[1][5] == "showing now"
    st = core.status({"running": True, "every": 30, "next_at": datetime(2026, 12, 17, 10, 30), "count": 3,
                      "log": [("10:00:00", "a.jpg")]}, datetime(2026, 12, 17, 10, 0))
    assert dict(st.items)["Next change"] == "10:30 (in about 30 min)"
