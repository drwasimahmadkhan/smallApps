"""Password-protected Notes core: titled notes kept in one encrypted file.

The file is a small JSON document: {"app", "version", "kdf": {scrypt log2(N), r, p, salt}, "nonce", "data"}.
"data" is the notes (JSON, UTF-8) sealed with AES-256-GCM under a key made from the password with scrypt
(N = 2^17, r = 8, p = 1). The header fields are bound into the seal as associated data, so a wrong password,
a changed byte or a swapped header all make opening fail instead of showing wrong notes. Each save uses a new
random nonce; a new password also gets a new salt.

Saving writes a temporary file next to the notes file, opens it again with the password to prove it is good,
copies the previous file to "<name>.bak" and only then puts the new file in place (os.replace), so a crash or
a full disk never leaves a half-written notes file. After a password change the .bak is replaced by a copy of
the NEW file, so no backup that opens with the old password is left behind. Notes are only ever decrypted in
memory.
"""
from __future__ import annotations

import base64
import binascii
import json
import os
import re
from datetime import datetime
from pathlib import Path

from smallapps_win.spec import Result, fail

APP_ID = "smallapps-notes"
VERSION = 1
LOG_N, R, P = 17, 8, 1
MIN_PASSWORD, MAX_PASSWORD = 8, 1024
MAX_FILE = 30 * 1024 * 1024
MAX_NOTE = 200_000
MAX_NOTES = 5000
MAX_TITLE = 100
NOTES_TYPES = [("Encrypted notes", "*.snotes"), ("All files", "*.*")]
LIST, READ, SAVE, DELETE, SEARCH, NEWPW = ("List my notes", "Read a note", "Add or change a note", "Delete a note",
                                           "Search notes", "Change the password")
ACTIONS = [LIST, READ, SAVE, DELETE, SEARCH, NEWPW]


def b64(b: bytes) -> str:
    return base64.b64encode(b).decode("ascii")


def unb64(s, what: str) -> bytes:
    try:
        return base64.b64decode(str(s), validate=True)
    except (binascii.Error, ValueError):
        fail(f"The notes file is damaged ({what} is not readable).")


def _key(password: str, salt: bytes, log_n: int, r: int, p: int) -> bytes:
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

    try:
        return Scrypt(salt=salt, length=32, n=1 << log_n, r=r, p=p).derive(password.encode("utf-8"))
    except MemoryError:
        fail("Not enough free memory to work out the key. Close some programs and try again.")


def password_text(value, label: str = "Password", new: bool = False) -> str:
    try:
        pw = str(value or "").encode("utf-16", "surrogatepass").decode("utf-16")
    except UnicodeDecodeError:
        fail(f"The {label.lower()} has a broken character in it. Retype it.")
    if not pw:
        fail(f"Type the {label.lower()}.")
    if len(pw) > MAX_PASSWORD:
        fail(f"The {label.lower()} is too long (at most {MAX_PASSWORD} characters).")
    if new and len(pw) < MIN_PASSWORD:
        fail(f"Use a {label.lower()} of at least {MIN_PASSWORD} characters.")
    return pw


def notes_path(value, must_exist: bool) -> Path:
    t = str(value or "").strip().strip('"')
    if not t:
        fail("Choose the notes file (type a new name ending in .snotes to start one).")
    p = Path(t)
    if p.suffix.lower() != ".snotes":
        fail(f"{p.name} is not a notes file. Give it a name ending in .snotes.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a notes file.")
    if must_exist and not p.is_file():
        fail(f"There is no notes file at {p} yet. Choose Add or change a note to start one.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return p


def _header(doc: dict) -> bytes:
    k = doc["kdf"]
    return json.dumps({"app": doc["app"], "version": doc["version"], "kdf": {"name": "scrypt", "log_n": k["log_n"],
                       "r": k["r"], "p": k["p"], "salt": k["salt"]}, "nonce": doc["nonce"]},
                      sort_keys=True, separators=(",", ":")).encode("utf-8")


def seal(notes: list[dict], password: str, salt: bytes | None = None, log_n: int | None = None) -> bytes:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    log_n = LOG_N if log_n is None else log_n
    salt = salt or os.urandom(16)
    doc = {"app": APP_ID, "version": VERSION, "kdf": {"name": "scrypt", "log_n": log_n, "r": R, "p": P,
                                                      "salt": b64(salt)}, "nonce": b64(os.urandom(12))}
    body = json.dumps({"notes": notes}, ensure_ascii=False).encode("utf-8")
    doc["data"] = b64(AESGCM(_key(password, salt, log_n, R, P)).encrypt(unb64(doc["nonce"], "nonce"), body,
                                                                         _header(doc)))
    return (json.dumps(doc, indent=1) + "\n").encode("ascii")


def open_notes(raw: bytes, password: str) -> tuple[list[dict], bytes, int]:
    """(notes, salt, log_n) from the bytes of a notes file."""
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    try:
        doc = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError):
        fail("This is not a notes file made by Password-protected Notes (or it is damaged).")
    if not isinstance(doc, dict) or doc.get("app") != APP_ID:
        fail("This is not a notes file made by Password-protected Notes.")
    if doc.get("version") != VERSION:
        fail(f"This notes file uses format version {doc.get('version')}, which this version of the app cannot open.")
    k = doc.get("kdf")
    try:
        log_n, r, p = int(k["log_n"]), int(k["r"]), int(k["p"])
        salt, nonce, data = unb64(k["salt"], "salt"), unb64(doc["nonce"], "nonce"), unb64(doc["data"], "data")
    except (TypeError, KeyError, ValueError):
        fail("The notes file is damaged (its header is incomplete).")
    if not (10 <= log_n <= 20 and 1 <= r <= 16 and 1 <= p <= 4 and 128 * r * (1 << log_n) <= 1 << 28) \
            or len(salt) < 16 or len(nonce) != 12:
        fail("The notes file is damaged (its header has been changed).")
    try:
        plain = AESGCM(_key(password, salt, log_n, r, p)).decrypt(nonce, data, _header(doc))
    except InvalidTag:
        fail("Wrong password, or the notes file has been changed or damaged.")
    try:
        notes = json.loads(plain.decode("utf-8"))["notes"]
        assert isinstance(notes, list) and all(isinstance(n, dict) and isinstance(n.get("title"), str)
                                               and isinstance(n.get("text"), str) for n in notes)
    except (UnicodeDecodeError, ValueError, KeyError, TypeError, AssertionError):
        fail("The notes inside the file are damaged.")
    return notes, salt, log_n


