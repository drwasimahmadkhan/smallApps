"""Secure Notes Vault core: notes in notebooks, with tags and earlier versions, sealed in one encrypted file.

The vault is a small JSON document: {"app", "version", "kdf": {scrypt log2(N), r, p, salt}, "nonce", "data"}.
"data" is every note (JSON, UTF-8) sealed with AES-256-GCM under a 256-bit key made from the master password with
scrypt (N = 2^17, r = 8, p = 1, a 16-byte random salt). The header is bound into the seal as associated data, so
a wrong master password, a changed byte or a swapped header all make opening fail instead of showing wrong notes.
Every save uses a fresh random 12-byte nonce; a new master password also gets a new salt.

The master password is never written anywhere and no plain-text copy of a note is ever written: notes are only
decrypted in memory. Saving writes a temporary file, opens it again with the password to prove it is good, keeps
the previous vault as "<name>.bak" and only then puts the new file in place (os.replace). After a master password
change the .bak is written from the new vault, so no copy that opens with the old password is left behind.

Beyond a plain encrypted notes file, each note belongs to a notebook, can carry tags and be pinned, and keeps its
last 10 earlier versions inside the vault (also encrypted), so an edit that went wrong can be undone. Plain text
files can be imported; the originals are left untouched, and the app says so, because it cannot securely erase
them (on SSDs a deleted file can stay recoverable).
"""
from __future__ import annotations

import base64
import binascii
import difflib
import json
import os
import re
from datetime import datetime
from pathlib import Path

from smallapps_win.files import split_paths
from smallapps_win.spec import Result, fail, number

APP_ID = "smallapps-secure-notes-vault"
VERSION = 1
LOG_N, R, P = 17, 8, 1
MIN_MASTER, MAX_SECRET = 10, 1024
MAX_FILE = 40 * 1024 * 1024
MAX_NOTES = 5000
MAX_TEXT = 200_000
MAX_TITLE = 100
MAX_TAGS = 10
MAX_HISTORY = 10
MAX_IMPORT = 1024 * 1024
DEFAULT_BOOK = "General"
VAULT_TYPES = [("Notes vault", "*.snv"), ("All files", "*.*")]
LIST, READ, SAVE, HISTORY, RESTORE, SEARCH, IMPORT, DELETE, NEWPW = (
    "List my notes", "Read a note", "Add or change a note", "Show a note's earlier versions",
    "Restore an earlier version", "Search notes", "Import text files into the vault", "Delete a note",
    "Change the master password")
ACTIONS = [LIST, READ, SAVE, HISTORY, RESTORE, SEARCH, IMPORT, DELETE, NEWPW]
KEEP, PIN, UNPIN = "Keep as it is", "Pin to the top", "Unpin"
PIN_CHOICES = [KEEP, PIN, UNPIN]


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


def secret_text(value, label: str, *, new: bool = False) -> str:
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
    if new and len(pw) < MIN_MASTER:
        fail(f"Use a {label.lower()} of at least {MIN_MASTER} characters. A phrase of a few ordinary words is easy "
             "to remember and hard to guess.")
    return pw


def vault_path(value, must_exist: bool) -> Path:
    t = str(value or "").strip().strip('"')
    if not t:
        fail("Choose the vault file (type a new name ending in .snv to start one).")
    p = Path(t)
    if p.suffix.lower() != ".snv":
        fail(f"{p.name} is not a notes vault. Give it a name ending in .snv.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a vault file.")
    if must_exist and not p.is_file():
        fail(f"There is no vault at {p} yet. Choose \"{SAVE}\" or \"{IMPORT}\" to start one.")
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


def _valid_note(n) -> bool:
    return (isinstance(n, dict) and isinstance(n.get("title"), str) and n["title"] and isinstance(n.get("text"), str)
            and isinstance(n.get("notebook"), str) and isinstance(n.get("tags"), list)
            and all(isinstance(t, str) for t in n["tags"]) and isinstance(n.get("history"), list)
            and all(isinstance(h, dict) and isinstance(h.get("text"), str) and isinstance(h.get("title"), str)
                    for h in n["history"]))


def open_vault(raw: bytes, password: str) -> tuple[list[dict], bytes, int]:
    """(notes, salt, log_n) from the bytes of a vault file."""
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    try:
        doc = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError):
        fail("This is not a vault made by Secure Notes Vault, or it is damaged.")
    if not isinstance(doc, dict) or doc.get("app") != APP_ID:
        fail("This is not a vault made by Secure Notes Vault.")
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
        notes = json.loads(plain.decode("utf-8"))["notes"]
        assert isinstance(notes, list) and all(_valid_note(n) for n in notes)
    except (UnicodeDecodeError, ValueError, KeyError, TypeError, AssertionError):
        fail("The notes inside the vault are damaged.")
    return notes, salt, log_n


