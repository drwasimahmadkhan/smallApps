"""Password Manager (local) core: website and app logins kept in one encrypted vault file on this PC.

The vault is a small JSON document: {"app", "version", "kdf": {scrypt log2(N), r, p, salt}, "nonce", "data"}.
"data" is the list of logins (JSON, UTF-8) sealed with AES-256-GCM under a 256-bit key made from the master
password with scrypt (N = 2^17, r = 8, p = 1, a 16-byte random salt). The header is bound into the seal as
associated data, so a wrong master password, a changed byte or a swapped header all make opening fail instead
of showing wrong logins. Every save uses a fresh random 12-byte nonce; a new master password gets a new salt.

The master password is never written anywhere, and no plain-text copy of the vault is ever written: logins
are only decrypted in memory. Saving writes a temporary file, opens it again with the password to prove it is
good, keeps the previous vault as "<name>.bak" and only then puts the new file in place (os.replace).
"""
from __future__ import annotations

import base64
import binascii
import json
import os
import secrets
import string
from datetime import datetime
from pathlib import Path

from smallapps_win.spec import Result, fail, number

APP_ID = "smallapps-password-vault"
VERSION = 1
LOG_N, R, P = 17, 8, 1
MIN_MASTER, MAX_SECRET = 10, 1024
MAX_FILE = 20 * 1024 * 1024
MAX_ENTRIES = 5000
MAX_FIELD = 200
MAX_NOTES = 5000
VAULT_TYPES = [("Password vault", "*.svault"), ("All files", "*.*")]
LIST, SHOW, SAVE, DELETE, SEARCH, CHECK, NEWPW = (
    "List my logins", "Show a login", "Add or change a login", "Delete a login", "Search logins",
    "Check for weak or reused passwords", "Change the master password")
ACTIONS = [LIST, SHOW, SAVE, DELETE, SEARCH, CHECK, NEWPW]
SYMBOLS = "!@#$%^&*()-_=+[]{};:,.?/"
LOOKALIKE = set("O0Il1|")


# ---------- sealing and opening ----------

def b64(b: bytes) -> str:
    return base64.b64encode(b).decode("ascii")


def unb64(s, what: str) -> bytes:
    try:
        return base64.b64decode(str(s), validate=True)
    except (binascii.Error, ValueError):
        fail(f"The vault file is damaged ({what} is not readable).")


def _key(password: str, salt: bytes, log_n: int, r: int, p: int) -> bytes:
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

    try:
        return Scrypt(salt=salt, length=32, n=1 << log_n, r=r, p=p).derive(password.encode("utf-8"))
    except MemoryError:
        fail("Not enough free memory to work out the key. Close some programs and try again.")


def secret_text(value, label: str, *, new: bool = False, minimum: int = MIN_MASTER) -> str:
    """A password as typed: kept exactly (spaces count), but refused when empty, broken or too long."""
    try:
        pw = str(value or "").encode("utf-16", "surrogatepass").decode("utf-16")
    except UnicodeDecodeError:
        fail(f"The {label.lower()} has a broken character in it. Retype it.")
    if not pw:
        fail(f"Type the {label.lower()}.")
    if len(pw) > MAX_SECRET:
        fail(f"The {label.lower()} is too long (at most {MAX_SECRET} characters).")
    if "\n" in pw or "\r" in pw:
        fail(f"The {label.lower()} cannot contain a line break.")
    if new and len(pw) < minimum:
        fail(f"Use a {label.lower()} of at least {minimum} characters. A long phrase of ordinary words is easy "
             "to remember and hard to guess.")
    return pw