def read_file(path: Path, password: str) -> tuple[list[dict], bytes, int]:
    try:
        if path.stat().st_size > MAX_FILE:
            fail(f"{path.name} is too large to be a notes file.")
        raw = path.read_bytes()
    except PermissionError:
        fail(f"{path.name} is open in another program or cannot be read. Close it and try again.")
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    return open_notes(raw, password)


def write_file(path: Path, notes: list[dict], password: str, salt: bytes | None = None,
               log_n: int | None = None, backup_new: bool = False) -> bool:
    """Save safely (see the top of this file). Returns True when a .bak copy of the old file was made.

    backup_new=True (after a password change) writes the .bak from the NEW file instead, so no copy that opens
    with the old password is left under the backup name. Returns False if that copy could not be written; the
    old .bak is then removed (or, if even that fails, an error says to delete it)."""
    data = seal(notes, password, salt, log_n)
    if len(data) > MAX_FILE:
        fail("The notes would make the file larger than 30 MB. Move some notes to a second file.")
    tmp = path.with_name(path.name + ".part")
    bak = path.with_name(path.name + ".bak")
    made_bak = False
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        open_notes(tmp.read_bytes(), password)   # prove the new file opens before it replaces the old one
        if path.exists() and not backup_new:
            bak.write_bytes(path.read_bytes())
            made_bak = True
        os.replace(tmp, path)
        if backup_new:
            made_bak = _reseal_backup(bak, data)
    except PermissionError:
        fail(f"{path.name} is open in another program or is read-only. Close it and try again.")
    except OSError as e:
        fail(f"Could not save {path.name} ({e.strerror or e}). The old file is unchanged.")
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass
    return made_bak


def _reseal_backup(bak: Path, data: bytes) -> bool:
    """Put the new file's bytes in the .bak (after a password change). If that cannot be written, remove the
    old .bak so it cannot be opened with the old password; if even that fails, say so plainly."""
    try:
        bak.write_bytes(data)
        return True
    except OSError:
        pass
    try:
        bak.unlink(missing_ok=True)
    except OSError:
        fail(f"The password is changed, but {bak.name} could not be replaced and still opens with the OLD "
             "password. Delete it yourself.")
    return False


def title_of(value) -> str:
    t = " ".join(str(value or "").split())
    if not t:
        fail("Type the note's title.")
    if len(t) > MAX_TITLE:
        fail(f"The title is too long (at most {MAX_TITLE} characters).")
    return t


def body_of(value) -> str:
    t = str(value or "").replace("\r\n", "\n").replace("\r", "\n")
    try:
        t = t.encode("utf-16", "surrogatepass").decode("utf-16")
    except UnicodeDecodeError:
        fail("The note has a broken character in it (half of an emoji?). Retype that part.")
    t = t.strip("\n")
    if not t.strip():
        fail("Type the note's text.")
    if len(t) > MAX_NOTE:
        fail(f"The note is too long (at most {MAX_NOTE:,} characters).")
    return t


def find(notes: list[dict], title: str) -> int | None:
    k = title.casefold()
    return next((i for i, n in enumerate(notes) if n["title"].casefold() == k), None)


def need(notes: list[dict], value) -> int:
    import difflib

    title = title_of(value)
    i = find(notes, title)
    if i is None:
        close = difflib.get_close_matches(title.casefold(), [n["title"].casefold() for n in notes], n=3, cutoff=0.6)
        names = [n["title"] for n in notes if n["title"].casefold() in close]
        fail(f"There is no note called \"{title}\".{' Did you mean ' + ', '.join(names) + '?' if names else ''}")
    return i


def words(t: str) -> int:
    return sum(1 for w in t.split() if any(c.isalnum() for c in w))


