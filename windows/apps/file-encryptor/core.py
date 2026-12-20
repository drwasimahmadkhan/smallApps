"""File Encryptor core: encrypt and decrypt files with a password.

Format (version 1), all integers big-endian:
  header = b"SMALLAPPSENC" | version (1 byte = 1) | scrypt log2(N), r, p (1 byte each) | salt (16 bytes)
           | nonce prefix (7 bytes) | chunk size (4 bytes)
  then the file in chunks of `chunk size` bytes (the last one may be shorter or empty), each sealed with
  AES-256-GCM: nonce = prefix | chunk number (4 bytes) | 1 for the last chunk else 0, associated data = header,
  output = ciphertext + 16-byte tag.
The key is scrypt(password as UTF-8, salt, N, r, p, 32 bytes). Numbering the chunks and marking the last one
means a file that was cut short, reordered or had data added is refused rather than half decrypted.
Files are read and written a chunk at a time, so large files need little memory.
"""
from __future__ import annotations

import os
import struct
from pathlib import Path

from smallapps_win.files import is_write_error, move_no_replace, remove_partial, unique_path, write_error_message
from smallapps_win.spec import fail

MAGIC = b"SMALLAPPSENC"
VERSION = 1
HEADER = struct.Struct(">12sBBBB16s7sI")  # 43 bytes: magic, version, log2 N, r, p, salt, prefix, chunk size
TAG = 16
CHUNK = 1 << 20
LOG_N, R, P = 17, 8, 1  # scrypt cost: about 128 MB of memory and a fraction of a second per password
MIN_PASSWORD, MAX_PASSWORD = 8, 1024
MAX_KDF_MEMORY = 1 << 28  # bytes of scrypt memory a file may ask for when it is opened
MAX_FILES = 500
SUFFIX = ".enc"
MODES = ["Encrypt", "Decrypt"]


class FileProblem(Exception):
    """This one file could not be done; the others go on."""


def clean_password(password: str) -> str:
    """Join emoji that the Windows text box hands over as two halves (surrogate pairs); refuse broken ones."""
    try:
        return (password or "").encode("utf-16", "surrogatepass").decode("utf-16")
    except UnicodeDecodeError:
        fail("The password has a broken character in it (half of an emoji?). Retype it.")


def check_password(password: str, confirm: str | None) -> None:
    password = clean_password(password)
    if confirm is not None:
        confirm = clean_password(confirm)
    if not password:
        fail("Type a password.")
    if len(password) > MAX_PASSWORD:
        fail(f"The password is too long (at most {MAX_PASSWORD} characters).")
    if confirm is not None:
        if len(password) < MIN_PASSWORD:
            fail(f"Use a password of at least {MIN_PASSWORD} characters (a few words together is easy to remember).")
        if password != confirm:
            fail("The two passwords do not match.")


def derive_key(password: str, salt: bytes, log_n: int = LOG_N, r: int = R, p: int = P) -> bytes:
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

    try:
        return Scrypt(salt=salt, length=32, n=1 << log_n, r=r, p=p).derive(password.encode("utf-8"))
    except MemoryError:
        fail("Not enough free memory to work out the key. Close some programs and try again.")


def _nonce(prefix: bytes, counter: int, last: bool) -> bytes:
    return prefix + struct.pack(">I", counter) + (b"\x01" if last else b"\x00")


class Session:
    """One password for a whole run: encryption derives one key (one salt) for every file; decryption keeps
    the keys it has derived, so files encrypted together are opened with one slow key step."""

    def __init__(self, password: str, log_n: int = LOG_N, r: int = R, p: int = P):
        self.password, self.params = clean_password(password), (log_n, r, p)
        self.salt = os.urandom(16)
        self._keys: dict[tuple, bytes] = {}

    def key(self, salt: bytes, log_n: int, r: int, p: int) -> bytes:
        k = (salt, log_n, r, p)
        if k not in self._keys:
            self._keys[k] = derive_key(self.password, salt, log_n, r, p)
        return self._keys[k]


def is_encrypted(path: Path) -> bool:
    try:
        with open(path, "rb") as f:
            return f.read(len(MAGIC)) == MAGIC
    except OSError:
        return False


def _write_through_part(out: Path, writer) -> None:
    tmp = unique_path(out.with_name(out.name + ".part"))  # never overwrite a file of that name
    try:
        with open(tmp, "wb") as f:
            writer(f)
        move_no_replace(tmp, out)  # never replaces a file that appeared at `out` while this one was written
    except FileProblem:
        remove_partial(tmp)
        raise
    except FileExistsError as e:
        remove_partial(tmp)
        raise FileProblem(f"A file named {out.name} appeared in {out.parent} while this one was being written, so "
                          "it was left as it is and nothing was saved. Run again to save under a new name.") from e
    except OSError as e:
        remove_partial(tmp)
        raise FileProblem(write_error_message(out, e) if is_write_error(e) else f"Could not be written ({e}).") from e
    except BaseException:
        remove_partial(tmp)
        raise


