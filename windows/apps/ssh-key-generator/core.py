"""SSH Key Generator core: make an SSH key pair, write it without ever replacing a file, and describe it.

Keys come from the `cryptography` package (the operating system's random source). Files written:
  private key  - OpenSSH format ("BEGIN OPENSSH PRIVATE KEY") when there is no passphrase;
                 encrypted PKCS#8 PEM ("BEGIN ENCRYPTED PRIVATE KEY", AES-256) when there is one, which
                 ssh, ssh-add and ssh-keygen read for RSA and ECDSA keys. OpenSSH's own encrypted format needs
                 the bcrypt module, which this app does not ship, so Ed25519 keys cannot get a passphrase here.
  public key   - one line "type base64-blob comment", ready for authorized_keys, GitHub or GitLab.
The fingerprint is SHA256 of the public key blob in base64 without padding, as `ssh-keygen -l` prints it.
"""
from __future__ import annotations

import base64
import hashlib
import os
import struct
from pathlib import Path

from smallapps_win.spec import fail

KEY_TYPES = ["Ed25519 (recommended)", "RSA 4096", "RSA 3072", "ECDSA P-256"]
DEFAULT_NAMES = {"Ed25519 (recommended)": "id_ed25519", "RSA 4096": "id_rsa", "RSA 3072": "id_rsa",
                 "ECDSA P-256": "id_ecdsa"}
MIN_PASSPHRASE, MAX_PASSPHRASE, MAX_COMMENT = 8, 1024, 200


def check_type(kind: str) -> str:
    if kind not in KEY_TYPES:
        fail("Choose a key type: " + ", ".join(KEY_TYPES) + ".")
    return kind


def check_comment(comment: str) -> str:
    c = (comment or "").strip()
    if len(c) > MAX_COMMENT:
        fail(f"The comment is too long (at most {MAX_COMMENT} characters).")
    if any(ch in c for ch in "\r\n\t") or any(ord(ch) < 32 or ord(ch) == 127 for ch in c):
        fail("The comment must be one line without tabs or control characters (it ends the .pub line).")
    return c


def check_passphrase(passphrase: str, confirm: str, kind: str) -> str:
    p = passphrase or ""
    if p != (confirm or ""):
        fail("The two passphrases do not match.")
    if not p:
        return ""
    try:
        p.encode("utf-8")
    except UnicodeEncodeError:
        fail("The passphrase has a broken character in it (half of an emoji?). Retype it.")
    if len(p) < MIN_PASSPHRASE:
        fail(f"Use a passphrase of at least {MIN_PASSPHRASE} characters, or leave both boxes empty for no passphrase.")
    if len(p) > MAX_PASSPHRASE:
        fail(f"The passphrase is too long (at most {MAX_PASSPHRASE} characters).")
    if kind.startswith("Ed25519"):
        fail("This app cannot put a passphrase on an Ed25519 key (OpenSSH's format for that needs the bcrypt "
             "module). Choose RSA 4096 or ECDSA P-256 for a passphrase, or make the Ed25519 key without one and "
             "add it afterwards with: ssh-keygen -p -f <key file>")
    return p


def generate(kind: str):
    from cryptography.hazmat.primitives.asymmetric import ec, ed25519, rsa

    check_type(kind)
    if kind.startswith("Ed25519"):
        return ed25519.Ed25519PrivateKey.generate()
    if kind.startswith("RSA"):
        return rsa.generate_private_key(public_exponent=65537, key_size=int(kind.split()[1]))
    return ec.generate_private_key(ec.SECP256R1())


def public_line(key, comment: str = "") -> str:
    from cryptography.hazmat.primitives import serialization as s

    line = key.public_key().public_bytes(s.Encoding.OpenSSH, s.PublicFormat.OpenSSH).decode("ascii")
    c = check_comment(comment)
    return f"{line} {c}" if c else line


def parse_public_line(line: str) -> tuple[str, bytes, str]:
    """'ssh-ed25519 AAAA... comment' -> (type, blob, comment); the blob must start with the same type name."""
    parts = (line or "").strip().split(None, 2)
    if len(parts) < 2:
        fail("That is not an SSH public key line (type, key and an optional comment).")
    try:
        blob = base64.b64decode(parts[1], validate=True)
    except ValueError:
        fail("The key part of the public key line is not valid base64.")
    if len(blob) < 4:
        fail("The public key is too short.")
    (n,) = struct.unpack(">I", blob[:4])
    if blob[4:4 + n].decode("ascii", "replace") != parts[0]:
        fail("The public key's type does not match the key inside it.")
    return parts[0], blob, parts[2] if len(parts) > 2 else ""