def read_vault(path: Path, password: str) -> tuple[list[dict], bytes, int]:
    try:
        if path.stat().st_size > MAX_FILE:
            fail(f"{path.name} is too large to be a notes vault.")
        raw = path.read_bytes()
    except PermissionError:
        fail(f"{path.name} is open in another program or cannot be read. Close it and try again.")
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    return open_vault(raw, password)


def write_vault(path: Path, notes: list[dict], password: str, salt: bytes | None = None,
                log_n: int | None = None, backup_new: bool = False) -> None:
    """Save safely: temporary file, proven to open, previous vault kept as .bak, then put in place.

    backup_new=True (after a master-password change) writes the .bak from the NEW vault, so no copy that
    opens with the old master password is left under the backup name."""
    data = seal(notes, password, salt, log_n)
    if len(data) > MAX_FILE:
        fail("The vault would grow larger than 40 MB. Start a second vault for some notebooks.")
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


# ---------- the notes ----------

def one_line(value, label: str, *, required: bool = False, max_len: int = MAX_TITLE) -> str:
    t = " ".join(str(value or "").split())
    if required and not t:
        fail(f"Type the {label.lower()}.")
    if len(t) > max_len:
        fail(f"The {label.lower()} is too long (at most {max_len} characters).")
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
    if len(t) > MAX_TEXT:
        fail(f"The note is too long (at most {MAX_TEXT:,} characters).")
    return t


def tags_of(value) -> list[str]:
    tags = []
    for t in re.split(r"[,;#]", str(value or "")):
        t = " ".join(t.split()).lower()
        if t and t not in tags:
            if len(t) > 30:
                fail(f"The tag \"{t[:30]}...\" is too long (at most 30 characters).")
            tags.append(t)
    if len(tags) > MAX_TAGS:
        fail(f"Use at most {MAX_TAGS} tags on a note.")
    return tags


def find(notes: list[dict], title: str) -> int | None:
    k = title.casefold()
    return next((i for i, n in enumerate(notes) if n["title"].casefold() == k), None)


def need(notes: list[dict], value) -> int:
    title = one_line(value, "Note title", required=True)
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
    return line if len(line) <= 60 else line[:59] + "\u2026"


def order(notes: list[dict]) -> list[dict]:
    """Pinned first, then by notebook, then newest change first."""
    return sorted(sorted(notes, key=lambda n: n.get("updated", ""), reverse=True),
                  key=lambda n: (not n.get("pinned"), n["notebook"].casefold()))


def table(notes: list[dict]) -> tuple[list[str], list[list]]:
    return ["Title", "Notebook", "Tags", "Pinned", "Last changed", "Words", "Versions", "First line"], \
        [[n["title"], n["notebook"], ", ".join(n["tags"]), "yes" if n.get("pinned") else "", n.get("updated", ""),
          words(n["text"]), len(n["history"]) + 1, first_line(n["text"])] for n in order(notes)]


def summary(path: Path, notes: list[dict], note: str, shown: list[dict] | None = None) -> Result:
    cols, rows = table(notes if shown is None else shown)
    books = sorted({n["notebook"] for n in notes}, key=str.casefold)
    return Result(items=[("Notes", str(len(notes)) if shown is None else f"{len(shown)} of {len(notes)}"),
                         ("Notebooks", ", ".join(books) or "-"), ("Vault", path.name),
                         ("Locked with", "AES-256-GCM, scrypt key from the master password")],
                  columns=cols, rows=rows, note=note)


def push_history(n: dict, stamp: str) -> None:
    n["history"].insert(0, {"title": n["title"], "text": n["text"], "notebook": n["notebook"], "tags": list(n["tags"]),
                            "saved": n.get("updated", stamp)})
    del n["history"][MAX_HISTORY:]


def new_note(title: str, text: str, notebook: str, tags: list[str], pinned: bool, stamp: str) -> dict:
    return {"title": title, "text": text, "notebook": notebook or DEFAULT_BOOK, "tags": tags, "pinned": pinned,
            "created": stamp, "updated": stamp, "history": []}


