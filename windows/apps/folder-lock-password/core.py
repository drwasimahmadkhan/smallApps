"""Folder Lock (password) core: encrypt a whole folder into one password-protected vault file, check it, and
unlock it again.

This is encryption, not hiding: the vault file can be seen, copied and deleted like any file, but without the
password nobody can read what is inside (file names included).

Vault format (version 1), all integers big-endian:
  header = b"SMALLAPPSVAULT" | version (1 byte = 1) | scrypt log2(N), r, p (1 byte each) | salt (16 bytes)
           | nonce prefix (7 bytes) | chunk size (4 bytes)                                       = 45 bytes
  then the plain "stream" below in chunks of `chunk size` bytes (the last one may be shorter or empty), each
  sealed with AES-256-GCM: nonce = prefix | chunk number (4 bytes) | 1 for the last chunk else 0,
  associated data = header, output = ciphertext + 16-byte tag.
The key is scrypt(password as UTF-8, salt, N=2^17, r=8, p=1, 32 bytes) (the OWASP-recommended scrypt cost);
the password itself is never stored. Numbering the chunks and marking the last one means a vault that was cut
short, reordered or had data added is refused rather than half opened.

The plain stream is a list of records:
  b"D" | path length (2 bytes) | path (UTF-8, parts joined with "/")                         an (empty) folder
  b"F" | path length (2) | path | size (8) | modified time in ns since 1970 (8, signed) | the file's bytes
  b"E" | number of files (4) | number of folders (4)                                         the end
The vault is written to a temporary ".part" file and only moved to its name once complete (never replacing
a file), and originals are deleted only when asked AND after the whole vault was read back and every file
matched (SHA-256) what was read from the disk.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import struct
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from smallapps_win.files import (WalkStats, is_link, is_write_error, move_no_replace, remove_partial, unique_path,
                                 walk_files, write_error_message)
from smallapps_win.spec import fail

MAGIC = b"SMALLAPPSVAULT"
VERSION = 1
HEADER = struct.Struct(">14sBBBB16s7sI")  # 45 bytes
TAG = 16
CHUNK = 1 << 20
LOG_N, R, P = 17, 8, 1          # scrypt cost: about 128 MB of memory and a fraction of a second
MAX_KDF_MEMORY = 1 << 28        # a vault may not ask for more scrypt memory than this when opened
MIN_PASSWORD, MAX_PASSWORD = 8, 1024
MAX_FILES = 200_000
MAX_PATH_BYTES = 4000
SUFFIX = ".vault"
LOCK, UNLOCK, LIST = "Lock a folder (encrypt into a vault)", "Unlock a vault (decrypt into a folder)", \
    "Check a vault (list what is inside)"
MODES = [LOCK, UNLOCK, LIST]
FILE_HEAD = struct.Struct(">QQ")  # size, mtime_ns (stored unsigned; see _mtime)
END = struct.Struct(">II")
_BAD_CHARS = re.compile(r'[<>:"|?*\\\x00-\x1f]')
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


class VaultError(Exception):
    """The vault cannot be opened (wrong password, damaged, not a vault)."""


class ReadProblem(Exception):
    """A file stopped being readable half way through; the vault is abandoned."""


# ---------- password ----------

def clean_password(password: str) -> str:
    """Join emoji that the Windows text box hands over as two halves; refuse broken ones."""
    try:
        return (password or "").encode("utf-16", "surrogatepass").decode("utf-16")
    except UnicodeDecodeError:
        fail("The password has a broken character in it (half of an emoji?). Retype it.")


def check_password(password: str, confirm: str | None) -> str:
    """The cleaned password. confirm=None when opening (any length), else both must match and be long enough."""
    password = clean_password(password)
    if not password:
        fail("Type the password.")
    if len(password) > MAX_PASSWORD:
        fail(f"The password is too long (at most {MAX_PASSWORD} characters).")
    if confirm is not None:
        if len(password) < MIN_PASSWORD:
            fail(f"Use a password of at least {MIN_PASSWORD} characters (a few words together are easy to "
                 "remember and hard to guess).")
        if password != clean_password(confirm):
            fail("The two passwords do not match.")
    return password


def derive_key(password: str, salt: bytes, log_n: int, r: int, p: int) -> bytes:
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

    try:
        return Scrypt(salt=salt, length=32, n=1 << log_n, r=r, p=p).derive(password.encode("utf-8"))
    except MemoryError:
        fail("Not enough free memory to work out the key. Close some programs and try again.")


def _nonce(prefix: bytes, counter: int, last: bool) -> bytes:
    return prefix + struct.pack(">I", counter) + (b"\x01" if last else b"\x00")


# ---------- encrypted stream ----------

class SealedWriter:
    """A file-like object: what is written is sealed chunk by chunk into `f` (the header is written first)."""

    def __init__(self, f, key: bytes, header: bytes, prefix: bytes, chunk: int):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        self.f, self.aes, self.header, self.prefix, self.chunk = f, AESGCM(key), header, prefix, chunk
        self.buf = bytearray()
        self.counter = 0
        f.write(header)

    def write(self, data: bytes) -> None:
        self.buf += data
        while len(self.buf) > self.chunk:  # keep at least one byte back so the last chunk is known at close
            self._seal(bytes(self.buf[:self.chunk]), False)
            del self.buf[:self.chunk]

    def _seal(self, data: bytes, last: bool) -> None:
        if self.counter >= 1 << 32:
            fail("The folder is too large for one vault.")
        self.f.write(self.aes.encrypt(_nonce(self.prefix, self.counter, last), data, self.header))
        self.counter += 1

    def close(self) -> None:
        self._seal(bytes(self.buf), True)
        self.buf = bytearray()


class OpenedReader:
    """Reads the plain stream back out of a vault file object positioned just after the header."""

    def __init__(self, f, key: bytes, header: bytes, prefix: bytes, chunk: int):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        self.f, self.aes, self.header, self.prefix = f, AESGCM(key), header, prefix
        self.block = chunk + TAG
        self.counter = 0
        self.buf = bytearray()
        self.next_block = f.read(self.block)
        self.done = False

    def _more(self) -> bool:
        from cryptography.exceptions import InvalidTag

        if self.done:
            return False
        cur = self.next_block
        self.next_block = self.f.read(self.block)
        last = not self.next_block
        if len(cur) < TAG or (not last and len(cur) != self.block):
            raise VaultError("The vault is damaged or incomplete (it may not have finished copying).")
        try:
            self.buf += self.aes.decrypt(_nonce(self.prefix, self.counter, last), cur, self.header)
        except InvalidTag:
            if self.counter == 0:
                raise VaultError("Wrong password, or the vault was changed after it was made.") from None
            raise VaultError(f"The vault is damaged or was changed (part {self.counter + 1} does not check out)."
                             ) from None
        self.counter += 1
        self.done = last
        return True

    def read(self, n: int) -> bytes:
        while len(self.buf) < n and self._more():
            pass
        if len(self.buf) < n:
            raise VaultError("The vault ends too early (damaged).")
        out = bytes(self.buf[:n])
        del self.buf[:n]
        return out

    def at_end(self) -> bool:
        while not self.buf and self._more():
            pass
        return not self.buf


def read_header(f) -> tuple:
    raw = f.read(HEADER.size)
    if len(raw) < HEADER.size or raw[:len(MAGIC)] != MAGIC:
        raise VaultError("This is not a vault made by Folder Lock (or its start is damaged).")
    _, version, log_n, r, p, salt, prefix, chunk = HEADER.unpack(raw)
    if version != VERSION:
        raise VaultError(f"This vault uses format version {version}, which this version of the app cannot open.")
    if not (10 <= log_n <= 20 and 1 <= r <= 16 and 1 <= p <= 4 and 1 <= chunk <= 1 << 24
            and 128 * r * (1 << log_n) <= MAX_KDF_MEMORY):
        raise VaultError("The start of the vault is damaged.")
    return raw, log_n, r, p, salt, prefix, chunk


# ---------- what to lock ----------

@dataclass
class Plan:
    folder: Path
    files: list[tuple[Path, str]] = field(default_factory=list)  # (disk path, vault path)
    unsafe: list[str] = field(default_factory=list)               # names Windows could not recreate: left out
    dirs: list[str] = field(default_factory=list)                 # empty folders (vault paths)
    stats: WalkStats = field(default_factory=WalkStats)
    total: int = 0


def _norm(p) -> str:
    return os.path.normcase(os.path.abspath(str(p))).rstrip("\\/")


def is_inside(child: Path, parent: Path) -> bool:
    c, p = _norm(child), _norm(parent)
    return c == p or c.startswith(p + os.sep)


def refuse_system_folder(folder: Path, env: dict) -> None:
    """A drive, the Windows / Program Files folders or the whole user folder is not something to lock."""
    n = _norm(folder)
    if Path(n) == Path(Path(n).anchor) or n in ("", os.sep):
        fail("Choose a folder, not a whole drive.")
    for k in ("SystemRoot", "windir", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "ProgramData",
              "USERPROFILE", "HOME", "APPDATA", "LOCALAPPDATA"):
        v = env.get(k)
        # the folder may not be, hold, or (except for the user folder) be inside one of these
        if v and (is_inside(Path(v), Path(n)) or (k not in ("USERPROFILE", "HOME") and is_inside(Path(n), Path(v)))):
            fail(f"{folder} is, or holds, a Windows or program folder or a whole user folder. Choose one of your "
                 "own folders, such as a folder in Documents.")


def plan_folder(folder: Path, vault: Path | None = None) -> Plan:
    """Every file (and every empty folder) below `folder`, never following links or junctions."""
    plan = Plan(folder)
    seen: set[str] = set()  # Windows names ignore case: "A.txt" and "a.txt" could not both come back
    for p in walk_files(folder, True, skip=[vault] if vault else [], stats=plan.stats):
        if vault is not None and _norm(p) == _norm(vault):
            continue
        rel = p.relative_to(folder).as_posix()
        if len(rel.encode("utf-8", "surrogatepass")) > MAX_PATH_BYTES:
            fail(f"A path inside the folder is too long to store: {rel[:80]}…")
        try:
            safe_rel(rel)
            rel.encode("utf-8")
            if rel.lower() in seen:
                raise VaultError("same name in another case")
        except (VaultError, UnicodeEncodeError):
            plan.unsafe.append(rel)
            continue
        seen.add(rel.lower())
        plan.files.append((p, rel))
        try:
            plan.total += p.stat().st_size
        except OSError:
            pass
        if len(plan.files) > MAX_FILES:
            fail(f"The folder has more than {MAX_FILES:,} files. Lock smaller folders one at a time.")
    for d in empty_folders(folder):
        try:
            safe_rel(d)
            d.encode("utf-8")
            if d.lower() in seen:
                raise VaultError("same name in another case")
            seen.add(d.lower())
            plan.dirs.append(d)
        except (VaultError, UnicodeEncodeError):
            plan.unsafe.append(d + "/")
    return plan


def empty_folders(folder: Path) -> list[str]:
    """Folders below `folder` that hold nothing (so they come back on unlock), never through links."""
    out = []

    def visit(d: Path) -> bool:
        try:
            entries = sorted(os.scandir(d), key=lambda e: e.name.lower())
        except OSError:
            return False
        empty = True
        for e in entries:
            if is_link(e.path):
                empty = False
                continue
            try:
                isdir = e.is_dir(follow_symlinks=False)
            except OSError:
                empty = False
                continue
            if isdir:
                if visit(Path(e.path)):
                    out.append(Path(e.path).relative_to(folder).as_posix())
            empty = False
        return empty

    visit(folder)
    return sorted(out, key=str.lower)


# ---------- lock ----------

@dataclass
class LockResult:
    vault: Path
    files: int
    dirs: int
    plain_bytes: int
    failed: list[tuple[str, str]]          # (vault path, why) for files that could not be read
    hashes: dict[str, str]                 # vault path -> SHA-256 of what was stored
    seen: dict[str, tuple[int, int]]       # vault path -> (size, mtime_ns) when it was read


def _mtime(st) -> int:
    return int(getattr(st, "st_mtime_ns", int(st.st_mtime * 1e9)))


def _pack_path(kind: bytes, rel: str) -> bytes:
    b = rel.encode("utf-8", "surrogatepass")
    return kind + struct.pack(">H", len(b)) + b


def lock(plan: Plan, vault: Path, password: str, log_n: int | None = None, chunk: int = CHUNK) -> LockResult:
    """Write the vault for `plan` into `vault` (which must not exist). Files that cannot be read are left out
    and reported. Raises InputError when the vault itself cannot be written."""
    log_n = LOG_N if log_n is None else log_n
    salt, prefix = os.urandom(16), os.urandom(7)
    header = HEADER.pack(MAGIC, VERSION, log_n, R, P, salt, prefix, chunk)
    key = derive_key(password, salt, log_n, R, P)
    tmp = unique_path(vault.with_name(vault.name + ".part"))
    failed, hashes, seen = [], {}, {}
    plain = 0
    try:
        with open(tmp, "wb") as f:
            w = SealedWriter(f, key, header, prefix, chunk)
            for rel in plan.dirs:
                w.write(_pack_path(b"D", rel))
            for src, rel in plan.files:
                try:
                    fin = open(src, "rb")
                except OSError as e:
                    failed.append((rel, f"could not be opened ({e.strerror or e})"))
                    continue
                with fin:
                    st = os.fstat(fin.fileno())
                    size = st.st_size
                    w.write(_pack_path(b"F", rel) + FILE_HEAD.pack(size, _mtime(st) & (2 ** 64 - 1)))
                    h, left = hashlib.sha256(), size
                    while left:
                        try:
                            part = fin.read(min(CHUNK, left))
                        except OSError as e:
                            raise ReadProblem(f"{rel} could not be read ({e.strerror or e}). Nothing was locked; "
                                              "close the program using it and try again.") from e
                        if not part:  # the file got shorter while being read: pad so the vault stays readable
                            failed.append((rel, "changed while it was being read; lock again"))
                            part = b"\x00" * min(CHUNK, left)
                        h.update(part)
                        w.write(part)
                        left -= len(part)
                    hashes[rel] = h.hexdigest()
                    seen[rel] = (size, _mtime(st))
                    plain += size
            w.write(b"E" + END.pack(len(hashes), len(plan.dirs)))
            w.close()
            f.flush()
            os.fsync(f.fileno())
        move_no_replace(tmp, vault)
    except ReadProblem as e:
        remove_partial(tmp)
        fail(str(e))
    except FileExistsError:
        remove_partial(tmp)
        fail(f"{vault} appeared while the vault was being written. Nothing was replaced; lock again.")
    except OSError as e:
        remove_partial(tmp)
        fail(write_error_message(vault, e) if is_write_error(e) else f"Could not write the vault ({e}).")
    except BaseException:
        remove_partial(tmp)
        raise
    bad = {r for r, _ in failed}
    return LockResult(vault, len(hashes), len(plan.dirs), plain, failed,
                      {k: v for k, v in hashes.items() if k not in bad},
                      {k: v for k, v in seen.items() if k not in bad})


# ---------- open (check / unlock) ----------

def safe_rel(rel: str) -> PurePosixPath:
    """A stored path made safe to recreate on Windows: relative, no '..', no drive, no reserved names."""
    parts = rel.split("/")
    if not rel or any(not x or x in (".", "..") or _BAD_CHARS.search(x) or x.rstrip(" .") != x
                      or x.split(".")[0].upper() in _RESERVED for x in parts):
        raise VaultError(f"The vault holds a name that cannot be made safely on Windows: {rel[:80]!r}.")
    return PurePosixPath(*parts)


@dataclass
class Entry:
    kind: str        # "file" or "folder"
    path: str
    size: int = 0
    mtime_ns: int = 0
    sha256: str = ""


def read_vault(vault: Path, password: str, out_dir: Path | None = None, key_cache: dict | None = None) -> list[Entry]:
    """Decrypt the whole vault, checking every part. With out_dir, files are written below it (it must exist
    and be empty). Raises VaultError when the vault cannot be opened."""
    try:
        f = open(vault, "rb")
    except OSError as e:
        raise VaultError(f"The vault could not be opened ({e.strerror or e}).") from e
    entries: list[Entry] = []
    with f:
        header, log_n, r, p, salt, prefix, chunk = read_header(f)
        ck = (salt, log_n, r, p)
        if key_cache is not None and ck in key_cache:
            key = key_cache[ck]
        else:
            key = derive_key(password, salt, log_n, r, p)
            if key_cache is not None:
                key_cache[ck] = key
        rd = OpenedReader(f, key, header, prefix, chunk)
        names: set[str] = set()
        while True:
            kind = rd.read(1)
            if kind == b"E":
                nfiles, ndirs = END.unpack(rd.read(END.size))
                if not rd.at_end():
                    raise VaultError("The vault has extra data after its end (damaged).")
                if nfiles != sum(e.kind == "file" for e in entries) or ndirs != sum(e.kind == "folder" for e in entries):
                    raise VaultError("The vault's list of files does not add up (damaged).")
                return entries
            if kind not in (b"D", b"F"):
                raise VaultError("The vault is damaged (unknown record).")
            (n,) = struct.unpack(">H", rd.read(2))
            try:
                rel = rd.read(n).decode("utf-8")
            except UnicodeDecodeError:
                raise VaultError("The vault holds an unreadable name (damaged).") from None
            pure = safe_rel(rel)
            low = rel.lower()
            if low in names:
                raise VaultError(f"The vault holds the same name twice: {rel[:80]}.")
            names.add(low)
            target = out_dir.joinpath(*pure.parts) if out_dir is not None else None
            if kind == b"D":
                entries.append(Entry("folder", rel))
                if target is not None:
                    target.mkdir(parents=True, exist_ok=True)
                continue
            size, mtime = FILE_HEAD.unpack(rd.read(FILE_HEAD.size))
            if mtime >= 2 ** 63:
                mtime -= 2 ** 64
            h, left = hashlib.sha256(), size
            out = None
            if target is not None:
                target.parent.mkdir(parents=True, exist_ok=True)
                out = open(target, "xb")
            try:
                while left:
                    part = rd.read(min(CHUNK, left))
                    h.update(part)
                    if out:
                        out.write(part)
                    left -= len(part)
            finally:
                if out:
                    out.close()
            if target is not None:
                try:
                    os.utime(target, ns=(mtime, mtime))
                except (OSError, OverflowError, ValueError):
                    pass
            entries.append(Entry("file", rel, size, mtime, h.hexdigest()))


def unlock(vault: Path, password: str, dest: Path) -> list[Entry]:
    """Decrypt `vault` into the new folder `dest` (which must not exist). The files are written into a
    temporary folder first and it gets its name only when the whole vault checked out; a wrong password or a
    damaged vault leaves nothing behind."""
    staging = unique_path(dest.with_name(dest.name + ".unlocking"))
    try:
        staging.mkdir(parents=True)
    except OSError as e:
        fail(write_error_message(staging, e))
    try:
        entries = read_vault(vault, password, staging)
        os.rename(staging, dest)  # dest was checked to be free; on Windows a rename never replaces
        return entries
    except VaultError as e:
        shutil.rmtree(staging, ignore_errors=True)
        fail(str(e))
    except OSError as e:
        shutil.rmtree(staging, ignore_errors=True)
        fail(write_error_message(dest, e) if is_write_error(e) else f"Could not unlock the vault ({e}).")
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def verify(res: LockResult, password: str) -> tuple[bool, str]:
    """Read the finished vault back and compare every file with the SHA-256 taken while it was stored."""
    try:
        entries = read_vault(res.vault, password)
    except VaultError as e:
        return False, str(e)
    got = {e.path: e.sha256 for e in entries if e.kind == "file"}
    for rel, digest in res.hashes.items():
        if got.get(rel) != digest:
            return False, f"{rel} does not match what was read from the disk."
    return True, f"All {len(res.hashes):,} files read back and matched."


def delete_originals(plan: Plan, res: LockResult) -> tuple[int, list[tuple[str, str]]]:
    """Delete the originals that were stored and verified, only when the file on disk is still the size and
    time it had when it was read. Then remove folders left empty (never the chosen folder itself)."""
    deleted, kept = 0, []
    for src, rel in plan.files:
        if rel not in res.hashes:
            kept.append((rel, "not in the vault, kept"))
            continue
        try:
            st = os.stat(src, follow_symlinks=False)
            if (st.st_size, _mtime(st)) != res.seen[rel]:
                kept.append((rel, "changed after it was locked, kept"))
                continue
            if is_link(src):
                kept.append((rel, "is a link, kept"))
                continue
            os.unlink(src)
            deleted += 1
        except FileNotFoundError:
            pass
        except OSError as e:
            kept.append((rel, f"could not be deleted ({e.strerror or e})"))
    # remove folders that are now empty, deepest first; leave the chosen folder itself in place
    dirs = sorted({src.parent for src, _ in plan.files} | {plan.folder.joinpath(*d.split("/")) for d in plan.dirs},
                  key=lambda d: -len(d.parts))
    for d in dirs:
        while is_inside(d, plan.folder) and _norm(d) != _norm(plan.folder):
            try:
                if is_link(d):
                    break
                os.rmdir(d)
            except OSError:
                break
            d = d.parent
    return deleted, kept


def default_vault(folder: Path) -> Path:
    return folder.with_name(folder.name + SUFFIX)


def default_unlock_folder(vault: Path) -> Path:
    name = vault.name[:-len(SUFFIX)] if vault.name.lower().endswith(SUFFIX) and len(vault.name) > len(SUFFIX) \
        else vault.stem + " unlocked"
    return vault.with_name(name)
