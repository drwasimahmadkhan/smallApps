import hashlib
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

DATA = bytes(range(256)) * 9 + b"x" * 196  # 2304 + 196 = 2500 bytes


def split_args(path, **kw):
    return {"mode": app.MODES[0], "file": str(path), "size": "1", "unit": "KB", "out": "", **kw}


def join_args(path, **kw):
    return {"mode": app.MODES[1], "file": str(path), "size": "1", "unit": "KB", "out": "", **kw}


def test_part_sizes_by_hand():
    assert core.plan_split(10, 3) == [3, 3, 3, 1]
    assert core.plan_split(9, 3) == [3, 3, 3]
    # 2500 bytes in 1 KB parts: 1024 + 1024 + 452
    assert core.plan_split(2500, 1024) == [1024, 1024, 452]


def test_split_then_join_gives_the_same_bytes(tmp_path):
    src = tmp_path / "video.mp4"
    src.write_bytes(DATA)
    r = app.compute(split_args(src))
    assert dict(r.items)["Parts made"] == "3"
    assert [row[1] for row in r.rows] == ["video.mp4.001", "video.mp4.002", "video.mp4.003"]
    assert [row[3] for row in r.rows] == ["1,024", "1,024", "452"]
    assert (tmp_path / "video.mp4.003").read_bytes() == DATA[2048:]
    assert dict(r.items)["SHA-256 of the original"] == hashlib.sha256(DATA).hexdigest()
    assert src.read_bytes() == DATA  # original untouched
    out = tmp_path / "joined"
    out.mkdir()
    r = app.compute(join_args(tmp_path / "video.mp4.002", out=str(out)))  # any part can be picked
    assert dict(r.items)["Check"] == "matches the original (SHA-256)"
    assert (out / "video.mp4").read_bytes() == DATA


def test_join_never_overwrites_and_detects_damage(tmp_path):
    src = tmp_path / "doc.pdf"
    src.write_bytes(DATA)
    app.compute(split_args(src))
    r = app.compute(join_args(tmp_path / "doc.pdf.001"))  # original still there -> new name
    assert Path(dict(r.items)["Joined file"]).name == "doc (2).pdf"
    assert src.read_bytes() == DATA
    bad = bytearray((tmp_path / "doc.pdf.002").read_bytes())
    bad[0] ^= 0xFF  # same size, one byte damaged
    (tmp_path / "doc.pdf.002").write_bytes(bytes(bad))
    r = app.compute(join_args(tmp_path / "doc.pdf.001"))
    assert dict(r.items)["Check"].startswith("DOES NOT MATCH")
    assert "DOES NOT MATCH" in r.note


def test_missing_part_and_existing_parts_refused(tmp_path):
    src = tmp_path / "a.bin"
    src.write_bytes(DATA)
    app.compute(split_args(src))
    with pytest.raises(InputError, match="already exists"):
        app.compute(split_args(src))  # parts are never overwritten
    (tmp_path / "a.bin.002").unlink()
    with pytest.raises(InputError, match="a.bin.002 is missing"):
        app.compute(join_args(tmp_path / "a.bin.001"))
    assert not list(tmp_path.glob("*.joining"))


def test_bad_inputs_are_refused(tmp_path):
    src = tmp_path / "s.txt"
    src.write_bytes(DATA)
    with pytest.raises(InputError, match="valid number"):
        app.compute(split_args(src, size="ten"))
    with pytest.raises(InputError, match="greater than 0"):
        app.compute(split_args(src, size="-5"))
    with pytest.raises(InputError, match="already smaller than one part"):
        app.compute(split_args(src, size="5"))
    with pytest.raises(InputError, match="at least 1 KB"):
        app.compute(split_args(src, size="0.5"))
    with pytest.raises(InputError, match="not a part file"):
        app.compute(join_args(src))
    with pytest.raises(InputError, match="Choose the file"):
        app.compute(split_args(""))
    (tmp_path / "empty.dat").write_bytes(b"")
    with pytest.raises(InputError, match="empty"):
        app.compute(split_args(tmp_path / "empty.dat"))
    big = tmp_path / "big.bin"
    big.write_bytes(b"\0" * (1000 * 1024))
    with pytest.raises(InputError, match="most is 999"):
        app.compute(split_args(big))  # 1000 parts of 1 KB
    assert not list(tmp_path.glob("big.bin.*"))