def vault_path(value, must_exist: bool) -> Path:
    t = str(value or "").strip().strip('"')
    if not t:
        fail("Choose the vault file (type a new name ending in .svault to start one).")
    p = Path(t)
    if p.suffix.lower() != ".svault":
        fail(f"{p.name} is not a vault file. Give it a name ending in .svault.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a vault file.")
    if must_exist and not p.is_file():
        fail(f"There is no vault at {p} yet. Choose \"{SAVE}\" to start one with your first login.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return p


def _header(doc: dict) -> bytes:
    k = doc["kdf"]
    return json.dumps({"app": doc["app"], "version": doc["version"], "kdf": {"name": "scrypt", "log_n": k["log_n"],
                       "r": k["r"], "p": k["p"], "salt": k["salt"]}, "nonce": doc["nonce"]},
                      sort_keys=True, separators=(",", ":")).encode("utf-8")


def seal(entries: list[dict], password: str, salt: bytes | None = None, log_n: int | None = None) -> bytes:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    log_n = LOG_N if log_n is None else log_n
    salt = salt or os.urandom(16)
    doc = {"app": APP_ID, "version": VERSION, "kdf": {"name": "scrypt", "log_n": log_n, "r": R, "p": P,
                                                      "salt": b64(salt)}, "nonce": b64(os.urandom(12))}
    body = json.dumps({"logins": entries}, ensure_ascii=False).encode("utf-8")
    doc["data"] = b64(AESGCM(_key(password, salt, log_n, R, P)).encrypt(unb64(doc["nonce"], "nonce"), body,
                                                                         _header(doc)))
    return (json.dumps(doc, indent=1) + "\n").encode("ascii")


FIELDS = ("site", "username", "password", "url", "notes", "created", "updated")


def open_vault(raw: bytes, password: str) -> tuple[list[dict], bytes, int]:
    """(logins, salt, log_n) from the bytes of a vault file."""
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    try:
        doc = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError):
        fail("This is not a vault made by Password Manager (local), or it is damaged.")
    if not isinstance(doc, dict) or doc.get("app") != APP_ID:
        fail("This is not a vault made by Password Manager (local).")
    if doc.get("version") != VERSION:
        fail(f"This vault uses format version {doc.get('version')}, which this version of the app cannot open.")
    k = doc.get("kdf")
    try:
        log_n, r, p = int(k["log_n"]), int(k["r"]), int(k["p"])
        salt, nonce, data = unb64(k["salt"], "salt"), unb64(doc["nonce"], "nonce"), unb64(doc["data"], "data")
    except (TypeError, KeyError, ValueError):
        fail("The vault file is damaged (its header is incomplete).")
    if not (10 <= log_n <= 20 and 1 <= r <= 16 and 1 <= p <= 4 and 128 * r * (1 << log_n) <= 1 << 28) \
            or len(salt) < 16 or len(nonce) != 12:
        fail("The vault file is damaged (its header has been changed).")
    try:
        plain = AESGCM(_key(password, salt, log_n, r, p)).decrypt(nonce, data, _header(doc))
    except InvalidTag:
        fail("Wrong master password, or the vault file has been changed or damaged.")
    try:
        entries = json.loads(plain.decode("utf-8"))["logins"]
        assert isinstance(entries, list)
        for e in entries:
            assert isinstance(e, dict) and all(isinstance(e.get(f, ""), str) for f in FIELDS) and e.get("site")
    except (UnicodeDecodeError, ValueError, KeyError, TypeError, AssertionError):
        fail("The logins inside the vault are damaged.")
    return entries, salt, log_n


def read_vault(path: Path, password: str) -> tuple[list[dict], bytes, int]:
    try:
        if path.stat().st_size > MAX_FILE:
            fail(f"{path.name} is too large to be a vault file.")
        raw = path.read_bytes()
    except PermissionError:
        fail(f"{path.name} is open in another program or cannot be read. Close it and try again.")
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    return open_vault(raw, password)


def write_vault(path: Path, entries: list[dict], password: str, salt: bytes | None = None,
                log_n: int | None = None, backup_new: bool = False) -> None:
    """Save safely: temporary file, proven to open, previous vault kept as .bak, then put in place.

    backup_new=True (after a master-password change) writes the .bak from the NEW vault, so no copy that
    opens with the old master password is left under the backup name."""
    data = seal(entries, password, salt, log_n)
    if len(data) > MAX_FILE:
        fail("The vault would grow larger than 20 MB. Start a second vault for the rest.")
    tmp = path.with_name(path.name + ".part")
    bak = path.with_name(path.name + ".bak")
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        open_vault(tmp.read_bytes(), password)   # prove the new file opens before it replaces the old one
        if path.exists() and not backup_new:
            bak.write_bytes(path.read_bytes())
        os.replace(tmp, path)
        if backup_new:
            bak.write_bytes(data)
    except PermissionError:
        fail(f"{path.name} is open in another program or is read-only. Close it and try again.")
    except OSError as e:
        fail(f"Could not save {path.name} ({e.strerror or e}). The old vault is unchanged.")
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


