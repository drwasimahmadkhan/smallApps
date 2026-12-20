"""Encrypted Backup core: pack a folder into one encrypted archive (.sabk), check it, and restore it.

Format (version 1), integers big-endian:
  header = b"SMALLAPPSBAK" | version (1) | scrypt log2(N), r, p (1 byte each) | salt (16) | nonce prefix (7)
           | chunk size (4)
  then a ZIP archive (deflate, UTF-8 names) cut into chunks of `chunk size` bytes, each sealed with AES-256-GCM:
  nonce = prefix | chunk number (4) | 1 for the last chunk else 0, associated data = header; 16-byte tag each.
The key is scrypt(password as UTF-8, salt). File names, sizes and contents are all inside the encryption.
Because chunks are numbered and the last one is marked, a cut, reordered or edited archive is refused. Chunks can
be opened one at a time, so an archive is checked and restored without ever writing it out unencrypted.
"""
from __future__ import annotations

import io
import os
import re
import struct
import time
import zipfile
import zlib
from datetime import datetime
from pathlib import Path, PurePosixPath

from smallapps_win.files import WalkStats, move_no_replace, need_folder, remove_partial, unique_path, walk_files, \
    write_error_message
from smallapps_win.spec import fail

MODES = ["Back up a folder", "Restore an archive", "Check and list an archive"]
MAGIC = b"SMALLAPPSBAK"
VERSION = 1
HEADER = struct.Struct(">12sBBBB16s7sI")  # 43 bytes
TAG = 16
CHUNK = 1 << 20
LOG_N, R, P = 17, 8, 1
MIN_PASSWORD, MAX_PASSWORD = 8, 1024
MAX_KDF_MEMORY = 1 << 28
SUFFIX = ".sabk"
_RESERVED = re.compile(r"(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\..*)?", re.I)


class Damaged(Exception):
    pass


def clean_password(password: str) -> str:
    try:
        return (password or "").encode("utf-16", "surrogatepass").decode("utf-16")
    except UnicodeDecodeError:
        fail("The password has a broken character in it (half of an emoji?). Retype it.")


def check_password(password: str, confirm: str | None) -> str:
    pw = clean_password(password)
    if not pw:
        fail("Type the password.")
    if len(pw) > MAX_PASSWORD:
        fail(f"The password is too long (at most {MAX_PASSWORD} characters).")
    if confirm is not None:
        if len(pw) < MIN_PASSWORD:
            fail(f"Use a password of at least {MIN_PASSWORD} characters (a few words together is easy to remember).")
        if pw != clean_password(confirm):
            fail("The two passwords do not match.")
    return pw


def derive_key(password: str, salt: bytes, log_n: int, r: int, p: int) -> bytes:
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
    try:
        return Scrypt(salt=salt, length=32, n=1 << log_n, r=r, p=p).derive(password.encode("utf-8"))
    except MemoryError:
        fail("Not enough free memory to work out the key. Close some programs and try again.")


def _nonce(prefix: bytes, counter: int, last: bool) -> bytes:
    return prefix + struct.pack(">I", counter) + (b"\x01" if last else b"\x00")


class EncryptingWriter(io.RawIOBase):
    """A write-only stream: what is written is sealed chunk by chunk into `f` (ZIP writes into it)."""

    def __init__(self, f, password: str, log_n: int | None = None, chunk: int | None = None):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        super().__init__()
        log_n = LOG_N if log_n is None else log_n
        chunk = CHUNK if chunk is None else chunk
        salt, self.prefix = os.urandom(16), os.urandom(7)
        self.header = HEADER.pack(MAGIC, VERSION, log_n, R, P, salt, self.prefix, chunk)
        self.aes = AESGCM(derive_key(password, salt, log_n, R, P))
        self.f, self.chunk, self.buf, self.counter, self.total = f, chunk, bytearray(), 0, 0
        f.write(self.header)

    def writable(self):
        return True

    def write(self, b) -> int:
        self.buf += b
        self.total += len(b)
        while len(self.buf) > self.chunk:  # keep at least one byte back: only close() knows the last chunk
            self._seal(bytes(self.buf[:self.chunk]), False)
            del self.buf[:self.chunk]
        return len(b)

    def _seal(self, data: bytes, last: bool) -> None:
        if self.counter >= 1 << 32:
            raise OverflowError("archive too large")
        self.f.write(self.aes.encrypt(_nonce(self.prefix, self.counter, last), data, self.header))
        self.counter += 1

    def finish(self) -> None:
        self._seal(bytes(self.buf), True)
        self.buf.clear()


def read_header(f) -> tuple:
    raw = f.read(HEADER.size)
    if len(raw) < HEADER.size or raw[:len(MAGIC)] != MAGIC:
        fail("This is not an Encrypted Backup archive (or its start is damaged).")
    magic, version, log_n, r, p, salt, prefix, chunk = HEADER.unpack(raw)
    if version != VERSION:
        fail(f"This archive uses format version {version}, which this version of the app cannot open.")
    if not (10 <= log_n <= 20 and 1 <= r <= 16 and 1 <= p <= 4 and 1 <= chunk <= 1 << 24
            and 128 * r * (1 << log_n) <= MAX_KDF_MEMORY):
        fail("The start of the archive is damaged.")
    return raw, log_n, r, p, salt, prefix, chunk


