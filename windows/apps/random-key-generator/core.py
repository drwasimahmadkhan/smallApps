"""Random Key Generator core: secret keys of any size from the operating system's secure random source, written
as hex, Base64, Base64 URL-safe or Base32, and SSH key pairs (Ed25519 or RSA) saved as OpenSSH files."""
from __future__ import annotations

import base64
import hashlib
import os
import re
import secrets
import stat
from pathlib import Path

from smallapps_win.files import is_write_error, remove_partial, unique_path, write_error_message
from smallapps_win.spec import fail

KINDS = ["Secret key (random bytes)", "SSH key pair (Ed25519)", "SSH key pair (RSA)"]
ENCODINGS = ["Hex", "Hex (UPPER CASE)", "Base64", "Base64 URL-safe (no padding)", "Base32"]
MIN_BITS, MAX_BITS, MAX_COUNT = 64, 8192, 100
RSA_BITS = (2048, 3072, 4096)
BAD_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


def check_bits(bits: int) -> int:
    if not MIN_BITS <= bits <= MAX_BITS:
        fail(f"Key size must be {MIN_BITS} to {MAX_BITS} bits (256 bits suits AES-256, HMAC-SHA256 and API secrets).")
    if bits % 8:
        fail(f"Key size must be a whole number of bytes: a multiple of 8 bits (for example {bits // 8 * 8 or 64} or {bits // 8 * 8 + 8}).")
    return bits


def encode(key: bytes, encoding: str) -> str:
    if encoding == "Hex":
        return key.hex()
    if encoding == "Hex (UPPER CASE)":
        return key.hex().upper()
    if encoding == "Base64":
        return base64.b64encode(key).decode("ascii")
    if encoding == "Base64 URL-safe (no padding)":
        return base64.urlsafe_b64encode(key).decode("ascii").rstrip("=")
    if encoding == "Base32":
        return base64.b32encode(key).decode("ascii").rstrip("=")
    fail("Choose how to write the key: Hex, Base64, Base64 URL-safe or Base32.")


def check_value(key: bytes) -> str:
    """First 8 hex digits of SHA-256(key): two people can compare keys by reading this aloud, not the key."""
    return hashlib.sha256(key).hexdigest()[:8]


def secret_keys(bits: int, count: int, encoding: str, rand=secrets.token_bytes) -> list[list]:
    check_bits(bits)
    if not 1 <= count <= MAX_COUNT:
        fail(f"Make 1 to {MAX_COUNT} keys at a time.")
    rows = []
    for i in range(1, count + 1):
        key = rand(bits // 8)
        text = encode(key, encoding)
        rows.append([i, text, len(text), check_value(key)])
    return rows


# ---------- SSH key pairs ----------

def check_name(name: str, kind: str) -> str:
    n = (name or "").strip() or ("id_ed25519" if kind == KINDS[1] else "id_rsa")
    if BAD_NAME.search(n) or n.endswith((".", " ")) or n.split(".")[0].lower() in RESERVED or len(n) > 200:
        fail(f'"{n}" cannot be a file name on Windows. Use letters, digits, - and _ (for example id_ed25519).')
    return n


def check_comment(comment: str) -> str:
    c = (comment or "").strip()
    if len(c) > 200 or any(not ch.isprintable() for ch in c):
        fail("The comment must be one short line (for example ali@office-laptop).")
    return c


def fingerprint(public_line: str) -> str:
    """'SHA256:...' exactly as `ssh-keygen -lf` prints it: Base64 (no padding) of SHA-256 of the key blob."""
    blob = base64.b64decode(public_line.split()[1])
    return "SHA256:" + base64.b64encode(hashlib.sha256(blob).digest()).decode("ascii").rstrip("=")


def make_ssh_key(kind: str, bits: int = 4096, seed: bytes | None = None):
    """A new private key. `seed` (32 bytes) gives a fixed Ed25519 key, used only to check against RFC 8032."""
    from cryptography.hazmat.primitives.asymmetric import ed25519, rsa

    if kind == KINDS[1]:
        return ed25519.Ed25519PrivateKey.from_private_bytes(seed) if seed else ed25519.Ed25519PrivateKey.generate()
    if kind == KINDS[2]:
        if bits not in RSA_BITS:
            fail("RSA keys must be 2048, 3072 or 4096 bits (4096 is a safe choice).")
        return rsa.generate_private_key(public_exponent=65537, key_size=bits)
    fail("Choose a kind of key.")


def ssh_texts(key, comment: str) -> tuple[str, str]:
    """(private key file text in OpenSSH format, public key line 'type base64 comment')."""
    from cryptography.hazmat.primitives import serialization as s

    private = key.private_bytes(s.Encoding.PEM, s.PrivateFormat.OpenSSH, s.NoEncryption()).decode("ascii")
    public = key.public_key().public_bytes(s.Encoding.OpenSSH, s.PublicFormat.OpenSSH).decode("ascii")
    return private, (f"{public} {comment}" if comment else public)


def _write_new(path: Path, text: str, private: bool) -> None:
    """Create path (it must not exist yet); a private key is made readable by its owner only where the system
    allows it (on Windows the file takes the permissions of its folder, which is private in your user folder)."""
    tmp = unique_path(path.with_name(path.name + ".part"))  # never touch a file that is already there
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600 if private else 0o644)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:  # a comment may be in any language
            f.write(text)
        if private and os.name != "nt":
            os.chmod(tmp, stat.S_IRUSR | stat.S_IWUSR)
        if path.exists():
            raise FileExistsError(path)
        os.replace(tmp, path)
    except FileExistsError:
        remove_partial(tmp)
        fail(f"{path.name} already exists in {path.parent}. Choose another key file name; nothing was overwritten.")
    except OSError as e:
        remove_partial(tmp)
        fail(write_error_message(path, e) if is_write_error(e) else f"Could not save {path.name} ({e}).")


def save_pair(folder: Path, name: str, private: str, public: str) -> tuple[Path, Path]:
    priv, pub = folder / name, folder / (name + ".pub")
    for p in (priv, pub):
        if p.exists():
            fail(f"{p.name} already exists in {folder}. Choose another key file name; nothing was overwritten.")
    _write_new(priv, private, True)
    try:
        _write_new(pub, public + "\n", False)
    except Exception:
        priv.unlink(missing_ok=True)  # do not leave half a pair behind
        raise
    return priv, pub
