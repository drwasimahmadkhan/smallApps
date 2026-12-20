import os
import shutil
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError, human_size

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def picture(path, seed, size=(200, 150), fmt=None, **kw):
    """A smooth 'photo': random 8×6 colour blocks blown up, so shrinking it keeps the same look."""
    import numpy as np
    from PIL import Image

    rng = np.random.default_rng(seed)
    small = Image.fromarray(rng.integers(0, 255, (6, 8, 3), dtype=np.uint8))
    small.resize(size, Image.Resampling.BICUBIC).save(path, fmt, **kw)
    return path


def make_set(d: Path):
    d.mkdir()
    picture(d / "beach.png", 1)
    shutil.copyfile(d / "beach.png", d / "beach copy.png")
    os.utime(d / "beach copy.png", (2_000_000_000, 2_000_000_000))  # newer than the original
    picture(d / "beach whatsapp.jpg", 1, (100, 75), quality=80)
    picture(d / "mountain.png", 2)


def run(tmp_path, **kw):
    v = {"folder": str(tmp_path / "pics"), "recursive": True, "mode": core.MODES[1], "bits": "5",
         "action": core.ACTIONS[0], "target": ""}
    v.update(kw)
    return app.compute(v)


def test_dhash_by_hand():
    from PIL import Image

    rising = Image.new("L", (9, 8))
    rising.putdata([x * 20 for _ in range(8) for x in range(9)])  # brighter to the right: no bit set
    falling = rising.transpose(Image.Transpose.FLIP_LEFT_RIGHT)  # every pixel brighter than its right neighbour
    assert core.dhash(rising) == 0
    assert core.dhash(falling) == 2 ** 64 - 1
    assert core.hamming(0b1011, 0b0001) == 2


def test_exact_copies(tmp_path):
    make_set(tmp_path / "pics")
    r = run(tmp_path, mode=core.MODES[0])
    size = (tmp_path / "pics" / "beach.png").stat().st_size
    assert r.items[:3] == [("Duplicate groups", "1"), ("Extra copies", "1"),
                           ("Space used by extra copies", human_size(size))]
    assert [row[1] for row in r.rows] == ["keep", "extra copy"]
    assert r.rows[0][5].endswith("beach.png") and r.rows[1][4] == "identical"  # the older file is kept


def test_same_picture_and_move(tmp_path):
    make_set(tmp_path / "pics")
    r = run(tmp_path)
    assert r.items[0] == ("Duplicate groups", "1") and r.items[1] == ("Extra copies", "2")
    names = [Path(row[5]).name for row in r.rows]
    assert names[0] in ("beach.png", "beach copy.png") and "beach whatsapp.jpg" in names
    assert "mountain.png" not in names and r.rows[0][2] == "200×150"  # the full-size copy is kept
    r = run(tmp_path, action=core.ACTIONS[1])
    moved = tmp_path / "pics" / "_duplicate images"
    assert sorted(p.name for p in moved.iterdir()) == sorted([names[1], names[2], core.LOG])
    assert (tmp_path / "pics" / names[0]).exists() and (tmp_path / "pics" / "mountain.png").exists()
    r = run(tmp_path)  # the duplicates folder is not scanned again
    assert r.items[0] == ("Duplicate groups", "0") and r.note.startswith("No duplicate images")


def test_bad_inputs(tmp_path):
    make_set(tmp_path / "pics")
    (tmp_path / "pics" / "broken.jpg").write_bytes(b"x")
    (tmp_path / "empty").mkdir()
    with pytest.raises(InputError, match="Choose a folder"):
        run(tmp_path, folder="")
    with pytest.raises(InputError, match="at most 16"):
        run(tmp_path, bits="40")
    with pytest.raises(InputError, match="No images found"):
        run(tmp_path, folder=str(tmp_path / "empty"))
    r = run(tmp_path)
    assert r.items[3] == ("Images scanned", "4 of 5")
    assert r.rows[-1][1].startswith("Skipped") and r.rows[-1][5].endswith("broken.jpg")
    assert "move every extra copy" in app.confirm({"action": core.ACTIONS[1]}).lower()