# ---------- the logins ----------

def field(value, label: str, *, required: bool = False, max_len: int = MAX_FIELD) -> str:
    t = " ".join(str(value or "").split())
    if required and not t:
        fail(f"Type the {label.lower()}.")
    if len(t) > max_len:
        fail(f"The {label.lower()} is too long (at most {max_len} characters).")
    return t


def url_of(value) -> str:
    u = field(value, "Web address")
    if u and not (u.lower().startswith(("http://", "https://")) or "." in u) or " " in u:
        fail("The web address should look like https://example.com (or leave it empty).")
    return u


def notes_of(value) -> str:
    t = str(value or "").replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    try:
        t.encode("utf-16", "surrogatepass").decode("utf-16")
    except UnicodeDecodeError:
        fail("The notes have a broken character in them. Retype that part.")
    if len(t) > MAX_NOTES:
        fail(f"The notes are too long (at most {MAX_NOTES:,} characters).")
    return t


def generate(length: int, symbols: bool = True, rng=secrets) -> str:
    """A random password with at least one lower-case letter, capital, digit (and symbol), without
    look-alike characters (O 0 I l 1 |). Uses the operating system's secure random numbers."""
    if not 8 <= length <= 128:
        fail("Generated passwords can be 8 to 128 characters long.")
    groups = [string.ascii_lowercase, string.ascii_uppercase, string.digits] + ([SYMBOLS] if symbols else [])
    groups = ["".join(c for c in g if c not in LOOKALIKE) for g in groups]
    alphabet = "".join(groups)
    while True:
        pw = "".join(rng.choice(alphabet) for _ in range(length))
        if all(any(c in g for c in pw) for g in groups):
            return pw


def strength(pw: str) -> tuple[str, list[str]]:
    """('Strong' / 'OK' / 'Weak', reasons). A rough guide based on length and character kinds."""
    kinds = sum(bool(any(t(c) for c in pw)) for t in (str.islower, str.isupper, str.isdigit,
                                                     lambda c: not c.isalnum()))
    why = []
    if len(pw) < 10:
        why.append(f"only {len(pw)} characters")
    if kinds == 1:
        why.append("one kind of character")
    low = pw.casefold()
    common = ("password", "123456", "qwerty", "abc123", "pakistan", "iloveyou", "admin", "welcome", "111111")
    if any(c in low for c in common):
        why.append("contains a very common password")
    if len(set(pw)) <= 2 and len(pw) > 0:
        why.append("repeats one or two characters")
    if why:
        return "Weak", why
    if len(pw) >= 14 or (len(pw) >= 12 and kinds >= 3):
        return "Strong", []
    return "OK", ["12 or more characters with mixed kinds would be stronger"]


def label(e: dict) -> str:
    return f"{e['site']} ({e['username']})" if e.get("username") else e["site"]


def find(entries: list[dict], site: str, username: str) -> list[int]:
    s, u = site.casefold(), username.casefold()
    hits = [i for i, e in enumerate(entries) if e["site"].casefold() == s]
    if username:
        hits = [i for i in hits if e_user(entries[i]) == u]
    return hits  # without a user name: every login for the site (the caller asks for the name if there are two)


def e_user(e: dict) -> str:
    return e.get("username", "").casefold()


def need_one(entries: list[dict], site: str, username: str) -> int:
    import difflib

    hits = find(entries, site, username)
    if len(hits) == 1:
        return hits[0]
    if len(hits) > 1:
        fail(f"There are {len(hits)} logins for {site}: " + ", ".join(entries[i].get("username") or "(no user name)"
                                                                   for i in hits) + ". Type the user name too.")
    close = difflib.get_close_matches(site.casefold(), sorted({e["site"].casefold() for e in entries}), n=3, cutoff=0.6)
    names = sorted({e["site"] for e in entries if e["site"].casefold() in close})
    who = f" with the user name {username}" if username else ""
    fail(f"There is no login for \"{site}\"{who}.{' Did you mean ' + ', '.join(names) + '?' if names else ''}")