def first_line(t: str) -> str:
    line = next((ln.strip() for ln in t.split("\n") if ln.strip()), "")
    return line if len(line) <= 70 else line[:69] + "\u2026"


def table(notes: list[dict]) -> tuple[list[str], list[list]]:
    order = sorted(notes, key=lambda n: n.get("updated", ""), reverse=True)
    return ["Title", "Last changed", "Words", "First line"], \
        [[n["title"], n.get("updated", ""), words(n["text"]), first_line(n["text"])] for n in order]


def summary(path: Path, notes: list[dict], note: str) -> Result:
    cols, rows = table(notes)
    return Result(items=[("Notes", str(len(notes))), ("File", path.name),
                         ("Locked with", "AES-256-GCM, scrypt password key"),
                         ("Words in all notes", f"{sum(words(n['text']) for n in notes):,}")],
                  columns=cols, rows=rows, note=note)


def run(v: dict, now: datetime) -> Result:
    action = v.get("action") or LIST
    if action not in ACTIONS:
        fail("Choose what to do.")
    path = notes_path(v.get("file"), must_exist=action != SAVE)
    stamp = now.strftime("%Y-%m-%d %H:%M")
    if not path.exists():  # only when adding the first note
        pw = password_text(v.get("password"), new=True)
        if pw != str(v.get("confirm") or ""):
            fail("To start a new notes file, type the same password again in the second password box.")
        title, text = title_of(v.get("title")), body_of(v.get("text"))
        notes = [{"title": title, "text": text, "created": stamp, "updated": stamp}]
        write_file(path, notes, pw)
        return summary(path, notes, f"Made the notes file {path.name} with your first note. Nobody can open it "
                                    "without the password, and it cannot be recovered if the password is lost.")
    pw = password_text(v.get("password"))
    notes, salt, log_n = read_file(path, pw)
    if action == LIST:
        return summary(path, notes, "Choose Read a note and type a title to see a note in full.")
    if action == READ:
        n = notes[need(notes, v.get("title"))]
        return Result(items=[("Title", n["title"]), ("Created", n.get("created", "")),
                             ("Last changed", n.get("updated", "")), ("Words", str(words(n["text"])))],
                      text=n["text"], note="Close the app or clear the box when you leave the computer.")
    if action == SEARCH:
        terms = [t.casefold() for t in str(v.get("words") or "").split()]
        if not terms:
            fail("Type the words to search for.")
        if len(terms) > 20:
            fail("Use at most 20 search words.")
        hits = [n for n in notes if all(t in (n["title"] + "\n" + n["text"]).casefold() for t in terms)]
        cols, rows = table(hits)
        return Result(items=[("Notes found", f"{len(hits)} of {len(notes)}"), ("Searched for", " ".join(terms)),
                             ("File", path.name)], columns=cols, rows=rows,
                      note="A note matches when its title or text holds every word (part of a word counts).")
    if action == SAVE:
        title, text = title_of(v.get("title")), body_of(v.get("text"))
        i = find(notes, title)
        if i is not None:
            if not v.get("replace"):
                fail(f"There is already a note called \"{notes[i]['title']}\". Tick \"Replace the note with this "
                     "title\" to change it, or use another title.")
            notes[i] = {**notes[i], "text": text, "updated": stamp}
            msg = f"Changed the note \"{notes[i]['title']}\"."
        else:
            if len(notes) >= MAX_NOTES:
                fail(f"This file already holds {MAX_NOTES} notes. Start a second notes file.")
            notes.append({"title": title, "text": text, "created": stamp, "updated": stamp})
            msg = f"Added the note \"{title}\"."
        write_file(path, notes, pw, salt, log_n)
        return summary(path, notes, msg + f" The previous version of the file is kept as {path.name}.bak.")
    if action == DELETE:
        i = need(notes, v.get("title"))
        if not v.get("sure"):
            fail(f"Tick \"Yes, delete it\" to delete the note \"{notes[i]['title']}\".")
        gone = notes.pop(i)
        write_file(path, notes, pw, salt, log_n)
        return summary(path, notes, f"Deleted the note \"{gone['title']}\". Until the next save it can still be "
                                    f"found in {path.name}.bak (same password).")
    new = password_text(v.get("confirm"), "New password", new=True)
    if new == pw:
        fail("The new password is the same as the old one.")
    if new != str(v.get("confirm2") or ""):
        fail("Type the new password twice: the two new passwords do not match.")
    if write_file(path, notes, new, backup_new=True):
        return summary(path, notes, f"The password is changed. {path.name}.bak now opens with the NEW password too; "
                                    "no copy that opens with the old password is left.")
    return summary(path, notes, f"The password is changed. {path.name}.bak could not be refreshed, so it was "
                                "removed; it will be made again at the next save.")


def confirm(v: dict) -> str | None:
    if v.get("action") == DELETE and v.get("sure"):
        return f"Delete the note \"{' '.join(str(v.get('title') or '').split())}\" from the notes file?"
    if v.get("action") == NEWPW:
        return "Change the password of this notes file? Without the new password it cannot be opened."
    return None