def read_import(p: Path) -> str:
    try:
        if p.stat().st_size > MAX_IMPORT:
            fail(f"{p.name} is larger than 1 MB. Only text notes can be imported.")
        raw = p.read_bytes()
    except OSError as e:
        fail(f"{p.name} could not be read ({e.strerror or e}).")
    if b"\x00" in raw and not raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        fail(f"{p.name} is not a text file.")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", errors="replace")
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def free_title(notes: list[dict], title: str) -> str:
    if find(notes, title) is None:
        return title
    k = 2
    while find(notes, f"{title} ({k})") is not None:
        k += 1
    return f"{title} ({k})"


def version_number(value, n: dict) -> int:
    if not n["history"]:
        fail(f"\"{n['title']}\" has no earlier versions yet.")
    return int(number(value, "Version number", minimum=1, maximum=len(n["history"]), integer=True))


def history_result(n: dict) -> Result:
    rows = [[0, n.get("updated", ""), n["title"], words(n["text"]), first_line(n["text"]), "current"]]
    rows += [[i, h.get("saved", ""), h["title"], words(h["text"]), first_line(h["text"]), ""]
             for i, h in enumerate(n["history"], 1)]
    return Result(items=[("Note", n["title"]), ("Earlier versions", str(len(n["history"]))),
                         ("Kept", f"the last {MAX_HISTORY} versions")],
                  columns=["Version", "Saved", "Title", "Words", "First line", ""], rows=rows,
                  note=f"Choose \"{RESTORE}\" and type a version number to bring it back; the current text is kept "
                       "as a version too, so nothing is lost.")