def table(entries: list[dict]) -> tuple[list[str], list[list]]:
    order = sorted(entries, key=lambda e: (e["site"].casefold(), e_user(e)))
    return ["Site or app", "User name", "Web address", "Last changed"], \
        [[e["site"], e.get("username", ""), e.get("url", ""), e.get("updated", "")] for e in order]


def summary(path: Path, entries: list[dict], note: str) -> Result:
    cols, rows = table(entries)
    weak = sum(strength(e["password"])[0] == "Weak" for e in entries)
    return Result(items=[("Logins", str(len(entries))), ("Vault", path.name),
                         ("Weak passwords", str(weak)),
                         ("Locked with", "AES-256-GCM, scrypt key from the master password")],
                  columns=cols, rows=rows, note=note)


def audit(entries: list[dict]) -> tuple[list[list], int, int]:
    uses: dict[str, list[str]] = {}
    for e in entries:
        uses.setdefault(e["password"], []).append(label(e))
    rows, weak, reused = [], 0, 0
    for e in sorted(entries, key=lambda e: (e["site"].casefold(), e_user(e))):
        grade, why = strength(e["password"])
        others = [x for x in uses[e["password"]] if x != label(e)]
        if others:
            reused += 1
            why = why + ["same password as " + ", ".join(others)]
        if grade == "Weak":
            weak += 1
        if grade != "Strong" or others:
            rows.append([e["site"], e.get("username", ""), grade, len(e["password"]), "; ".join(why)])
    return rows, weak, reused