def encrypt_file(src: Path, out: Path, session: Session, chunk: int = CHUNK) -> Path:
    """Encrypt src into out (which must not exist yet). Raises FileProblem for this file's own trouble."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    log_n, r, p = session.params
    prefix = os.urandom(7)
    header = HEADER.pack(MAGIC, VERSION, log_n, r, p, session.salt, prefix, chunk)
    aes = AESGCM(session.key(session.salt, log_n, r, p))
    try:
        fin = open(src, "rb")
    except OSError as e:
        raise FileProblem(f"Could not be opened ({e.strerror or e}).") from e

    def write(f):
        f.write(header)
        counter = 0
        cur = fin.read(chunk)
        while True:
            nxt = fin.read(chunk)
            last = not nxt
            f.write(aes.encrypt(_nonce(prefix, counter, last), cur, header))
            if last:
                break
            counter += 1
            if counter >= 1 << 32:
                raise FileProblem("Too large for this format.")
            cur = nxt

    with fin:
        _write_through_part(out, write)
    return out


def read_header(f) -> tuple:
    raw = f.read(HEADER.size)
    if len(raw) < HEADER.size or raw[:len(MAGIC)] != MAGIC:
        raise FileProblem("Not a file encrypted by File Encryptor (or its start is damaged).")
    magic, version, log_n, r, p, salt, prefix, chunk = HEADER.unpack(raw)
    if version != VERSION:
        raise FileProblem(f"Uses format version {version}, which this version of the app cannot open.")
    # limits keep a damaged or crafted file from asking for gigabytes of memory
    # (this app writes 2^17 x 8 = 128 MB; anything above 256 MB of scrypt memory is refused)
    if not (10 <= log_n <= 20 and 1 <= r <= 16 and 1 <= p <= 4 and 1 <= chunk <= 1 << 24
            and 128 * r * (1 << log_n) <= MAX_KDF_MEMORY):
        raise FileProblem("The start of the file is damaged.")
    return raw, log_n, r, p, salt, prefix, chunk


def decrypt_file(src: Path, out: Path, session: Session) -> Path:
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    try:
        fin = open(src, "rb")
    except OSError as e:
        raise FileProblem(f"Could not be opened ({e.strerror or e}).") from e
    with fin:
        header, log_n, r, p, salt, prefix, chunk = read_header(fin)
        aes = AESGCM(session.key(salt, log_n, r, p))
        block = chunk + TAG

        def write(f):
            counter = 0
            cur = fin.read(block)
            while True:
                nxt = fin.read(block)
                last = not nxt
                if len(cur) < TAG or (not last and len(cur) != block):
                    raise FileProblem("Damaged or incomplete (it may not have finished copying or downloading).")
                try:
                    f.write(aes.decrypt(_nonce(prefix, counter, last), cur, header))
                except InvalidTag:
                    if counter == 0:
                        raise FileProblem("Wrong password, or the file was changed after it was encrypted.") from None
                    raise FileProblem("Damaged or changed after it was encrypted (part "
                                      f"{counter + 1} does not check out).") from None
                if last:
                    break
                counter += 1
                cur = nxt

        _write_through_part(out, write)
    return out


def encrypted_name(src: Path) -> str:
    return src.name + SUFFIX


def decrypted_name(src: Path) -> str:
    """'report.pdf.enc' -> 'report.pdf'; a renamed file without .enc gets ' decrypted' before its extension."""
    if src.name.lower().endswith(SUFFIX) and len(src.name) > len(SUFFIX):
        return src.name[: -len(SUFFIX)]
    return f"{src.stem} decrypted{src.suffix}"


def process(paths: list[Path], mode: str, password: str, out_dir: Path | None,
            log_n: int | None = None) -> list[list]:
    """Encrypt or decrypt each file; one row per file: [file, result, saved as, size]."""
    if mode not in MODES:
        fail("Choose Encrypt or Decrypt.")
    if len(paths) > MAX_FILES:
        fail(f"Choose at most {MAX_FILES} files at a time.")
    session = Session(password, LOG_N if log_n is None else log_n)
    rows = []
    for src in paths:
        folder = out_dir or src.parent
        try:
            if mode == "Encrypt":
                if is_encrypted(src):
                    raise FileProblem("Already encrypted by this app, so it was skipped.")
                out = encrypt_file(src, unique_path(folder / encrypted_name(src)), session)
            else:
                out = decrypt_file(src, unique_path(folder / decrypted_name(src)), session)
            rows.append([src.name, "Encrypted" if mode == "Encrypt" else "Decrypted", str(out), out.stat().st_size])
        except FileProblem as e:
            rows.append([src.name, f"FAILED: {e}", "", ""])
    if len(rows) == 1 and rows[0][1].startswith("FAILED"):
        fail(f"{rows[0][0]}: {rows[0][1][len('FAILED: '):]}")  # one file: say why plainly
    return rows
