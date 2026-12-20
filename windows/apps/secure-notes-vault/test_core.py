import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

NOW = datetime(2026, 12, 17, 10, 30)
MASTER = "lahore rain in july"


@pytest.fixture(autouse=True)
def quick_key(monkeypatch):
    monkeypatch.setattr(core, "LOG_N", 10)   # the app uses 2^17; tests keep scrypt small so they run fast


def form(path, **kw):
    v = {i.id: i.value for i in app.SPEC["inputs"]}
    v.update(file=str(path), master=MASTER)
    v.update(kw)
    return v


def run(path, when=NOW, **kw):
    return core.run(form(path, **kw), when)


@pytest.fixture
def vault(tmp_path):
    p = tmp_path / "notes.snv"
    run(p, action=core.SAVE, title="Bank lockers", text="Locker 214, key with Ammi\nBranch: Gulberg",
        notebook="Bank", tags="family, keys", master2=MASTER)
    run(p, action=core.SAVE, title="Wifi at shop", text="SSID ShopNet\nkey 7781-quiet-river", notebook="Work",
        pin=core.PIN, when=NOW + timedelta(minutes=1))
    run(p, action=core.SAVE, title="Gift ideas", text="Abu: watch\nSara: books", tags="family",
        when=NOW + timedelta(minutes=2))
    return p


def test_nothing_is_readable_on_disk_and_a_wrong_password_is_refused(vault):
    raw = vault.read_bytes()
    for secret in (b"Locker 214", b"Bank lockers", b"ShopNet", b"family", MASTER.encode()):
        assert secret not in raw
    doc = json.loads(raw)
    assert doc["app"] == "smallapps-secure-notes-vault" and doc["kdf"]["name"] == "scrypt"
    assert len(core.unb64(doc["kdf"]["salt"], "s")) == 16 and len(core.unb64(doc["nonce"], "n")) == 12
    with pytest.raises(InputError, match="Wrong master password"):
        run(vault, master="lahore rain in June")
    bad = bytearray(raw)
    i = raw.index(b'"data": "') + 20
    bad[i] = ord("A") if bad[i] != ord("A") else ord("B")              # one changed character in the sealed data
    vault.write_bytes(bytes(bad))
    with pytest.raises(InputError, match="changed or damaged"):
        run(vault)
    assert not list(vault.parent.glob("*.part"))


def test_notebooks_tags_pins_and_search(vault):
    res = run(vault)
    items = dict(res.items)
    assert items["Notes"] == "3" and items["Notebooks"] == "Bank, General, Work"
    # pinned first, then notebook A to Z
    assert [r[:4] for r in res.rows] == [["Wifi at shop", "Work", "", "yes"], ["Bank lockers", "Bank", "family, keys", ""],
                                         ["Gift ideas", "General", "family", ""]]
    assert [r[0] for r in run(vault, tags="family").rows] == ["Bank lockers", "Gift ideas"]
    assert [r[0] for r in run(vault, notebook="work").rows] == ["Wifi at shop"]
    found = run(vault, action=core.SEARCH, words="KEY gulberg")
    assert dict(found.items)["Notes found"] == "1 of 3" and found.rows[0][0] == "Bank lockers"
    read = run(vault, action=core.READ, title="bank LOCKERS")
    assert read.text == "Locker 214, key with Ammi\nBranch: Gulberg\n" and dict(read.items)["Tags"] == "family, keys"