def run(v: dict, now: datetime) -> Result:
    action = v.get("action") or LIST
    if action not in ACTIONS:
        fail("Choose what to do.")
    path = vault_path(v.get("file"), must_exist=action != SAVE)
    stamp = now.strftime("%Y-%m-%d %H:%M")
    if not path.exists():  # only when adding the first login
        pw = secret_text(v.get("master"), "Master password", new=True)
        if pw != str(v.get("master2") or ""):
            fail("To start a new vault, type the same master password again in the second master password box.")
        entry = new_entry(v, stamp, stamp)
        write_vault(path, [entry], pw)
        res = summary(path, [entry], f"Made the vault {path.name} with your first login. Nobody can open it "
                                      "without the master password, and a lost master password cannot be "
                                      "recovered. Keep a copy of the vault file on a USB drive.")
        if v.get("generate") and not str(v.get("password") or ""):
            res.items.insert(0, ("New password (copy it to the site)", entry["password"]))
        return res
    pw = secret_text(v.get("master"), "Master password")
    entries, salt, log_n = read_vault(path, pw)
    site = field(v.get("site"), "Site or app")
    user = field(v.get("username"), "User name")
    if action == LIST:
        return summary(path, entries, f"Choose \"{SHOW}\" and type the site to see its password.")
    if action == SHOW:
        if not site:
            fail("Type the site or app whose login you want to see.")
        e = entries[need_one(entries, site, user)]
        grade, why = strength(e["password"])
        items = [("Password", e["password"]), ("Site or app", e["site"]), ("User name", e.get("username", "")),
                 ("Web address", e.get("url", "")), ("Strength", grade + (f" ({'; '.join(why)})" if why else "")),
                 ("Last changed", e.get("updated", ""))]
        return Result(items=items, text=e.get("notes") or None,
                      note="The password is shown on screen. Clear the result (Reset and run List) and empty the "
                           "clipboard when you leave the computer.")
    if action == SEARCH:
        terms = [t.casefold() for t in str(v.get("words") or "").split()]
        if not terms:
            fail("Type the words to search for.")
        if len(terms) > 20:
            fail("Use at most 20 search words.")
        hits = [e for e in entries if all(t in " ".join((e["site"], e.get("username", ""), e.get("url", ""),
                                                         e.get("notes", ""))).casefold() for t in terms)]
        cols, rows = table(hits)
        return Result(items=[("Logins found", f"{len(hits)} of {len(entries)}"), ("Searched for", " ".join(terms)),
                             ("Vault", path.name)], columns=cols, rows=rows,
                      note="Searches the site, user name, web address and notes (never the passwords).")
    if action == CHECK:
        rows, weak, reused = audit(entries)
        return Result(items=[("Logins to fix", str(len(rows))), ("Weak passwords", str(weak)),
                             ("Passwords used more than once", str(reused)), ("Logins checked", str(len(entries)))],
                      columns=["Site or app", "User name", "Strength", "Length", "Why"], rows=rows,
                      note="A rough guide from length, kinds of characters and common passwords. Change a reused "
                           "password first: one leak then opens every site that shares it.")
    if action == SAVE:
        site = field(v.get("site"), "Site or app", required=True)
        hits = find(entries, site, user)
        if len(hits) > 1:
            fail(f"There are {len(hits)} logins for {site}. Type the user name too.")
        if hits:
            at, old = hits[0], entries[hits[0]]
            if not v.get("replace"):
                fail(f"There is already a login for {label(old)}. Tick \"Replace the login with this site and user "
                     "name\" to change it.")
            entries[at] = new_entry(v, old.get("created", stamp), stamp, keep=old)
            msg = f"Changed the login for {label(entries[at])}."
        else:
            if len(entries) >= MAX_ENTRIES:
                fail(f"This vault already holds {MAX_ENTRIES} logins. Start a second vault.")
            entries.append(new_entry(v, stamp, stamp))
            at = len(entries) - 1
            msg = f"Added the login for {label(entries[at])}."
        write_vault(path, entries, pw, salt, log_n)
        res = summary(path, entries, msg + f" The previous vault is kept as {path.name}.bak (same master password).")
        if v.get("generate") and not str(v.get("password") or ""):
            res.items.insert(0, ("New password (copy it to the site)", entries[at]["password"]))
        return res
    if action == DELETE:
        if not site:
            fail("Type the site or app of the login to delete.")
        i = need_one(entries, site, user)
        if not v.get("sure"):
            fail(f"Tick \"Yes, delete it\" to delete the login for {label(entries[i])}.")
        gone = entries.pop(i)
        write_vault(path, entries, pw, salt, log_n)
        return summary(path, entries, f"Deleted the login for {label(gone)}. Until the next save it is still in "
                                      f"{path.name}.bak (same master password).")
    new = secret_text(v.get("master2"), "New master password", new=True)
    if new == pw:
        fail("The new master password is the same as the old one.")
    if new != str(v.get("master3") or ""):
        fail("Type the new master password twice: the two new master passwords do not match.")
    write_vault(path, entries, new, backup_new=True)
    return summary(path, entries, f"The master password is changed, and {path.name}.bak now opens with the new one "
                                  "too. Copies of the vault you made earlier (USB drive, cloud) still open with the "
                                  "old master password: replace them with the new file.")


def new_entry(v: dict, created: str, updated: str, keep: dict | None = None) -> dict:
    site = field(v.get("site"), "Site or app", required=True)
    if site[:1] in "=+-@":
        fail("The site name cannot start with =, +, - or @.")
    typed = str(v.get("password") or "")
    if typed:
        pw = secret_text(typed, "Password", minimum=1)
    elif v.get("generate"):
        pw = generate(int(number(v.get("length") or 20, "Generated password length", minimum=8, maximum=128,
                                 integer=True)), symbols=bool(v.get("symbols", True)))
    elif keep:
        pw = keep["password"]          # changing other details keeps the saved password
    else:
        fail("Type the password for this login, or tick \"Make a strong password for me\".")
    return {"site": site, "username": field(v.get("username"), "User name"), "password": pw,
            "url": url_of(v.get("url")), "notes": notes_of(v.get("notes")), "created": created, "updated": updated}


def confirm(v: dict) -> str | None:
    if v.get("action") == DELETE and v.get("sure"):
        return f"Delete the login for \"{' '.join(str(v.get('site') or '').split())}\" from the vault?"
    if v.get("action") == NEWPW:
        return "Change the master password? Without the new master password the vault cannot be opened."
    return None