class DecryptingReader(io.RawIOBase):
    """A read-only, seekable view of the ZIP inside an archive. Each chunk is checked when it is read; the last
    chunk is checked when the archive is opened, so a cut-short archive is refused at once."""

    def __init__(self, path: Path, password: str):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        super().__init__()
        self.f = open(path, "rb")
        try:
            self.header, log_n, r, p, salt, self.prefix, self.chunk = read_header(self.f)
            body = os.fstat(self.f.fileno()).st_size - HEADER.size
            block = self.chunk + TAG
            self.blocks = -(-body // block) if body > 0 else 0
            last_len = body - (self.blocks - 1) * block if self.blocks else 0
            if self.blocks == 0 or last_len < TAG:
                fail("The archive is damaged or incomplete (it may not have finished copying).")
            self.size = (self.blocks - 1) * self.chunk + last_len - TAG
            self.aes = AESGCM(derive_key(password, salt, log_n, r, p))
            self.cache: tuple[int, bytes] | None = None
            self.pos = 0
            try:
                self._plain(0)
            except Damaged:
                fail("Wrong password, or the archive was changed after it was made.")
            try:
                self._plain(self.blocks - 1)
            except Damaged:
                fail("The archive is damaged or incomplete (its end does not check out).")
        except BaseException:
            self.f.close()
            raise

    def _plain(self, i: int) -> bytes:
        from cryptography.exceptions import InvalidTag
        if self.cache and self.cache[0] == i:
            return self.cache[1]
        block = self.chunk + TAG
        self.f.seek(HEADER.size + i * block)
        data = self.f.read(block)
        try:
            plain = self.aes.decrypt(_nonce(self.prefix, i, i == self.blocks - 1), data, self.header)
        except InvalidTag:
            raise Damaged(f"part {i + 1} of {self.blocks} does not check out") from None
        self.cache = (i, plain)
        return plain

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        base = {0: 0, 1: self.pos, 2: self.size}[whence]
        self.pos = max(0, base + offset)
        return self.pos

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        out = bytearray()
        while n > 0 and self.pos < self.size:
            i, off = divmod(self.pos, self.chunk)
            piece = self._plain(i)[off:off + n]
            if not piece:
                break
            out += piece
            self.pos += len(piece)
            n -= len(piece)
        return bytes(out)

    def readinto(self, b):
        data = self.read(len(b))
        b[:len(data)] = data
        return len(data)

    def close(self):
        try:
            self.f.close()
        finally:
            super().close()


def archive_name(folder: Path, now: datetime) -> str:
    base = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", folder.name or folder.anchor.strip(":\\/") or "drive")
    return f"{base} {now:%Y-%m-%d %H%M}{SUFFIX}"


def parse_skip(text: str) -> list[str]:
    names = [n.strip() for n in re.split(r"[,;\n]+", text or "") if n.strip()]
    for n in names:
        if any(c in n for c in "/\\"):
            fail(f'"{n}": give folder names only (like node_modules), not paths.')
    return names


def backup(src_value: str, out_value: str, password: str, confirm: str, skip_text: str, now: datetime,
           log_n: int | None = None) -> dict:
    src = need_folder(src_value, "folder to back up")
    pw = check_password(password, confirm)
    skip = parse_skip(skip_text)
    out_dir = Path((out_value or "").strip().strip('"')) if (out_value or "").strip() else src.resolve().parent
    if not out_dir.is_dir():
        fail(f"Folder not found: {out_dir}")
    final = unique_path(out_dir / archive_name(src.resolve(), now))
    part = unique_path(final.with_name(final.name + ".part"))
    own = {os.path.normcase(os.path.abspath(p)) for p in (final, part)}
    stats = WalkStats()
    rows, count, total = [], 0, 0
    try:
        with open(part, "xb") as f:
            w = EncryptingWriter(f, pw, log_n)
            with zipfile.ZipFile(w, "w", zipfile.ZIP_DEFLATED, compresslevel=6, strict_timestamps=False) as zf:
                for path in walk_files(src, True, skip_names=skip, stats=stats):
                    if os.path.normcase(os.path.abspath(path)) in own:
                        continue
                    rel = path.relative_to(src).as_posix()
                    try:
                        fin = open(path, "rb")
                        st = os.fstat(fin.fileno())
                    except OSError as e:
                        rows.append([rel, f"SKIPPED: could not be read ({e.strerror or e})"])
                        continue
                    with fin:
                        zi = zipfile.ZipInfo.from_file(path, rel, strict_timestamps=False)
                        zi.compress_type = zipfile.ZIP_DEFLATED
                        with zf.open(zi, "w", force_zip64=st.st_size > 1 << 30) as dest:
                            while True:
                                try:
                                    block = fin.read(1 << 20)
                                except OSError as e:  # the ZIP entry is half written: stop the whole backup
                                    raise RuntimeError(f"{rel} could not be read to the end ({e.strerror or e})") from e
                                if not block:
                                    break
                                dest.write(block)
                    count += 1
                    total += st.st_size
            w.finish()
        try:
            move_no_replace(part, final)
        except FileExistsError:
            fail(f"{final.name} appeared while the backup ran; the new archive was kept as {part.name}.")
    except RuntimeError as e:
        remove_partial(part)
        fail(f"The backup was stopped: {e}. Nothing was saved; close programs using that file and try again.")
    except OSError as e:
        remove_partial(part)
        fail(write_error_message(part, e))
    except BaseException:
        remove_partial(part)
        raise
    return {"archive": final, "files": count, "bytes": total, "size": final.stat().st_size, "rows": rows,
            "links": stats.links, "skipped": stats.skipped, "unreadable": stats.unreadable + len(rows)}


def open_archive(path_value: str, password: str):
    p = Path((path_value or "").strip().strip('"'))
    if not str(p).strip() or str(p) == ".":
        fail("Choose the archive (.sabk file).")
    if not p.is_file():
        fail(f"File not found: {p}")
    pw = check_password(password, None)
    reader = DecryptingReader(p, pw)
    try:
        zf = zipfile.ZipFile(reader)
    except (zipfile.BadZipFile, Damaged) as e:
        reader.close()
        fail(f"The archive opened but its contents are damaged ({e}).")
    return p, reader, zf


def safe_target(root: Path, name: str) -> Path | None:
    """Where a ZIP entry may be written, or None when its name could escape the folder or is not allowed."""
    pp = PurePosixPath(name.replace("\\", "/"))
    if pp.is_absolute() or not pp.parts or any(x in ("..", "") for x in pp.parts) or ":" in name:
        return None
    if any(_RESERVED.fullmatch(x) or x.endswith((" ", ".")) for x in pp.parts):
        return None
    return root.joinpath(*pp.parts)


def check(path_value: str, password: str) -> dict:
    p, reader, zf = open_archive(path_value, password)
    rows, bad = [], []
    try:
        with zf:
            for zi in zf.infolist():
                if zi.is_dir():
                    continue
                try:
                    with zf.open(zi) as fh:
                        while fh.read(1 << 20):
                            pass
                    state = "OK"
                except (zipfile.BadZipFile, Damaged, OSError, EOFError, zlib.error) as e:
                    state = f"DAMAGED ({e})"
                    bad.append(zi.filename)
                rows.append([zi.filename, zi.file_size, "%04d-%02d-%02d %02d:%02d" % zi.date_time[:5], state])
    finally:
        reader.close()
    return {"archive": p, "rows": rows, "bad": bad, "bytes": sum(r[1] for r in rows)}


def restore(path_value: str, password: str, into_value: str) -> dict:
    p, reader, zf = open_archive(path_value, password)
    base = Path((into_value or "").strip().strip('"')) if (into_value or "").strip() else p.parent
    if not base.is_dir():
        reader.close()
        fail(f"Folder not found: {base}")
    stem = p.name[:-len(SUFFIX)] if p.name.lower().endswith(SUFFIX) else p.stem
    root = unique_path(base / f"{stem} restored")
    rows, done, total = [], 0, 0
    try:
        root.mkdir()
    except OSError as e:
        reader.close()
        fail(write_error_message(root, e))
    try:
        with zf:
            for zi in zf.infolist():
                if zi.is_dir():
                    continue
                target = safe_target(root, zi.filename)
                if target is None:
                    rows.append([zi.filename, "SKIPPED: unsafe or not allowed name"])
                    continue
                if target.exists():
                    rows.append([zi.filename, "SKIPPED: listed twice in the archive"])
                    continue
                try:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    tmp = target.with_name(target.name + ".part")
                    with zf.open(zi) as src, open(tmp, "xb") as out:
                        while True:
                            block = src.read(1 << 20)
                            if not block:
                                break
                            out.write(block)
                    os.replace(tmp, target)
                    t = time.mktime(zi.date_time + (0, 0, -1))
                    os.utime(target, (t, t))
                    done += 1
                    total += zi.file_size
                except (Damaged, zipfile.BadZipFile, EOFError, zlib.error) as e:
                    remove_partial(target.with_name(target.name + ".part"))
                    rows.append([zi.filename, f"FAILED: damaged in the archive ({e})"])
                except OSError as e:
                    remove_partial(target.with_name(target.name + ".part"))
                    if e.errno == 28 or getattr(e, "winerror", None) in (39, 112):
                        fail(write_error_message(target, e) + f" {done} file(s) were restored into {root} before that.")
                    rows.append([zi.filename, f"FAILED: {write_error_message(target, e)}"])
    finally:
        reader.close()
    return {"root": root, "files": done, "bytes": total, "rows": rows}
