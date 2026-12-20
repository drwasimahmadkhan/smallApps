import json
import random
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

NOW = datetime(2026, 12, 17, 10, 30)
MASTER = "chai at 4 pm daily"


@pytest.fixture(autouse=True)
def quick_key(monkeypatch):
    monkeypatch.setattr(core, "LOG_N", 10)   # the app uses 2^17; tests keep scrypt small so they run fast


def form(path, **kw):
    v = {"file": str(path), "master": MASTER, "action": core.LIST, "site": "", "username": "", "password": "",
         "generate": False, "length": 20, "symbols": True, "url": "", "notes": "", "replace": False, "sure": False,
         "words": "", "master2": "", "master3": ""}
    v.update(kw)
    return v


def vault(tmp_path):
    p = tmp_path / "my vault.svault"
    core.run(form(p, action=core.SAVE, site="Gmail", username="ali.raza@gmail.com", password="Kh@nsahib-2024!",
                  url="https://mail.google.com", notes="Recovery phone 0300-1234567", master2=MASTER), NOW)
    core.run(form(p, action=core.SAVE, site="Daraz", username="ali", password="password123"), NOW)
    core.run(form(p, action=core.SAVE, site="HBL Mobile", username="aliraza", password="password123"), NOW)
    return p


def test_vault_is_encrypted_and_shows_a_login(tmp_path):
    p = vault(tmp_path)
    raw = p.read_bytes()
    for secret in (b"Kh@nsahib", b"Gmail", b"ali.raza", b"0300-1234567", MASTER.encode()):
        assert secret not in raw                    # nothing readable on disk, the master password least of all
    doc = json.loads(raw)
    assert doc["app"] == "smallapps-password-vault" and doc["kdf"]["name"] == "scrypt"
    assert len(core.unb64(doc["kdf"]["salt"], "s")) == 16 and len(core.unb64(doc["nonce"], "n")) == 12
    r = core.run(form(p, action=core.SHOW, site="gmail"), NOW)
    d = dict(r.items)
    assert d["Password"] == "Kh@nsahib-2024!" and d["User name"] == "ali.raza@gmail.com"
    assert d["Strength"] == "Strong" and r.text == "Recovery phone 0300-1234567"
    r = core.run(form(p), NOW)
    assert dict(r.items)["Logins"] == "3" and dict(r.items)["Weak passwords"] == "2"
    assert [row[0] for row in r.rows] == ["Daraz", "Gmail", "HBL Mobile"]          # A to Z, no passwords shown
    assert all("password123" not in map(str, row) for row in r.rows)


def test_weak_and_reused_passwords_are_found(tmp_path):
    # worked out by hand from the rules: under 10 characters, one kind of character or a common password = weak
    assert core.strength("password123") == ("Weak", ["contains a very common password"])
    assert core.strength("abcdefghij") == ("Weak", ["one kind of character"])
    assert core.strength("Tr0ub4dor&3x!")[0] == "Strong"           # 13 characters, 4 kinds
    assert core.strength("Abcdefgh12")[0] == "OK"                   # 10 characters, 3 kinds
    p = vault(tmp_path)
    r = core.run(form(p, action=core.CHECK), NOW)
    assert dict(r.items)["Logins to fix"] == "2" and dict(r.items)["Passwords used more than once"] == "2"
    assert r.rows[0][:4] == ["Daraz", "ali", "Weak", 11]
    assert "same password as HBL Mobile (aliraza)" in r.rows[0][4]