def test_changes_keep_earlier_versions_that_can_be_restored(vault):
    t1, t2 = NOW + timedelta(hours=1), NOW + timedelta(hours=2)
    run(vault, t1, action=core.SAVE, title="Gift ideas", text="Abu: watch\nSara: books\nAmmi: shawl", replace=True)
    run(vault, t2, action=core.SAVE, title="Gift ideas", text="(all bought)", replace=True)
    h = run(vault, action=core.HISTORY, title="Gift ideas")
    assert [r[0] for r in h.rows] == [0, 1, 2]
    assert [r[4] for r in h.rows] == ["(all bought)", "Abu: watch", "Abu: watch"]
    assert [r[3] for r in h.rows] == [2, 6, 4]                         # words: current, version 1, version 2
    assert h.rows[0][1] == "2026-12-17 12:30" and h.rows[2][1] == "2026-12-17 10:32"
    res = run(vault, t2, action=core.RESTORE, title="Gift ideas", version=1)
    assert "Restored version 1" in res.note
    assert run(vault, action=core.READ, title="Gift ideas").text == "Abu: watch\nSara: books\nAmmi: shawl\n"
    assert run(vault, action=core.HISTORY, title="Gift ideas").rows[1][4] == "(all bought)"   # nothing lost
    assert dict(run(vault, action=core.READ, title="Gift ideas").items)["Tags"] == "family"   # empty box kept tags
    for k in range(12):                                                  # only the last 10 versions are kept
        run(vault, action=core.SAVE, title="Wifi at shop", text=f"key {k}", replace=True)
    assert dict(run(vault, action=core.HISTORY, title="Wifi at shop").items)["Earlier versions"] == "10"


def test_import_leaves_originals_and_password_change_leaves_no_old_copy(vault, tmp_path):
    a = tmp_path / "Gift ideas.txt"
    a.write_bytes("Eid: sweets for neighbours\r\n".encode("utf-16"))
    b = tmp_path / "cnic copy.md"
    b.write_text("Keep scan in drawer", encoding="utf-8")
    before = (a.read_bytes(), b.read_bytes())
    res = run(vault, action=core.IMPORT, import_files=f"{a};{b}")
    assert "Imported 2 file(s): Gift ideas (2), cnic copy" in res.note and "NOT changed or deleted" in res.note
    assert (a.read_bytes(), b.read_bytes()) == before
    assert run(vault, action=core.READ, title="Gift ideas (2)").text == "Eid: sweets for neighbours\n"
    assert dict(run(vault).items)["Notebooks"] == "Bank, General, Imported, Work"
    new = "a much longer new phrase"
    run(vault, action=core.NEWPW, master2=new, master3=new)
    with pytest.raises(InputError, match="Wrong master password"):
        run(vault)
    bak = vault.with_name(vault.name + ".bak")
    with pytest.raises(InputError, match="Wrong master password"):
        core.open_vault(bak.read_bytes(), MASTER)                     # the backup does not open with the old one
    assert len(core.open_vault(bak.read_bytes(), new)[0]) == 5
    assert dict(run(vault, master=new).items)["Notes"] == "5"


def test_bad_input_is_refused_with_a_reason(vault, tmp_path):
    fresh = tmp_path / "new.snv"
    with pytest.raises(InputError, match="at least 10 characters"):
        run(fresh, action=core.SAVE, title="x", text="y", master="short", master2="short")
    with pytest.raises(InputError, match="same master password again"):
        run(fresh, action=core.SAVE, title="x", text="y", master2="something else")
    with pytest.raises(InputError, match="not a notes vault"):
        run(tmp_path / "notes.txt")
    with pytest.raises(InputError, match="already a note called"):
        run(vault, action=core.SAVE, title="gift ideas", text="new")
    with pytest.raises(InputError, match="already says exactly this"):
        run(vault, action=core.SAVE, title="Gift ideas", text="Abu: watch\nSara: books", replace=True)
    with pytest.raises(InputError, match="Yes, delete it"):
        run(vault, action=core.DELETE, title="Gift ideas")
    with pytest.raises(InputError, match="no earlier versions"):
        run(vault, action=core.RESTORE, title="Gift ideas", version=1)
    with pytest.raises(InputError, match="Did you mean Gift ideas"):
        run(vault, action=core.READ, title="Gift idea")
    with pytest.raises(InputError, match="at most 10 tags"):
        run(vault, action=core.SAVE, title="t", text="x", tags=",".join(str(i) for i in range(11)))
    pic = tmp_path / "photo.txt"
    pic.write_bytes(b"\x89PNG\x00\x00")
    with pytest.raises(InputError, match="not a text file"):
        run(vault, action=core.IMPORT, import_files=str(pic))
    with pytest.raises(InputError, match="do not match"):
        run(vault, action=core.NEWPW, master2="another long phrase", master3="another long phrasE")
    assert not fresh.exists()
    deleted = run(vault, action=core.DELETE, title="Gift ideas", sure=True)
    assert dict(deleted.items)["Notes"] == "2"