def run(v: dict, now: datetime) -> Result:
    action = v.get("action") or LIST
    if action not in ACTIONS:
        fail("Choose what to do.")
    starting = action in (SAVE, IMPORT)
    path = vault_path(v.get("file"), must_exist=not starting)
    stamp = now.strftime("%Y-%m-%d %H:%M")
    if path.exists():
        pw = secret_text(v.get("master"), "Master password")
        notes, salt, log_n = read_vault(path, pw)
    else:
        pw = secret_text(v.get("master"), "Master password", new=True)
        if pw != str(v.get("master2") or ""):
            fail("To start a new vault, type the same master password again in the second master password box.")
        notes, salt, log_n = [], None, None
    book = one_line(v.get("notebook"), "Notebook", max_len=40)
    tag_filter = [] if str(v.get("tags") or "").strip() == "-" else tags_of(v.get("tags"))
    if action == LIST:
        shown = [n for n in notes if (not book or n["notebook"].casefold() == book.casefold())
                 and all(t in n["tags"] for t in tag_filter)]
        return summary(path, notes, f"Choose \"{READ}\" and type a title to see a note in full. Pinned notes "
                                    "come first.", shown if book or tag_filter else None)
    if action == SEARCH:
        terms = [t.casefold() for t in str(v.get("words") or "").split()]
        if not terms:
            fail("Type the words to search for.")
        if len(terms) > 20:
            fail("Use at most 20 search words.")
        hits = [n for n in notes if all(t in " ".join([n["title"], n["notebook"], " ".join(n["tags"]), n["text"]]).casefold()
                                        for t in terms)]
        res = summary(path, notes, "A note matches when its title, notebook, tags or text hold every word "
                                   "(earlier versions are not searched).", hits)
        res.items[0] = ("Notes found", f"{len(hits)} of {len(notes)}")
        return res
    if action == READ:
        n = notes[need(notes, v.get("title"))]
        return Result(items=[("Title", n["title"]), ("Notebook", n["notebook"]), ("Tags", ", ".join(n["tags"]) or "-"),
                             ("Last changed", n.get("updated", "")), ("Earlier versions", str(len(n["history"])))],
                      text=n["text"] + "\n", note="Close the app or clear the box when you leave the computer.")
    if action == HISTORY:
        return history_result(notes[need(notes, v.get("title"))])
    if action == RESTORE:
        n = notes[need(notes, v.get("title"))]
        k = version_number(v.get("version"), n)
        old = n["history"][k - 1]
        if old["title"].casefold() != n["title"].casefold() and find(notes, old["title"]) is not None:
            fail(f"Version {k} is called \"{old['title']}\", and another note now has that title. Rename that note first.")
        n["history"].pop(k - 1)
        n["history"].insert(0, {"title": n["title"], "text": n["text"], "notebook": n["notebook"],
                                "tags": list(n["tags"]), "saved": n.get("updated", stamp)})
        n.update(title=old["title"], text=old["text"], notebook=old.get("notebook", n["notebook"]),
                 tags=list(old.get("tags", n["tags"])), updated=stamp)
        del n["history"][MAX_HISTORY:]
        write_vault(path, notes, pw, salt, log_n)
        res = history_result(n)
        res.note = f"Restored version {k} of \"{n['title']}\". The text it replaced is now version 1."
        return res
    if action == SAVE:
        title = one_line(v.get("title"), "Note title", required=True)
        text = body_of(v.get("text"))
        pin = v.get("pin") or KEEP
        if pin not in PIN_CHOICES:
            fail("Choose whether to pin the note.")
        clear_tags = str(v.get("tags") or "").strip() == "-"
        i = find(notes, title)
        if i is not None:
            if not v.get("replace"):
                fail(f"There is already a note called \"{notes[i]['title']}\". Tick \"Replace the note with this "
                     "title\" to change it (the old text is kept as an earlier version), or use another title.")
            n = notes[i]
            tags = [] if clear_tags else (tag_filter or n["tags"])     # empty box: keep the note's tags
            pinned = n.get("pinned", False) if pin == KEEP else pin == PIN
            if n["text"] == text and n["tags"] == tags and n["notebook"] == (book or n["notebook"]) \
                    and bool(n.get("pinned")) == pinned:
                fail(f"\"{n['title']}\" already says exactly this; nothing was changed.")
            push_history(n, stamp)
            n.update(text=text, tags=tags, notebook=book or n["notebook"], pinned=pinned, updated=stamp)
            msg = f"Changed \"{n['title']}\". The previous text is kept as version 1 (see \"{HISTORY}\")."
        else:
            if len(notes) >= MAX_NOTES:
                fail(f"This vault already holds {MAX_NOTES} notes. Start a second vault.")
            notes.append(new_note(title, text, book, [] if clear_tags else tag_filter, pin == PIN, stamp))
            msg = f"Added \"{title}\" to {book or DEFAULT_BOOK}."
        made = not path.exists()
        write_vault(path, notes, pw, salt, log_n)
        if made:
            msg += (" The vault is made. Nobody can open it without the master password, and a lost master "
                    "password cannot be recovered. Keep a copy of the vault file on a USB drive.")
        else:
            msg += f" The previous vault is kept as {path.name}.bak (same master password)."
        return summary(path, notes, msg)
    if action == IMPORT:
        files = split_paths(v.get("import_files"), "text files to import", suffixes=(".txt", ".md"))
        if len(files) > 500:
            fail("Import at most 500 files at a time.")
        if len(notes) + len(files) > MAX_NOTES:
            fail(f"The vault can hold at most {MAX_NOTES} notes.")
        added = []
        for p in files:
            raw = read_import(p).replace("\r\n", "\n").replace("\r", "\n")
            if not raw.strip():
                fail(f"{p.name} is empty, so there is nothing to import. Leave it out.")
            text = body_of(raw)
            title = free_title(notes, one_line(p.stem, "Note title", required=True)[:MAX_TITLE])
            notes.append(new_note(title, text, book or "Imported", tag_filter, False, stamp))
            added.append(title)
        write_vault(path, notes, pw, salt, log_n)
        res = summary(path, notes, f"Imported {len(added)} file(s): {', '.join(added[:10])}"
                                   f"{' ...' if len(added) > 10 else ''}. The original files were NOT changed or "
                                   "deleted and are still readable by anyone using this PC: delete them yourself if "
                                   "they should not stay (on SSDs a deleted file may still be recoverable).")
        return res
    if action == DELETE:
        i = need(notes, v.get("title"))
        if not v.get("sure"):
            fail(f"Tick \"Yes, delete it\" to delete \"{notes[i]['title']}\" and its earlier versions.")
        gone = notes.pop(i)
        write_vault(path, notes, pw, salt, log_n)
        return summary(path, notes, f"Deleted \"{gone['title']}\" and its earlier versions. Until the next save it "
                                    f"is still in {path.name}.bak (same master password).")
    new = secret_text(v.get("master2"), "New master password", new=True)
    if new == pw:
        fail("The new master password is the same as the old one.")
    if new != str(v.get("master3") or ""):
        fail("Type the new master password twice: the two new master passwords do not match.")
    write_vault(path, notes, new, backup_new=True)
    return summary(path, notes, f"The master password is changed, and {path.name}.bak now opens with the new one too. "
                                "Copies of the vault you made earlier (USB drive, cloud) still open with the old "
                                "master password: replace them with the new file.")


def confirm(v: dict) -> str | None:
    if v.get("action") == DELETE and v.get("sure"):
        return f"Delete the note \"{' '.join(str(v.get('title') or '').split())}\" and all its earlier versions?"
    if v.get("action") == NEWPW:
        return "Change the master password? Without the new master password the vault cannot be opened."
    if v.get("action") == RESTORE:
        return "Bring back that earlier version? The current text is kept as an earlier version."
    return None
