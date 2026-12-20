import base64
import hashlib
import struct
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

# RFC 8032 section 7.1, test 1: Ed25519 secret key and its public key
SEED = bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
PUB = bytes.fromhex("d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a")


def run(**kw):
    v = {"kind": core.KINDS[0], "bits": "256", "encoding": "Hex", "count": "5", "folder": "", "name": "",
         "comment": ""}
    v.update(kw)
    return app.compute(v)


def test_encodings_match_rfc_4648_and_hand_counts():
    # RFC 4648 section 10 test vectors
    assert core.encode(b"foobar", "Base64") == "Zm9vYmFy"
    assert core.encode(b"foobar", "Base32") == "MZXW6YTBOI"  # "MZXW6YTBOI======" without the padding
    assert core.encode(b"foobar", "Hex") == "666f6f626172"
    # eight 0xFF bytes: ten '/' (60 bits), then 1111 + 00 = 60 = '8', then one '=' of padding
    ff = b"\xff" * 8
    assert core.encode(ff, "Base64") == "//////////8="
    assert core.encode(ff, "Base64 URL-safe (no padding)") == "__________8"
    assert core.encode(ff, "Hex (UPPER CASE)") == "F" * 16
    rows = core.secret_keys(64, 2, "Base32", rand=lambda n: b"\xff" * n)
    # 64 bits = twelve 5-bit '7's (60 bits) and 11110 = 30 = '6'
    assert rows[0][:3] == [1, "7777777777776", 13]
    assert rows[0][3] == hashlib.sha256(ff).hexdigest()[:8]


def test_secret_keys_through_the_app():
    r = run(bits="256", encoding="Base64", count="3")
    items = dict(r.items)
    # 32 bytes in Base64: 11 groups of 4 characters = 44 (one '=')
    assert items["Key size"] == "256 bits (32 bytes)" and items["Written as"] == "Base64, 44 characters"
    assert items["Guesses needed"] == "2^256 (about 10^77)"
    keys = [row[1] for row in r.rows]
    assert len(keys) == 3 and len(set(keys)) == 3
    assert all(len(base64.b64decode(k)) == 32 for k in keys)
    r = run(bits="128", encoding="Base64 URL-safe (no padding)", count="1")
    assert r.rows[0][2] == 22  # 16 bytes = 128 bits -> 21 full characters + 1 = 22, padding dropped
    assert len(run(bits="256", encoding="Base32", count="1").rows[0][1]) == 52  # 256 / 5 = 51.2 -> 52


def test_ed25519_pair_matches_rfc_8032_and_is_saved_safely(tmp_path):
    key = core.make_ssh_key(core.KINDS[1], seed=SEED)
    private, public = core.ssh_texts(key, "ali@office-laptop")
    kind, b64, comment = public.split()
    blob = base64.b64decode(b64)
    # RFC 8709 blob: string "ssh-ed25519", then string(32-byte public key)
    assert kind == "ssh-ed25519" and comment == "ali@office-laptop"
    assert blob == struct.pack(">I", 11) + b"ssh-ed25519" + struct.pack(">I", 32) + PUB
    assert core.fingerprint(public) == "SHA256:" + base64.b64encode(hashlib.sha256(blob).digest()).decode().rstrip("=")
    assert private.startswith("-----BEGIN OPENSSH PRIVATE KEY-----")
    r = run(kind=core.KINDS[1], folder=str(tmp_path), comment="ali@office-laptop")
    priv, pub = tmp_path / "id_ed25519", tmp_path / "id_ed25519.pub"
    assert dict(r.items)["Private key (keep secret)"] == str(priv) and pub.read_text().strip() == r.text
    from cryptography.hazmat.primitives import serialization as s

    loaded = s.load_ssh_private_key(priv.read_bytes(), None)
    assert loaded.public_key().public_bytes(s.Encoding.OpenSSH, s.PublicFormat.OpenSSH).decode() + \
        " ali@office-laptop" == r.text
    before = priv.read_bytes()
    with pytest.raises(InputError, match="already exists"):
        run(kind=core.KINDS[1], folder=str(tmp_path))
    assert priv.read_bytes() == before and not list(tmp_path.glob("*.part"))


def test_unicode_comment_and_leftover_part_file_kept(tmp_path):
    keep = tmp_path / "id_ed25519.part"
    keep.write_text("not ours", encoding="utf-8")
    r = run(kind=core.KINDS[1], folder=str(tmp_path), comment="علی@دفتر")
    assert r.text.endswith(" علی@دفتر")
    assert (tmp_path / "id_ed25519.pub").read_text(encoding="utf-8").strip() == r.text
    assert keep.read_text(encoding="utf-8") == "not ours"


def test_rsa_pair(tmp_path):
    r = run(kind=core.KINDS[2], bits="2048", folder=str(tmp_path), name="server_deploy")
    assert r.text.startswith("ssh-rsa ") and dict(r.items)["Type"] == "RSA 2048 bits"
    assert (tmp_path / "server_deploy").exists() and (tmp_path / "server_deploy.pub").exists()
    assert dict(r.items)["Fingerprint"].startswith("SHA256:") and len(dict(r.items)["Fingerprint"]) == 7 + 43


def test_bad_input_refused_with_friendly_message(tmp_path):
    with pytest.raises(InputError, match="multiple of 8"):
        run(bits="100")
    with pytest.raises(InputError, match="64 to 8192"):
        run(bits="32")
    with pytest.raises(InputError, match="valid number"):
        run(bits="lots")
    with pytest.raises(InputError, match="1 to 100"):
        run(count="0")
    with pytest.raises(InputError, match="2048, 3072 or 4096"):
        run(kind=core.KINDS[2], bits="1024", folder=str(tmp_path))
    with pytest.raises(InputError, match="cannot be a file name"):
        run(kind=core.KINDS[1], folder=str(tmp_path), name="my:key")
    with pytest.raises(InputError, match="cannot be a file name"):
        run(kind=core.KINDS[1], folder=str(tmp_path), name="CON")
    with pytest.raises(InputError, match="Choose a folder"):
        run(kind=core.KINDS[1])
    with pytest.raises(InputError, match="one short line"):
        run(kind=core.KINDS[1], folder=str(tmp_path), comment="a\nb")
    assert list(tmp_path.iterdir()) == []
