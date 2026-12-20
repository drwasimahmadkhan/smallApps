import hashlib
import struct
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
PW = "correct horse 42"


@pytest.fixture(autouse=True)
def quick_key(monkeypatch):
    monkeypatch.setattr(core, "LOG_N", 10)  # the real cost (2^17) takes a moment; the format is the same


def run(**kw):
    v = {"mode": "Encrypt", "files": "", "password": PW, "confirm": PW, "out": ""}
    v.update(kw)
    return app.compute(v)


def reference_decrypt(data: bytes, password: str) -> bytes:
    """Decrypt by following the documented format with Python's own scrypt (an independent implementation)."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    magic, ver, log_n, r, p = data[:12], data[12], data[13], data[14], data[15]
    salt, prefix, chunk = data[16:32], data[32:39], struct.unpack(">I", data[39:43])[0]
    assert magic == b"SMALLAPPSENC" and ver == 1
    key = hashlib.scrypt(password.encode(), salt=salt, n=2 ** log_n, r=r, p=p, dklen=32, maxmem=2 ** 26)
    body, out, i = data[43:], b"", 0
    blocks = [body[k:k + chunk + 16] for k in range(0, len(body), chunk + 16)] or [b""]
    for i, blk in enumerate(blocks):
        last = i == len(blocks) - 1
        out += AESGCM(key).decrypt(prefix + struct.pack(">I", i) + bytes([last]), blk, data[:43])
    return out


def test_format_matches_the_documented_layout(tmp_path):
    src = tmp_path / "notes.txt"
    plain = b"The quick brown fox jumps over the lazy dog" * 10  # 430 bytes
    src.write_bytes(plain)
    out = core.encrypt_file(src, tmp_path / "notes.txt.enc", core.Session(PW, 10), chunk=100)
    data = out.read_bytes()
    # 43-byte header, 5 chunks (100+100+100+100+30 bytes) each with a 16-byte tag
    assert len(data) == 43 + 430 + 5 * 16
    assert data[13:16] == bytes([10, 8, 1]) and struct.unpack(">I", data[39:43])[0] == 100
    assert reference_decrypt(data, PW) == plain
    assert plain[:20] not in data


def test_round_trip_through_the_app(tmp_path):
    a, b, e = tmp_path / "photo.jpg", tmp_path / "Rs budget 2026.xlsx", tmp_path / "empty.txt"
    a.write_bytes(bytes(range(256)) * 50)
    b.write_bytes("کھاتہ".encode("utf-8") * 1000)
    e.write_bytes(b"")
    r = run(files=f"{a};{b};{e}", out=str(tmp_path / "locked"))
    assert dict(r.items)["Files encrypted"] == "3 of 3" and dict(r.items)["Failed"] == "0"
    enc = [Path(row[2]) for row in r.rows]
    assert [p.name for p in enc] == ["photo.jpg.enc", "Rs budget 2026.xlsx.enc", "empty.txt.enc"]
    assert enc[2].stat().st_size == 43 + 16  # an empty file is one empty, sealed chunk
    a.unlink()
    r = run(mode="Decrypt", files=";".join(map(str, enc)), confirm="")
    assert dict(r.items)["Files decrypted"] == "3 of 3"
    assert (tmp_path / "locked" / "photo.jpg").read_bytes() == bytes(range(256)) * 50
    assert (tmp_path / "locked" / "empty.txt").read_bytes() == b""
    # decrypting again never overwrites: the next copy is "photo (2).jpg"
    r = run(mode="Decrypt", files=str(enc[0]), confirm="")
    assert Path(r.rows[0][2]).name == "photo (2).jpg"


def test_wrong_password_and_changed_files_are_refused(tmp_path):
    src = tmp_path / "secret.txt"
    src.write_bytes(b"x" * 1000)
    enc = core.encrypt_file(src, tmp_path / "secret.txt.enc", core.Session(PW, 10), chunk=256)
    data = enc.read_bytes()
    with pytest.raises(InputError, match="Wrong password"):
        run(mode="Decrypt", files=str(enc), password="wrong password")
    variants = {"flipped": data[:200] + bytes([data[200] ^ 1]) + data[201:],
                "cut": data[:-50], "chunk lost": data[:43] + data[43 + 272:], "added": data + b"extra"}
    for name, body in variants.items():
        f = tmp_path / f"{name}.enc"
        f.write_bytes(body)
        with pytest.raises(InputError, match="Damaged|changed|Wrong password"):
            run(mode="Decrypt", files=str(f))
        assert not (tmp_path / f"{name} decrypted").exists() and not list(tmp_path.glob("*.part"))
    assert not (tmp_path / "secret.txt (2)").exists()
    # a crafted header asking for 2^20 x 16 x 128 = 2 GB of scrypt memory is refused before any key work
    greedy = tmp_path / "greedy.enc"
    greedy.write_bytes(data[:13] + bytes([20, 16, 1]) + data[16:])
    with pytest.raises(InputError, match="start of the file is damaged"):
        run(mode="Decrypt", files=str(greedy))


def test_existing_part_file_is_never_overwritten(tmp_path):
    src = tmp_path / "a.txt"
    src.write_bytes(b"hello")
    keep = tmp_path / "a.txt.enc.part"
    keep.write_bytes(b"someone else's file")
    r = run(files=str(src))
    assert Path(r.rows[0][2]).name == "a.txt.enc"
    assert keep.read_bytes() == b"someone else's file"


def test_one_bad_file_does_not_stop_the_rest(tmp_path):
    good, plain = tmp_path / "a.txt", tmp_path / "plain.txt"
    good.write_bytes(b"hello")
    plain.write_bytes(b"not encrypted")
    enc = Path(run(files=str(good)).rows[0][2])
    r = run(mode="Decrypt", files=f"{plain};{enc}")
    assert r.rows[0][1].startswith("FAILED: Not a file encrypted by File Encryptor")
    assert r.rows[1][1] == "Decrypted" and dict(r.items)["Failed"] == "1"
    r = run(files=f"{enc};{good}")  # an .enc file is not encrypted twice
    assert "Already encrypted" in r.rows[0][1] and r.rows[1][1] == "Encrypted"
    assert core.decrypted_name(Path("x.pdf")) == "x decrypted.pdf"


def test_bad_input_refused_with_friendly_message(tmp_path):
    f = tmp_path / "a.txt"
    f.write_bytes(b"a")
    with pytest.raises(InputError, match="at least 8"):
        run(files=str(f), password="short", confirm="short")
    with pytest.raises(InputError, match="do not match"):
        run(files=str(f), confirm=PW + "!")
    with pytest.raises(InputError, match="Type a password"):
        run(mode="Decrypt", files=str(f), password="")
    with pytest.raises(InputError, match="File not found"):
        run(files=str(tmp_path / "missing.doc"))
    with pytest.raises(InputError, match="Choose the files"):
        run(files="")
    with pytest.raises(InputError, match="broken character"):
        run(files=str(f), password="password\ud83d", confirm="password\ud83d")
    with pytest.raises(InputError, match="is a file, not a folder"):
        run(files=str(f), out=str(f))


def test_a_file_that_appears_meanwhile_is_never_replaced(tmp_path, monkeypatch):
    # Another program (or a second run) creates the output name while the file is being encrypted.
    src = tmp_path / "a.txt"
    src.write_bytes(b"hello")
    out = tmp_path / "a.txt.enc"
    real = core._write_through_part

    def racing(dest, writer):
        def write(f):
            writer(f)
            dest.write_bytes(b"their file")  # appears after the name was chosen, before the move
        return real(dest, write)

    monkeypatch.setattr(core, "_write_through_part", racing)
    with pytest.raises(InputError, match="appeared in .* while this one was being written"):
        run(files=str(src))  # one file: the reason is said plainly
    assert out.read_bytes() == b"their file"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a.txt", "a.txt.enc"]  # no .part left behind
