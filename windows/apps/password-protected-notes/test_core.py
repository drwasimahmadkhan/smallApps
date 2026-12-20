import json
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

NOW = datetime(2026, 12, 16, 22, 15)
PW = "correct horse 7"


@pytest.fixture(autouse=True)
def quick_key(monkeypatch):
    monkeypatch.setattr(core, "LOG_N", 10)   # the app uses 2^17; tests keep scrypt small so they run fast


def form(path, **kw):
    v = {"file": str(path), "password": PW, "action": core.LIST, "title": "", "text": "", "replace": False,
         "sure": False, "words": "", "confirm": "", "confirm2": ""}
    v.update(kw)
    return v


def notes_file(tmp_path):
    p = tmp_path / "my notes.snotes"
    core.run(form(p, action=core.SAVE, title="Bank locker", text="Locker no. 214\nKey with Ammi", confirm=PW), NOW)
    core.run(form(p, action=core.SAVE, title="Wi-Fi", text="Home: PTCL-5G\npassword: chai123 \u2615"),
             datetime(2026, 12, 17, 9, 0))
    return p


def test_file_is_encrypted_and_reads_back(tmp_path):
    p = notes_file(tmp_path)
    raw = p.read_bytes()
    assert b"Locker" not in raw and b"chai123" not in raw         # nothing readable on disk
    doc = json.loads(raw)
    assert doc["app"] == "smallapps-notes" and doc["kdf"]["name"] == "scrypt" and len(core.unb64(doc["nonce"], "n")) == 12
    r = core.run(form(p, action=core.READ, title="wi-fi"), NOW)
    assert r.text == "Home: PTCL-5G\npassword: chai123 \u2615"
    assert dict(r.items)["Created"] == "2026-12-17 09:00" and dict(r.items)["Words"] == "4"
    r = core.run(form(p), NOW)
    assert dict(r.items)["Notes"] == "2"
    assert [row[0] for row in r.rows] == ["Wi-Fi", "Bank locker"]     # newest change first
    assert r.rows[1] == ["Bank locker", "2026-12-16 22:15", 6, "Locker no. 214"]   # Locker no. 214 Key with Ammi


def test_change_delete_search_and_backup(tmp_path):
    p = notes_file(tmp_path)
    with pytest.raises(InputError, match="already a note"):
        core.run(form(p, action=core.SAVE, title="BANK LOCKER", text="new"), NOW)
    core.run(form(p, action=core.SAVE, title="bank locker", text="Locker no. 215", replace=True),
             datetime(2026, 12, 18, 8, 0))
    r = core.run(form(p, action=core.READ, title="Bank locker"), NOW)
    assert r.text == "Locker no. 215" and dict(r.items)["Created"] == "2026-12-16 22:15"
    assert dict(r.items)["Last changed"] == "2026-12-18 08:00"
    r = core.run(form(p, action=core.SEARCH, words="PTCL home"), NOW)
    assert [row[0] for row in r.rows] == ["Wi-Fi"] and dict(r.items)["Notes found"] == "1 of 2"
    with pytest.raises(InputError, match="Tick"):
        core.run(form(p, action=core.DELETE, title="Wi-Fi"), NOW)
    r = core.run(form(p, action=core.DELETE, title="Wi-Fi", sure=True), NOW)
    assert dict(r.items)["Notes"] == "1"
    old, _, _ = core.open_notes((tmp_path / "my notes.snotes.bak").read_bytes(), PW)
    assert [n["title"] for n in old] == ["Bank locker", "Wi-Fi"]    # the .bak is the file before the delete
    assert not (tmp_path / "my notes.snotes.part").exists()
    assert "Delete the note" in core.confirm(form(p, action=core.DELETE, title="Wi-Fi", sure=True))


def test_change_password(tmp_path):
    p = notes_file(tmp_path)
    new = "a much longer secret"
    core.run(form(p, action=core.NEWPW, confirm=new, confirm2=new), NOW)
    with pytest.raises(InputError, match="Wrong password"):
        core.run(form(p), NOW)
    r = core.run(form(p, password=new), NOW)
    assert dict(r.items)["Notes"] == "2"
    bak = (tmp_path / "my notes.snotes.bak").read_bytes()
    with pytest.raises(InputError, match="Wrong password"):
        core.open_notes(bak, PW)                     # the backup no longer opens with the old password
    notes, _, _ = core.open_notes(bak, new)          # ...but with the new one, and holds every note
    assert [n["title"] for n in notes] == ["Bank locker", "Wi-Fi"]
    assert sorted(f.name for f in tmp_path.iterdir()) == ["my notes.snotes", "my notes.snotes.bak"]


def test_password_change_removes_old_backup_if_it_cannot_be_rewritten(tmp_path, monkeypatch):
    p = notes_file(tmp_path)
    bak = tmp_path / "my notes.snotes.bak"
    assert bak.exists()
    real_write = Path.write_bytes

    def refuse_bak(self, data):
        if self.name.endswith(".bak"):
            raise PermissionError(13, "Access is denied")
        return real_write(self, data)

    monkeypatch.setattr(Path, "write_bytes", refuse_bak)
    new = "another long secret"
    r = core.run(form(p, action=core.NEWPW, confirm=new, confirm2=new), NOW)
    assert "was removed" in r.note
    assert not bak.exists()                          # no copy with the old password is left
    assert dict(core.run(form(p, password=new), NOW).items)["Notes"] == "2"


def test_bad_input_and_tampering_are_refused(tmp_path):
    p = tmp_path / "n.snotes"
    with pytest.raises(InputError, match="at least 8"):
        core.run(form(p, action=core.SAVE, password="short", confirm="short", title="a", text="b"), NOW)
    with pytest.raises(InputError, match="same password again"):
        core.run(form(p, action=core.SAVE, title="a", text="b", confirm="different pw"), NOW)
    with pytest.raises(InputError, match="no notes file"):
        core.run(form(p), NOW)
    with pytest.raises(InputError, match=".snotes"):
        core.run(form(tmp_path / "n.txt"), NOW)
    p = notes_file(tmp_path)
    with pytest.raises(InputError, match="Wrong password"):
        core.run(form(p, password="wrong password"), NOW)
    with pytest.raises(InputError, match="Did you mean Wi-Fi"):
        core.run(form(p, action=core.READ, title="wifi"), NOW)
    with pytest.raises(InputError, match="do not match"):
        core.run(form(p, action=core.NEWPW, confirm="new password 1", confirm2="new password 2"), NOW)
    with pytest.raises(InputError, match="Type the note's text"):
        core.run(form(p, action=core.SAVE, title="Empty", text=" \n "), NOW)
    doc = json.loads(p.read_bytes())
    doc["kdf"]["log_n"] = 11                        # a changed header must not open
    p.write_text(json.dumps(doc), encoding="ascii")
    with pytest.raises(InputError, match="Wrong password, or the notes file has been changed"):
        core.run(form(p), NOW)
    p.write_bytes(b"hello")
    with pytest.raises(InputError, match="not a notes file"):
        core.run(form(p), NOW)


def test_spec_matches_catalog():
    assert app.SPEC["name"] == "Password-protected Notes" and app.SPEC["tagline"] == "Encrypted notes file"
