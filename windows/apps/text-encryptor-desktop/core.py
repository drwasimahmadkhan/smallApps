"""Text Encryptor core: turn a text snippet into a password-locked line of letters and back.

Encrypted text is  PREFIX + base64url( header | ciphertext+tag )  without padding, where
  header = version (1 byte = 1) | scrypt log2(N), r, p (1 byte each) | salt (16 bytes) | nonce (12 bytes)
and the text (UTF-8) is sealed with AES-256-GCM, key = scrypt(password as UTF-8, salt, N, r, p, 32 bytes),
associated data = header. Any change to the line, or a wrong password, makes decryption refuse it.
"""
from __future__ import annotations

import base64
import binascii
import os
import re
import struct

from smallapps_win.spec import fail

PREFIX = "smallapps-text1:"
HEADER = struct.Struct(">BBBB16s12s")  # 32 bytes
VERSION = 1
LOG_N, R, P = 17, 8, 1
MIN_PASSWORD, MAX_PASSWORD = 8, 1024
MAX_CHARS = 1_000_000
MODES = ["Encrypt", "Decrypt"]


def _key(password: str, salt: bytes, log_n: int, r: int, p: int) -> bytes:
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

    try:
        return Scrypt(salt=salt, length=32, n=1 << log_n, r=r, p=p).derive(password.encode("utf-8"))
    except MemoryError:
        fail("Not enough free memory to work out the key. Close some programs and try again.")


def clean(text: str, what: str = "text") -> str:
    """Join emoji that the Windows text box hands over as two halves (surrogate pairs); refuse broken ones."""
    try:
        return (text or "").encode("utf-16", "surrogatepass").decode("utf-16")
    except UnicodeDecodeError:
        fail(f"The {what} has a broken character in it (half of an emoji?). Retype that part.")


def check_password(password: str, confirm: str | None = None) -> None:
    password = clean(password, "password")
    if not password:
        fail("Type a password.")
    if len(password) > MAX_PASSWORD:
        fail(f"The password is too long (at most {MAX_PASSWORD} characters).")
    if confirm is not None:
        if len(password) < MIN_PASSWORD:
            fail(f"Use a password of at least {MIN_PASSWORD} characters.")
        if password != confirm:
            fail("The two passwords do not match.")


def encrypt(text: str, password: str, log_n: int | None = None) -> str:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    text, password = clean(text), clean(password, "password")
    if not text:
        fail("Type or paste the text to encrypt.")
    if len(text) > MAX_CHARS:
        fail(f"The text is longer than {MAX_CHARS:,} characters. Use File Encryptor for big files.")
    log_n = LOG_N if log_n is None else log_n
    salt, nonce = os.urandom(16), os.urandom(12)
    header = HEADER.pack(VERSION, log_n, R, P, salt, nonce)
    sealed = AESGCM(_key(password, salt, log_n, R, P)).encrypt(nonce, text.encode("utf-8"), header)
    return PREFIX + base64.urlsafe_b64encode(header + sealed).decode("ascii").rstrip("=")


def unpack(blob: str) -> bytes:
    """The bytes of an encrypted line; spaces and line breaks added by e-mail or chat apps are ignored."""
    s = re.sub(r"\s+", "", blob or "")
    if not s:
        fail("Paste the encrypted text to decrypt.")
    if not s.startswith(PREFIX):
        fail(f"This is not text encrypted by Text Encryptor (it should start with {PREFIX}).")
    body = s[len(PREFIX):].replace("+", "-").replace("/", "_").rstrip("=")
    if not re.fullmatch(r"[A-Za-z0-9_-]*", body) or len(body) % 4 == 1:
        fail("The encrypted text has been changed or cut (it has characters that do not belong).")
    try:
        data = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
    except (binascii.Error, ValueError):
        fail("The encrypted text has been changed or cut.")
    if len(data) < HEADER.size + 16:
        fail("The encrypted text is incomplete: part of it is missing.")
    return data


def decrypt(blob: str, password: str) -> str:
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    data = unpack(blob)
    password = clean(password, "password")
    header = data[:HEADER.size]
    version, log_n, r, p, salt, nonce = HEADER.unpack(header)
    if version != VERSION:
        fail(f"This text uses format version {version}, which this version of the app cannot open.")
    # this app writes 2^17 x 8 (128 MB of scrypt memory); a changed header may not ask for more than 256 MB
    if not (10 <= log_n <= 20 and 1 <= r <= 16 and 1 <= p <= 4 and 128 * r * (1 << log_n) <= 1 << 28):
        fail("The encrypted text has been changed or cut.")
    try:
        plain = AESGCM(_key(password, salt, log_n, r, p)).decrypt(nonce, data[HEADER.size:], header)
    except InvalidTag:
        fail("Wrong password, or the encrypted text was changed or cut. Check you copied all of it.")
    try:
        return plain.decode("utf-8")
    except UnicodeDecodeError:
        fail("The decrypted data is not text.")
