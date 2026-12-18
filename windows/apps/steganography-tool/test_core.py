import zlib
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


@pytest.fixture(autouse=True)
def quick_key(monkeypatch):
    monkeypatch.setattr(core, "LOG_N", 10)  # the real cost (2^15) takes a moment; the format is the same


def run(**kw):
    v = {"mode": core.MODES[0], "image": "", "message": "", "password": "", "save_as": ""}
    v.update(kw)
    return app.compute(v)


def test_bits_are_where_the_format_says(tmp_path):
    src = tmp_path / "black.png"
    Image.new("RGB", (8, 8), (0, 0, 0)).save(src)  # 64 pixels x 3 = 192 bits = 24 bytes
    res = run(image=str(src), message="A")
    out = tmp_path / "black hidden.png"
    assert dict(res.items)["Saved as"] == str(out)
    arr = np.array(Image.open(out)).reshape(-1)
    # zlib.crc32(b"A") is the standard CRC-32 of "A": 0xD3D99E8B
    assert zlib.crc32(b"A") == 0xD3D99E8B
    blob = b"STG1" + b"\x00" + b"\x00\x00\x00\x01" + bytes.fromhex("D3D99E8B") + b"A"
    want = [int(b) for byte in blob for b in f"{byte:08b}"]  # 14 bytes -> 112 values
    assert list(arr[:8]) == [0, 1, 0, 1, 0, 0, 1, 1]  # "S" = 0x53 = 01010011
    assert list(arr[:112]) == want and not arr[112:].any()  # the rest is untouched
    assert dict(res.items)["Space used"] == "58.3% of 11 bytes"  # 14 of 24 bytes
    assert dict(res.items)["Hidden"] == "1 bytes"


def test_round_trip_with_urdu_text_and_transparency(tmp_path):
    rng = np.random.default_rng(7)
    pixels = rng.integers(0, 256, (60, 80, 4), dtype=np.uint8)
    src = tmp_path / "logo.png"
    Image.fromarray(pixels, "RGBA").save(src)
    msg = "ملاقات جمعہ کو 5 بجے، Gate 2 🙂"
    run(image=str(src), message=msg, save_as=str(tmp_path / "out"))
    out = tmp_path / "out.png"
    after = np.array(Image.open(out))
    assert (after[..., 3] == pixels[..., 3]).all()  # alpha untouched
    assert int(np.abs(after[..., :3].astype(int) - pixels[..., :3]).max()) <= 1
    res = run(mode=core.MODES[1], image=str(out))
    assert res.text == msg and dict(res.items)["Was locked"] == "no"


def test_password_locks_the_text(tmp_path):
    src = tmp_path / "photo.jpg"
    Image.new("RGB", (40, 30), (120, 200, 50)).save(src, quality=90)
    run(image=str(src), message="PIN 4321", password="kitaab12")
    out = tmp_path / "photo hidden.png"
    assert b"PIN 4321" not in np.array(Image.open(out)).tobytes()
    assert run(mode=core.MODES[1], image=str(out), password="kitaab12").text == "PIN 4321"
    core.LOG_N = 15  # the cost is stored with the text, so a later default still opens it
    assert run(mode=core.MODES[1], image=str(out), password="kitaab12").text == "PIN 4321"
    with pytest.raises(InputError, match="Wrong password"):
        run(mode=core.MODES[1], image=str(out), password="kitaab13")
    with pytest.raises(InputError, match="locked with a password"):
        run(mode=core.MODES[1], image=str(out))


def test_sixteen_bit_and_palette_images(tmp_path):
    deep = tmp_path / "scan16.png"
    Image.fromarray(np.full((20, 20), 40000, dtype=np.uint16)).save(deep)
    run(image=str(deep), message="deep")
    out = np.array(Image.open(tmp_path / "scan16 hidden.png"))
    assert out.shape == (20, 20, 3) and 154 <= int(out[10, 10, 0]) <= 157  # 40000/65535*255 = 155.6, not white
    pal = tmp_path / "pal.gif"
    Image.new("P", (20, 20), 3).save(pal)
    run(image=str(pal), message="gif ok")
    assert run(mode=core.MODES[1], image=str(tmp_path / "pal hidden.png")).text == "gif ok"


def test_bad_input_is_refused(tmp_path):
    src = tmp_path / "tiny.png"
    Image.new("RGB", (4, 4)).save(src)  # 48 bits = 6 bytes: less than the 13-byte header
    with pytest.raises(InputError, match="does not fit"):
        run(image=str(src), message="hello")
    big = tmp_path / "big.png"
    Image.new("RGB", (50, 50)).save(big)
    with pytest.raises(InputError, match="Type the text"):
        run(image=str(big), message="")
    with pytest.raises(InputError, match="Save as PNG"):
        run(image=str(big), message="x", save_as=str(tmp_path / "out.jpg"))
    with pytest.raises(InputError, match="at least 6"):
        run(image=str(big), message="x", password="123")
    with pytest.raises(InputError, match="No hidden text"):
        run(mode=core.MODES[1], image=str(big))
    with pytest.raises(InputError, match="No hidden text"):
        run(mode=core.MODES[1], image=str(src))  # too small to hold anything
    with pytest.raises(InputError, match="Choose an image"):
        run(image="", message="x")
    notimg = tmp_path / "notes.png"
    notimg.write_text("just text")
    with pytest.raises(InputError, match="not a readable image"):
        run(image=str(notimg), message="x")
    run(image=str(big), message="first")
    run(image=str(big), message="second")  # never overwrites: the second goes to "big hidden (2).png"
    assert run(mode=core.MODES[1], image=str(tmp_path / "big hidden.png")).text == "first"
    assert run(mode=core.MODES[1], image=str(tmp_path / "big hidden (2).png")).text == "second"


def test_a_failed_save_is_a_friendly_message_and_leaves_nothing(tmp_path, monkeypatch):
    # save_image turns a disk-full error into InputError (not ValueError); nothing half-written is left behind
    import errno

    src = tmp_path / "big.png"
    Image.new("RGB", (50, 50)).save(src)
    real_save = Image.Image.save

    def full_disk(self, fp, *a, **k):
        if str(fp).endswith(".part"):
            Path(fp).write_bytes(b"half")
            raise OSError(errno.ENOSPC, "No space left on device")
        return real_save(self, fp, *a, **k)

    monkeypatch.setattr(Image.Image, "save", full_disk)
    with pytest.raises(InputError, match="disk is full"):
        run(image=str(src), message="secret")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["big.png"]
