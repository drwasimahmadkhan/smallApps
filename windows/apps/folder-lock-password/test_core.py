import hashlib
import os
import struct
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
PW = "correct horse 42"
ENV = {"SystemRoot": r"C:\Windows", "ProgramFiles": r"C:\Program Files"}


def run(**kw):
    v = {"mode": core.LOCK, "folder": "", "vault": "", "password": PW, "confirm": PW, "delete": False}
    v.update(kw)
    return app.compute(v, env=ENV, log_n=10)  # the real cost (2^17) takes a moment; the format is the same


def reference_open(data: bytes, password: str) -> bytes:
    """Decrypt a vault by following the documented format with Python's own scrypt (independent code)."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    assert data[:14] == b"SMALLAPPSVAULT" and data[14] == 1
    log_n, r, p = data[15], data[16], data[17]
    salt, prefix, chunk = data[18:34], data[34:41], struct.unpack(">I", data[41:45])[0]
    key = hashlib.scrypt(password.encode(), salt=salt, n=2 ** log_n, r=r, p=p, dklen=32, maxmem=2 ** 26)
    body = data[45:]
    blocks = [body[k:k + chunk + 16] for k in range(0, len(body), chunk + 16)]
    out = b""
    for i, blk in enumerate(blocks):
        out += AESGCM(key).decrypt(prefix + struct.pack(">I", i) + bytes([i == len(blocks) - 1]), blk, data[:45])
    return out


def test_vault_matches_the_documented_layout(tmp_path):
    src = tmp_path / "Private"
    (src / "empty").mkdir(parents=True)
    (src / "a.txt").write_bytes(b"hello")
    os.utime(src / "a.txt", ns=(1_000_000_000, 1_000_000_000))  # 1 second after 1970
    plan = core.plan_folder(src)
    res = core.lock(plan, tmp_path / "Private.vault", PW, log_n=10, chunk=64)
    data = res.vault.read_bytes()
    # stream by hand: D record 1+2+5 = 8 bytes, F record 1+2+5+8+8+5 = 29, end record 1+4+4 = 9 -> 46 bytes,
    # one (last) chunk of 46 bytes + 16-byte tag after the 45-byte header = 107 bytes
    assert len(data) == 45 + 46 + 16
    plain = reference_open(data, PW)
    assert plain == (b"D\x00\x05empty" + b"F\x00\x05a.txt" + struct.pack(">QQ", 5, 1_000_000_000) + b"hello"
                     + b"E" + struct.pack(">II", 1, 1))
    assert b"hello" not in data and b"a.txt" not in data  # names are encrypted too
    assert res.hashes == {"a.txt": hashlib.sha256(b"hello").hexdigest()}


def test_lock_check_and_unlock_round_trip(tmp_path):
    src = tmp_path / "Documents" / "Accounts"
    (src / "2026" / "قرض").mkdir(parents=True)
    big = bytes(range(256)) * 9000                    # 2,304,000 bytes: spans three 1 MB chunks
    (src / "ledger.csv").write_text("date,amount\n2026-01-05,Rs 12,500\n", encoding="utf-8")
    (src / "2026" / "قرض" / "رسید.jpg").write_bytes(big)
    (src / "2026" / "empty.txt").write_bytes(b"")
    (src / "old").mkdir()
    r = run(folder=str(src))
    items = dict(r.items)
    assert items["Files locked"] == "3 of 3"
    assert items["Checked by reading back"].startswith("yes")
    assert items["Originals"] == "kept (nothing was deleted)"
    vault = tmp_path / "Documents" / "Accounts.vault"
    assert items["Vault saved as"] == str(vault) and (src / "ledger.csv").exists()
    r = run(mode=core.LIST, vault=str(vault))
    assert dict(r.items)["Files inside"] == "3" and dict(r.items)["Empty folders inside"] == "1"
    r = run(mode=core.UNLOCK, vault=str(vault), folder=str(tmp_path))
    out = tmp_path / "Accounts"
    assert dict(r.items)["Unlocked into"] == str(out)
    assert (out / "2026" / "قرض" / "رسید.jpg").read_bytes() == big
    assert (out / "ledger.csv").read_text(encoding="utf-8").endswith("Rs 12,500\n")
    assert (out / "2026" / "empty.txt").read_bytes() == b"" and (out / "old").is_dir()
    # unlocking again never overwrites: the next one is "Accounts (2)"; locking again makes "Accounts (2).vault"
    r = run(mode=core.UNLOCK, vault=str(vault), folder=str(tmp_path))
    assert dict(r.items)["Unlocked into"] == str(tmp_path / "Accounts (2)")
    assert dict(run(folder=str(src)).items)["Vault saved as"].endswith("Accounts (2).vault")


def test_wrong_password_damage_and_bad_input_are_refused(tmp_path):
    src = tmp_path / "secret"
    src.mkdir()
    (src / "x.bin").write_bytes(b"x" * 5000)
    run(folder=str(src))
    vault = tmp_path / "secret.vault"
    with pytest.raises(InputError, match="Wrong password"):
        run(mode=core.UNLOCK, vault=str(vault), password="not the password")
    data = bytearray(vault.read_bytes())
    data[-5] ^= 1
    (tmp_path / "changed.vault").write_bytes(bytes(data))
    with pytest.raises(InputError, match="changed"):
        run(mode=core.UNLOCK, vault=str(tmp_path / "changed.vault"))
    (tmp_path / "cut.vault").write_bytes(vault.read_bytes()[:-30])
    with pytest.raises(InputError, match="does not check out|damaged|Wrong password"):
        run(mode=core.LIST, vault=str(tmp_path / "cut.vault"))
    (tmp_path / "photo.vault").write_bytes(b"\xff\xd8\xff not a vault")
    with pytest.raises(InputError, match="not a vault"):
        run(mode=core.LIST, vault=str(tmp_path / "photo.vault"))
    # a failed unlock leaves nothing behind
    assert sorted(p.name for p in tmp_path.iterdir()) == ["changed.vault", "cut.vault", "photo.vault", "secret",
                                                          "secret.vault"]
    with pytest.raises(InputError, match="at least 8"):
        run(folder=str(src), password="short", confirm="short")
    with pytest.raises(InputError, match="do not match"):
        run(folder=str(src), confirm=PW + "!")
    with pytest.raises(InputError, match="outside the folder"):
        run(folder=str(src), vault=str(src / "inside.vault"))
    with pytest.raises(InputError, match="not a whole drive"):
        run(folder=Path(tmp_path.anchor).as_posix())
    (tmp_path / "nothing").mkdir()
    with pytest.raises(InputError, match="no files"):
        run(folder=str(tmp_path / "nothing"))
    with pytest.raises(InputError, match="Windows or program folder"):
        app.compute({"mode": core.LOCK, "folder": str(src), "vault": "", "password": PW, "confirm": PW},
                    env={"ProgramFiles": str(tmp_path)}, log_n=10)
    with pytest.raises(InputError, match="whole user folder"):  # a folder that holds someone's user folder
        app.compute({"mode": core.LOCK, "folder": str(tmp_path), "vault": "", "password": PW, "confirm": PW},
                    env={"USERPROFILE": str(tmp_path / "Users" / "Ali")}, log_n=10)


def test_originals_are_deleted_only_when_asked_and_verified(tmp_path, monkeypatch):
    src = tmp_path / "Photos"
    (src / "eid").mkdir(parents=True)
    (src / "eid" / "a.jpg").write_bytes(b"A" * 100)
    (src / "b.jpg").write_bytes(b"B" * 100)
    q = app.confirm({"mode": core.LOCK, "folder": str(src), "vault": "", "password": PW, "confirm": PW,
                     "delete": True}, env=ENV)
    assert "2 file(s)" in q and "DELETE" in q
    assert app.confirm({"mode": core.LOCK, "folder": str(src), "delete": False}, env=ENV) is None
    # the vault does not check out: nothing is deleted
    monkeypatch.setattr(core, "verify", lambda res, pw: (False, "test"))
    r = run(folder=str(src), delete=True)
    assert dict(r.items)["Originals"].startswith("kept") and (src / "b.jpg").exists()
    monkeypatch.undo()
    # checked: the originals go, the chosen folder itself stays (empty), the vault opens to the same bytes
    r = run(folder=str(src), delete=True)
    assert dict(r.items)["Originals"] == "2 deleted"
    assert src.is_dir() and list(src.iterdir()) == []
    r = run(mode=core.UNLOCK, vault=dict(r.items)["Vault saved as"], folder=str(tmp_path))
    out = Path(dict(r.items)["Unlocked into"])
    assert (out / "eid" / "a.jpg").read_bytes() == b"A" * 100 and (out / "b.jpg").read_bytes() == b"B" * 100


def test_a_file_changed_after_locking_is_kept(tmp_path):
    src = tmp_path / "work"
    src.mkdir()
    (src / "draft.txt").write_bytes(b"version 1")
    plan = core.plan_folder(src)
    res = core.lock(plan, tmp_path / "work.vault", PW, log_n=10)
    assert core.verify(res, PW)[0]
    (src / "draft.txt").write_bytes(b"version 2, longer")
    deleted, kept = core.delete_originals(plan, res)
    assert deleted == 0 and kept == [("draft.txt", "changed after it was locked, kept")]
    assert (src / "draft.txt").read_bytes() == b"version 2, longer"


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="needs symlinks")
def test_links_are_not_followed_and_crafted_names_are_refused(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "other.txt").write_bytes(b"not mine")
    src = tmp_path / "mine"
    src.mkdir()
    (src / "keep.txt").write_bytes(b"k")
    try:
        os.symlink(outside, src / "link", target_is_directory=True)
    except OSError:
        pytest.skip("cannot make links here")
    plan = core.plan_folder(src)
    assert [rel for _, rel in plan.files] == ["keep.txt"] and plan.stats.links == 1
    # two names that differ only in case could not both come back on Windows: the second is reported, not stored.
    # Only a case-sensitive folder (Linux) can hold both; on Windows "KEEP.txt" is the same file as "keep.txt".
    if not (src / "KEEP.txt").exists():
        (src / "KEEP.txt").write_bytes(b"K")
        r = run(folder=str(src))
        assert dict(r.items)["Files locked"] == "1 of 2"
        assert [row[2] for row in r.rows if row[0] == "keep.txt"] == ["NOT LOCKED: this name cannot be made on Windows"]
    # a vault (made with the right password) that names a path outside the folder is refused, nothing written
    vault = tmp_path / "evil.vault"
    salt, prefix = b"s" * 16, b"p" * 7
    header = core.HEADER.pack(core.MAGIC, 1, 10, 8, 1, salt, prefix, 1024)
    with open(vault, "wb") as f:
        w = core.SealedWriter(f, core.derive_key(PW, salt, 10, 8, 1), header, prefix, 1024)
        w.write(b"F" + struct.pack(">H", 11) + b"../evil.txt" + struct.pack(">QQ", 1, 0) + b"!" + b"E" + struct.pack(">II", 1, 0))
        w.close()
    with pytest.raises(InputError, match="cannot be made safely"):
        run(mode=core.UNLOCK, vault=str(vault), folder=str(tmp_path / "mine"))
    assert not (tmp_path / "evil.txt").exists() and not (tmp_path / "mine" / "evil").exists()