def fingerprint(line: str) -> str:
    """SHA256 fingerprint as `ssh-keygen -l` shows it: SHA256: + base64 of the blob's hash, no '=' padding."""
    _, blob, _ = parse_public_line(line)
    return "SHA256:" + base64.b64encode(hashlib.sha256(blob).digest()).decode("ascii").rstrip("=")


def key_bits(key) -> int:
    from cryptography.hazmat.primitives.asymmetric import ed25519

    return 256 if isinstance(key, ed25519.Ed25519PrivateKey) else key.key_size


def private_bytes(key, passphrase: str = "") -> bytes:
    from cryptography.hazmat.primitives import serialization as s
    from cryptography.hazmat.primitives.asymmetric import ed25519

    if not passphrase:
        return key.private_bytes(s.Encoding.PEM, s.PrivateFormat.OpenSSH, s.NoEncryption())
    if isinstance(key, ed25519.Ed25519PrivateKey):
        fail("An Ed25519 key cannot get a passphrase in this app.")
    return key.private_bytes(s.Encoding.PEM, s.PrivateFormat.PKCS8,
                             s.BestAvailableEncryption(passphrase.encode("utf-8")))


def default_path(kind: str, home: Path | None = None) -> Path:
    return Path(home or Path.home()) / ".ssh" / DEFAULT_NAMES[check_type(kind)]


def target_paths(value: str, kind: str, home: Path | None = None) -> tuple[Path, Path]:
    """(private key path, public key path). Refuses names that would replace a file."""
    v = (value or "").strip().strip('"')
    priv = Path(v) if v else default_path(kind, home)
    if priv.suffix.lower() == ".pub":
        fail("Choose the name of the PRIVATE key file; the .pub file is made next to it.")
    if priv.is_dir():
        fail(f"{priv} is a folder. Choose a file name such as {DEFAULT_NAMES[kind]} inside it.")
    pub = priv.with_name(priv.name + ".pub")
    for p in (priv, pub):
        if p.exists() or os.path.lexists(p):
            fail(f"{p} already exists. This app never replaces a key (you could lose access to servers); "
                 "choose another name, such as " + DEFAULT_NAMES[kind] + "_work.")
    return priv, pub


def write_pair(priv: Path, pub: Path, priv_data: bytes, pub_line: str, make_folder: bool = False) -> None:
    """Write both files, each only if it does not exist yet (O_EXCL); on failure nothing half-made is left."""
    from smallapps_win.files import write_error_message

    if not priv.parent.is_dir():
        if not make_folder:
            fail(f"Folder not found: {priv.parent}")
        try:
            priv.parent.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            fail(write_error_message(priv.parent, e))
    made: list[Path] = []
    try:
        for path, data, mode in ((priv, priv_data, 0o600), (pub, (pub_line + "\n").encode("utf-8"), 0o644)):
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), mode)
            made.append(path)
            with os.fdopen(fd, "wb") as f:
                f.write(data)
    except FileExistsError:
        _remove(made)
        fail(f"{path} appeared while the key was being written; nothing was replaced. Try again with another name.")
    except OSError as e:
        _remove(made)
        fail(write_error_message(path, e))


def _remove(paths: list[Path]) -> None:
    for p in paths:
        try:
            p.unlink()
        except OSError:
            pass


def lock_down_command(priv: Path, user: str) -> list[str]:
    """Windows: icacls arguments that leave only the current user able to read the private key, which
    Windows' OpenSSH insists on ("UNPROTECTED PRIVATE KEY FILE" otherwise)."""
    if not user or any(c in user for c in '"\r\n'):
        fail("Could not tell the Windows user name.")
    return ["icacls", str(priv), "/inheritance:r", "/grant:r", f"{user}:F"]


def make_key(kind: str, comment: str, passphrase: str, confirm: str, save_as: str, home: Path | None = None):
    """Check everything, generate, write. Returns (private path, public path, public line, bits)."""
    check_type(kind)
    comment = check_comment(comment)
    pw = check_passphrase(passphrase, confirm, kind)
    priv, pub = target_paths(save_as, kind, home)
    key = generate(kind)
    line = public_line(key, comment)
    write_pair(priv, pub, private_bytes(key, pw), line, make_folder=not (save_as or "").strip())
    return priv, pub, line, key_bits(key)
