import base64
import hashlib
import struct
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def run(tmp_path, **kw):
    v = {"kind": core.KEY_TYPES[0], "comment": "ali@office", "passphrase": "", "confirm": "",
         "save_as": str(tmp_path / "id_test"), "lock": False}
    v.update(kw)
    return app.compute(v)


def test_ed25519_pair_has_the_openssh_layout(tmp_path):
    res = run(tmp_path)
    pub = (tmp_path / "id_test.pub").read_text(encoding="ascii")
    kind, b64, comment = pub.split()
    assert kind == "ssh-ed25519" and comment == "ali@office"
    blob = base64.b64decode(b64)
    # RFC 8709: string "ssh-ed25519" (4 + 11 bytes) then string key (4 + 32 bytes) = 51 bytes
    assert len(blob) == 51 and blob[:15] == b"\x00\x00\x00\x0bssh-ed25519" and blob[15:19] == struct.pack(">I", 32)
    # fingerprint worked out separately: SHA-256 of the blob, base64, padding removed
    expect = "SHA256:" + base64.b64encode(hashlib.sha256(blob).digest()).decode().rstrip("=")
    assert dict(res.items)["Fingerprint"] == expect and len(expect) == 7 + 43
    priv = (tmp_path / "id_test").read_bytes()
    assert priv.startswith(b"-----BEGIN OPENSSH PRIVATE KEY-----")
    from cryptography.hazmat.primitives import serialization as s
    key = s.load_ssh_private_key(priv, None)
    assert core.public_line(key, "ali@office") == pub.strip()
    assert res.text == pub.strip()


def test_rsa_with_passphrase_is_encrypted_and_opens_only_with_it(tmp_path):
    run(tmp_path, kind="RSA 3072", passphrase="kabhi kabhi 42", confirm="kabhi kabhi 42", comment="")
    data = (tmp_path / "id_test").read_bytes()
    assert data.startswith(b"-----BEGIN ENCRYPTED PRIVATE KEY-----")
    from cryptography.hazmat.primitives import serialization as s
    key = s.load_pem_private_key(data, b"kabhi kabhi 42")
    assert key.key_size == 3072 and key.public_key().public_numbers().e == 65537
    pub = (tmp_path / "id_test.pub").read_text().strip()
    assert pub.startswith("ssh-rsa AAAAB3NzaC1yc2E")  # base64 of 00 00 00 07 "ssh-rsa"
    assert core.public_line(key, pub.split(None, 2)[2]) == pub  # empty comment became user@computer
    with pytest.raises(ValueError):
        s.load_pem_private_key(data, b"wrong passphrase")


def test_ecdsa_public_line_and_parse():
    key = core.generate("ECDSA P-256")
    line = core.public_line(key, "build server")
    kind, blob, comment = core.parse_public_line(line)
    assert kind == "ecdsa-sha2-nistp256" and comment == "build server"
    # string type (4+19) + string curve "nistp256" (4+8) + string point (4+65, uncompressed) = 104 bytes
    assert len(blob) == 104 and blob[-65] == 4


def test_existing_files_are_never_replaced(tmp_path):
    (tmp_path / "id_test.pub").write_text("old key\n")
    with pytest.raises(InputError, match="already exists"):
        run(tmp_path)
    assert not (tmp_path / "id_test").exists()
    assert (tmp_path / "id_test.pub").read_text() == "old key\n"
    run(tmp_path, save_as=str(tmp_path / "id_work"))
    with pytest.raises(InputError, match="already exists"):
        run(tmp_path, save_as=str(tmp_path / "id_work"))


def test_bad_input_is_refused_with_a_reason(tmp_path):
    with pytest.raises(InputError, match="do not match"):
        run(tmp_path, kind="RSA 3072", passphrase="abcdefgh1", confirm="abcdefgh2")
    with pytest.raises(InputError, match="at least 8"):
        run(tmp_path, kind="ECDSA P-256", passphrase="short", confirm="short")
    with pytest.raises(InputError, match="Ed25519"):
        run(tmp_path, passphrase="long enough pass", confirm="long enough pass")
    with pytest.raises(InputError, match="one line"):
        run(tmp_path, comment="two\nlines")
    with pytest.raises(InputError, match="PRIVATE"):
        run(tmp_path, save_as=str(tmp_path / "key.pub"))
    with pytest.raises(InputError, match="Folder not found"):
        run(tmp_path, save_as=str(tmp_path / "no such folder" / "id_x"))
    with pytest.raises(InputError, match="key type"):
        run(tmp_path, kind="DSA 1024")
    with pytest.raises(InputError, match="not valid base64"):
        core.parse_public_line("ssh-ed25519 !!!notbase64")
    assert list(tmp_path.iterdir()) == []


def test_default_location_is_the_users_ssh_folder(tmp_path):
    priv, pub, line, bits = core.make_key(core.KEY_TYPES[0], "", "", "", "", home=tmp_path)
    assert priv == tmp_path / ".ssh" / "id_ed25519" and pub == tmp_path / ".ssh" / "id_ed25519.pub"
    assert bits == 256 and line.count(" ") == 1  # no comment: just type and key
    priv2, pub2, line2, _ = core.make_key(core.KEY_TYPES[0], "علی@دفتر", "", "", str(tmp_path / "urdu"))
    assert pub2.read_text(encoding="utf-8").strip().endswith(" علی@دفتر")
    with pytest.raises(InputError, match="already exists"):
        core.make_key(core.KEY_TYPES[0], "", "", "", "", home=tmp_path)


def test_windows_lock_down_command():
    args = core.lock_down_command(Path("C:/Users/Ali/.ssh/id_ed25519"), "Ali")
    assert args[0] == "icacls" and args[2:] == ["/inheritance:r", "/grant:r", "Ali:F"]
    with pytest.raises(InputError):
        core.lock_down_command(Path("x"), "")