def test_generated_password_change_and_delete(tmp_path):
    rng = random.Random(7)
    for n in (8, 20, 64):
        pw = core.generate(n, rng=rng)
        assert len(pw) == n and not set(pw) & core.LOOKALIKE
        assert any(c.islower() for c in pw) and any(c.isupper() for c in pw) and any(c.isdigit() for c in pw)
        assert any(c in core.SYMBOLS for c in pw)
    assert all(c.isalnum() for c in core.generate(30, symbols=False, rng=rng))
    p = vault(tmp_path)
    with pytest.raises(InputError, match="already a login"):
        core.run(form(p, action=core.SAVE, site="DARAZ", username="ALI", password="x"), NOW)
    r = core.run(form(p, action=core.SAVE, site="Daraz", replace=True, generate=True, length=24),
                 datetime(2026, 12, 18, 9, 0))
    made = dict(r.items)["New password (copy it to the site)"]
    assert len(made) == 24
    r = core.run(form(p, action=core.SHOW, site="Daraz"), NOW)
    assert dict(r.items)["Password"] == made and dict(r.items)["Last changed"] == "2026-12-18 09:00"
    r = core.run(form(p, action=core.SEARCH, words="google"), NOW)
    assert [row[0] for row in r.rows] == ["Gmail"]                  # found by its web address
    with pytest.raises(InputError, match="Tick"):
        core.run(form(p, action=core.DELETE, site="Daraz"), NOW)
    r = core.run(form(p, action=core.DELETE, site="Daraz", sure=True), NOW)
    assert dict(r.items)["Logins"] == "2"
    old, _, _ = core.open_vault((tmp_path / "my vault.svault.bak").read_bytes(), MASTER)
    assert sorted(e["site"] for e in old) == ["Daraz", "Gmail", "HBL Mobile"]   # .bak is the vault before the delete
    assert "Delete the login" in core.confirm(form(p, action=core.DELETE, site="Daraz", sure=True))


def test_change_master_password_leaves_no_old_backup(tmp_path):
    p = vault(tmp_path)
    new = "a different long phrase"
    core.run(form(p, action=core.NEWPW, master2=new, master3=new), NOW)
    with pytest.raises(InputError, match="Wrong master password"):
        core.run(form(p), NOW)
    assert dict(core.run(form(p, master=new), NOW).items)["Logins"] == "3"
    with pytest.raises(InputError, match="Wrong master password"):           # the .bak no longer opens with the old one
        core.open_vault((tmp_path / "my vault.svault.bak").read_bytes(), MASTER)
    assert len(core.open_vault((tmp_path / "my vault.svault.bak").read_bytes(), new)[0]) == 3


def test_bad_input_and_tampering_are_refused(tmp_path):
    p = tmp_path / "v.svault"
    with pytest.raises(InputError, match="at least 10"):
        core.run(form(p, action=core.SAVE, master="short", master2="short", site="a", password="b"), NOW)
    with pytest.raises(InputError, match="same master password again"):
        core.run(form(p, action=core.SAVE, site="a", password="b", master2="something else"), NOW)
    with pytest.raises(InputError, match="no vault"):
        core.run(form(p), NOW)
    with pytest.raises(InputError, match=".svault"):
        core.run(form(tmp_path / "v.txt"), NOW)
    with pytest.raises(InputError, match="Type the password"):
        core.run(form(p, action=core.SAVE, site="a", master2=MASTER), NOW)
    assert not p.exists()
    p = vault(tmp_path)
    with pytest.raises(InputError, match="Wrong master password"):
        core.run(form(p, master="wrong master pw"), NOW)
    with pytest.raises(InputError, match="Did you mean Gmail"):
        core.run(form(p, action=core.SHOW, site="gmal"), NOW)
    with pytest.raises(InputError, match="valid number"):
        core.run(form(p, action=core.SAVE, site="New", generate=True, length="twenty"), NOW)
    with pytest.raises(InputError, match="at most 128"):
        core.run(form(p, action=core.SAVE, site="New", generate=True, length=500), NOW)
    with pytest.raises(InputError, match="do not match"):
        core.run(form(p, action=core.NEWPW, master2="new master pw 1", master3="new master pw 2"), NOW)
    doc = json.loads(p.read_bytes())
    doc["kdf"]["log_n"] = 11                        # a changed header must not open
    p.write_text(json.dumps(doc), encoding="ascii")
    with pytest.raises(InputError, match="Wrong master password, or the vault file has been changed"):
        core.run(form(p), NOW)
    p.write_bytes(b"hello")
    with pytest.raises(InputError, match="not a vault"):
        core.run(form(p), NOW)


def test_spec_marks_secrets_as_password_inputs():
    kinds = {i.id: i.type for i in app.SPEC["inputs"]}
    assert kinds["master"] == kinds["password"] == kinds["master2"] == kinds["master3"] == "password"
    assert app.SPEC["tagline"] == "Encrypted password vault on your PC"
