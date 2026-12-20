from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
F = core.FORMATS


def run(**kw):
    v = {"files": "", "mode": app.MODES[0], "format": F[0], "save": False, "out_dir": "", "pasted": ""}
    v.update(kw)
    return app.compute(v)


def test_rfc4648_vectors():
    # RFC 4648 section 10 test vectors
    want = {b"": "", b"f": "Zg==", b"fo": "Zm8=", b"foo": "Zm9v", b"foob": "Zm9vYg==", b"fooba": "Zm9vYmE=",
            b"foobar": "Zm9vYmFy"}
    for raw, b64 in want.items():
        assert core.encode(raw, F[0]) == b64
        if b64:
            assert core.decode(b64)[0] == raw
    assert core.encode(b"\xfb\xff", F[0]) == "+/8=" and core.encode(b"\xfb\xff", F[3]) == "-_8="
    assert core.decode("-_8")[0] == b"\xfb\xff"  # URL-safe without padding


def test_wrapping_and_data_uri(tmp_path):
    assert len(core.encode(b"a" * 57, F[1])) == 76            # 57 bytes = 19 groups of 3 = 76 characters, one line
    assert core.encode(b"a" * 58, F[1]).split("\r\n")[1] == "YQ=="  # the 58th byte starts a second line
    png = tmp_path / "dot.png"
    png.write_bytes(b"\x89PNG")
    r = run(files=str(png), format=F[2])
    assert r.text == "data:image/png;base64,iVBORw=="
    assert dict(r.items)["Base64 size"] == "30 characters"


def test_round_trip_through_files_never_overwrites(tmp_path):
    src = tmp_path / "photo.jpg"
    src.write_bytes(bytes(range(256)) * 10)
    r = run(files=str(src), save=True)
    b64 = tmp_path / "photo.jpg.b64.txt"
    assert r.rows[0][3] == str(b64) and b64.read_text() == r.text
    # 2560 bytes -> 4 * ceil(2560 / 3) = 3416 characters; 3416 / 2560 = 1.334 -> 33.4% bigger
    assert dict(r.items)["Growth"] == "33.4% bigger"
    assert dict(r.items)["Base64 size"] == "3,416 characters"
    r = run(files=str(b64), mode=app.MODES[1])
    out = Path(r.rows[0][3])
    assert out.name == "photo (2).jpg" and out.read_bytes() == src.read_bytes()


def test_pasted_data_uri_gets_extension(tmp_path):
    r = run(mode=app.MODES[1], pasted="data:image/gif;base64,R0lGODlh", out_dir=str(tmp_path))
    assert (tmp_path / "decoded.gif").read_bytes() == b"GIF89a"
    assert r.rows[0][2] == "image/gif"
    run(mode=app.MODES[1], pasted="JVBERi0x", out_dir=str(tmp_path))  # no type given: found from %PDF-1
    assert (tmp_path / "decoded.pdf").read_bytes() == b"%PDF-1"


def test_bad_input_refused_with_friendly_message(tmp_path):
    with pytest.raises(InputError, match='character "\\$" at position 4'):
        core.decode("Zm9$")
    with pytest.raises(InputError, match="whole number of bytes"):
        core.decode("Zm9vY")
    with pytest.raises(InputError, match="only appear at the end"):
        core.decode("Zm=9v")
    with pytest.raises(InputError, match="no Base64"):
        core.decode("data:text/plain;base64,   ")
    with pytest.raises(InputError, match="Choose the files"):
        run()
    with pytest.raises(InputError, match="output folder"):
        run(mode=app.MODES[1], pasted="Zm9v")
    with pytest.raises(InputError, match="File not found"):
        run(files=str(tmp_path / "missing.bin"))


def test_notepad_unicode_base64_file_and_many_files(tmp_path):
    u = tmp_path / "note.txt"
    u.write_bytes("Zm9vYmFy\r\n".encode("utf-16"))
    r = run(files=str(u), mode=app.MODES[1])
    assert Path(r.rows[0][3]).read_bytes() == b"foobar" and Path(r.rows[0][3]).name == "note.bin"
    a, b = tmp_path / "a.txt", tmp_path / "b.txt"
    a.write_bytes(b"foo")
    b.write_bytes(b"fo")
    r = run(files=f"{a};{b}")
    assert r.text is None and (tmp_path / "a.txt.b64.txt").read_text() == "Zm9v"
    assert (tmp_path / "b.txt.b64.txt").read_text() == "Zm8="


def test_text_file_round_trip_keeps_its_name(tmp_path):
    # notes.txt -> notes.txt.b64.txt -> notes.txt (it used to come back as notes.bin)
    src = tmp_path / "notes.txt"
    src.write_bytes("Milk 2 L = Rs 440\r\n".encode("utf-8"))
    run(files=str(src), save=True, out_dir=str(tmp_path))
    r = run(files=str(tmp_path / "notes.txt.b64.txt"), mode=app.MODES[1], out_dir=str(tmp_path))
    out = Path(r.rows[0][3])
    assert out.name == "notes (2).txt" and out.read_bytes() == src.read_bytes()
    assert core.decoded_name(Path("report.pdf.b64"), b"%PDF-1", None) == "report.pdf"
    assert core.decoded_name(Path("logo.base64.txt"), b"\x89PNG\r\n\x1a\n", None) == "logo.png"
    assert core.decoded_name(Path("scan.txt"), b"\xff\xd8\xff\xe0", None) == "scan.jpg"


def test_a_failed_save_leaves_no_half_file(tmp_path, monkeypatch):
    import errno

    src = tmp_path / "a.bin"
    src.write_bytes(b"foobar")
    real = Path.write_bytes

    def full_disk(self, data):
        if self.name.endswith(".part"):
            real(self, data[:2])
            raise OSError(errno.ENOSPC, "No space left on device")
        return real(self, data)

    monkeypatch.setattr(Path, "write_bytes", full_disk)
    with pytest.raises(InputError, match="disk is full"):
        run(files=str(src), save=True)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a.bin"]
