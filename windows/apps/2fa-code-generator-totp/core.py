"""2FA Code Generator core: time-based one-time codes (TOTP, RFC 6238) from setup keys, otpauth:// links,
QR code pictures and Google Authenticator export codes, with an optional password-locked vault file."""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import os
import re
import struct
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from smallapps_win.spec import InputError, fail, number

ALGOS = {"SHA1": hashlib.sha1, "SHA256": hashlib.sha256, "SHA512": hashlib.sha512}
DIGITS = ["6", "7", "8"]
MAX_ACCOUNTS = 200
MAX_TIME = 253402300799  # 9999-12-31 23:59:59 UTC


@dataclass
class Account:
    label: str
    secret: str  # base32, upper case, no padding
    digits: int = 6
    period: int = 30
    algorithm: str = "SHA1"


# ---------- the code itself (RFC 4226 / RFC 6238) ----------

def hotp(key: bytes, counter: int, digits: int = 6, algorithm: str = "SHA1") -> str:
    mac = hmac.new(key, struct.pack(">Q", counter), ALGOS[algorithm]).digest()
    offset = mac[-1] & 0x0F
    value = struct.unpack(">I", mac[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(value % 10 ** digits).zfill(digits)


def totp(key: bytes, unix_time: float, period: int = 30, digits: int = 6, algorithm: str = "SHA1") -> str:
    if unix_time < 0:
        fail("The time must be after 1 January 1970.")
    return hotp(key, int(unix_time // period), digits, algorithm)


def b32decode(secret: str) -> bytes:
    """A setup key as sites show it ('jbsw y3dp ehpk 3pxp', with spaces, dashes or lower case) -> bytes."""
    s = re.sub(r"[\s\-]", "", secret or "").upper().rstrip("=")
    if not s:
        fail("The setup key is empty.")
    if not re.fullmatch(r"[A-Z2-7]+", s):
        bad = next(c for c in s if not re.fullmatch(r"[A-Z2-7]", c))
        fail(f"The setup key has {bad!r}, which is not used in setup keys (they use the letters A-Z and digits 2-7).")
    if len(s) % 8 in (1, 3, 6):
        fail(f"The setup key has {len(s)} characters, which cannot be right. Check it was copied completely.")
    try:
        return base64.b32decode(s + "=" * (-len(s) % 8))
    except binascii.Error:
        fail("The setup key could not be read. Check it was copied completely.")


def b32clean(key: bytes) -> str:
    return base64.b32encode(key).decode("ascii").rstrip("=")


def check_settings(digits, period, algorithm) -> tuple[int, int, str]:
    d = number(digits, "Digits", integer=True)
    p = number(period, "Seconds per code", integer=True)
    if d not in (6, 7, 8):
        fail("Codes have 6, 7 or 8 digits.")
    if not 10 <= p <= 300:
        fail("Seconds per code must be 10 to 300 (almost every site uses 30).")
    a = str(algorithm).upper().replace("-", "")
    if a not in ALGOS:
        fail("The algorithm must be SHA1, SHA256 or SHA512.")
    return d, p, a


# ---------- reading accounts ----------

def from_uri(uri: str) -> Account:
    u = urlparse(uri.strip())
    if u.scheme.lower() != "otpauth":
        fail("A link must start with otpauth://")
    if u.netloc.lower() == "hotp":
        fail("This is a counter-based (HOTP) code, not a time-based one. This app makes time-based codes only.")
    if u.netloc.lower() != "totp":
        fail(f"Unknown kind of code in the link: {u.netloc!r}.")
    q = {k.lower(): v[-1] for k, v in parse_qs(u.query).items()}
    if "secret" not in q:
        fail("The otpauth:// link has no secret= in it.")
    label = unquote(u.path.lstrip("/")).strip()
    issuer = q.get("issuer", "").strip()
    if issuer and not label.lower().startswith(issuer.lower()):
        label = f"{issuer}: {label}" if label else issuer
    d, p, a = check_settings(q.get("digits", 6), q.get("period", 30), q.get("algorithm", "SHA1"))
    return Account(label or "Account", b32clean(b32decode(q["secret"])), d, p, a)


def _varint(buf: bytes, i: int) -> tuple[int, int]:
    n = shift = 0
    while True:
        if i >= len(buf) or shift > 63:
            raise ValueError("bad varint")
        b = buf[i]
        n |= (b & 0x7F) << shift
        i += 1
        if not b & 0x80:
            return n, i
        shift += 7


def _fields(buf: bytes) -> list[tuple[int, object]]:
    """Protocol Buffers fields (number, value) of one message: varints and length-delimited bytes only."""
    out, i = [], 0
    while i < len(buf):
        key, i = _varint(buf, i)
        num, kind = key >> 3, key & 7
        if kind == 0:
            val, i = _varint(buf, i)
        elif kind == 2:
            n, i = _varint(buf, i)
            if i + n > len(buf):
                raise ValueError("truncated")
            val, i = buf[i:i + n], i + n
        elif kind in (1, 5):
            size = 8 if kind == 1 else 4
            val, i = buf[i:i + size], i + size
        else:
            raise ValueError("unsupported field")
        out.append((num, val))
    return out


def from_migration(uri: str) -> list[Account]:
    """Google Authenticator 'Transfer accounts' QR: otpauth-migration://offline?data=<base64 protobuf>."""
    q = parse_qs(urlparse(uri.strip()).query)
    data = (q.get("data") or [""])[0].replace(" ", "+")
    try:
        payload = _fields(base64.b64decode(data + "=" * (-len(data) % 4)))
        accounts = []
        for num, val in payload:
            if num != 1:
                continue
            if not isinstance(val, bytes):
                raise ValueError("account is not a message")
            f = {}
            for n, v in _fields(val):
                f[n] = v
            # secret, name and issuer are bytes; algorithm, digits and type are numbers: anything else is damage
            if any(not isinstance(f.get(n, b""), bytes) for n in (1, 2, 3)) \
                    or any(not isinstance(f.get(n, 0), int) for n in (4, 5, 6)):
                raise ValueError("wrong field type")
            if f.get(6, 2) == 1:
                fail("A Google Authenticator account in the export is counter-based (HOTP); only time-based codes are made.")
            name = bytes(f.get(2, b"")).decode("utf-8", "replace")
            issuer = bytes(f.get(3, b"")).decode("utf-8", "replace")
            label = f"{issuer}: {name}" if issuer and not name.lower().startswith(issuer.lower()) else (name or issuer)
            algo = {0: "SHA1", 1: "SHA1", 2: "SHA256", 3: "SHA512"}.get(f.get(4, 0))
            if algo is None:
                fail("An account in the export uses MD5 codes, which this app does not make.")
            digits = {0: 6, 1: 6, 2: 8}.get(f.get(5, 0), 6)
            secret = bytes(f.get(1, b""))
            if not secret:
                fail("An account in the export has no secret.")
            accounts.append(Account(label or "Account", b32clean(secret), digits, 30, algo))
    except (ValueError, binascii.Error, TypeError):
        fail("The Google Authenticator export code could not be read. Scan or copy it again.")
    if not accounts:
        fail("The Google Authenticator export has no accounts in it.")
    return accounts


def parse_lines(text: str, digits: int = 6, period: int = 30, algorithm: str = "SHA1") -> list[Account]:
    """One account per line: an otpauth:// link, an otpauth-migration:// export, or 'Name: SETUP KEY' or just
    the setup key. Blank lines and lines starting with # are skipped."""
    out: list[Account] = []
    for no, raw in enumerate((text or "").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        try:
            low = line.lower()
            if low.startswith("otpauth-migration://"):
                out += from_migration(line)
            elif low.startswith("otpauth://"):
                out.append(from_uri(line))
            else:
                label, _, key = line.rpartition(":") if ":" in line else ("", "", line)
                out.append(Account(label.strip() or f"Account {len(out) + 1}", b32clean(b32decode(key)),
                                   digits, period, algorithm))
        except InputError as e:  # say which line is wrong
            fail(f"Line {no}: {e}")
    return out


def read_qr(path: Path) -> str:
    """Text of the QR code in a picture (a screenshot of the site's setup page works)."""
    import cv2
    import numpy as np
    from PIL import Image, UnidentifiedImageError

    try:
        with Image.open(path) as im:
            im.load()
            if im.mode in ("I;16", "I;16B", "I;16L", "I", "F"):
                from smallapps_win.images import to_8bit
                im = to_8bit(im)
            if "A" in im.getbands() or (im.mode == "P" and "transparency" in im.info):
                from smallapps_win.images import flatten
                im = flatten(im)  # a transparent screenshot: see-through parts become white, not black
            gray = np.array(im.convert("L"))
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as e:
        fail(f"{path.name} could not be opened as a picture ({e.__class__.__name__}).")
    det = cv2.QRCodeDetector()
    for img in (gray, cv2.copyMakeBorder(gray, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255)):
        try:
            text, _, _ = det.detectAndDecode(img)
        except cv2.error:
            text = ""
        if text:
            return text
    fail(f"No QR code could be read in {path.name}. Crop the picture closer to the QR code, or type the setup key.")


def qr_account_text(text: str, name: str) -> str:
    """The QR's text when it is a 2FA setup code (an otpauth link, an export, or a bare setup key)."""
    t = (text or "").strip()
    if t.lower().startswith(("otpauth://", "otpauth-migration://")) or re.fullmatch(r"[A-Za-z2-7=\s]{16,}", t):
        return t
    shown = t if len(t) <= 60 else t[:57] + "..."
    fail(f"The QR code in {name} is not a 2FA setup code (it holds \"{shown}\"). Use the QR code the site shows "
         "when you turn on two-step sign-in, or type its setup key.")


# ---------- time ----------

def parse_time(value: str, now: float | None = None) -> float:
    """'' -> now; '1700000000' -> Unix seconds; '2026-12-16 14:30' -> that time on this computer's clock;
    '2026-12-16T09:30:00Z' or '+05:00' -> that exact moment."""
    s = (value or "").strip()
    if not s:
        return now if now is not None else datetime.now(timezone.utc).timestamp()
    if re.fullmatch(r"-?\d+(\.\d+)?", s):
        t = float(s)
    else:
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00").replace("z", "+00:00"))
        except ValueError:
            fail("Type the time as Unix seconds (1700000000) or as 2026-12-16 14:30.")
        if dt.tzinfo is None:
            try:
                dt = dt.astimezone()
            except (OverflowError, OSError, ValueError):
                fail("That time is outside what this computer's clock can show. Add +05:00 or Z to the time.")
        t = dt.timestamp()
    if not 0 <= t <= MAX_TIME:
        fail("The time must be between 1970 and the year 9999.")
    return t


# ---------- vault ----------

VAULT_MAGIC = b"SMALLAPPS-TOTP1"
LOG_N, R, P = 17, 8, 1


def _vault_key(password: str, salt: bytes, log_n: int, r: int, p: int) -> bytes:
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

    try:  # join emoji that the Windows text box hands over as two halves
        pw = password.encode("utf-16", "surrogatepass").decode("utf-16").encode("utf-8")
    except UnicodeError:
        fail("The vault password has a broken character in it (half of an emoji?). Retype it.")
    try:
        return Scrypt(salt=salt, length=32, n=1 << log_n, r=r, p=p).derive(pw)
    except MemoryError:
        fail("Not enough free memory to open the vault. Close some programs and try again.")


def read_vault(path: Path, password: str) -> list[Account]:
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    if not password:
        fail("Type the vault password.")
    try:
        data = path.read_bytes()
    except OSError as e:
        fail(f"Could not read the vault {path.name} ({e.strerror or e}).")
    n = len(VAULT_MAGIC)
    if data[:n] != VAULT_MAGIC or len(data) < n + 3 + 16 + 12 + 16:
        fail(f"{path.name} is not a vault made by this app.")
    log_n, r, p = data[n], data[n + 1], data[n + 2]
    # this app writes 2^17 x 8 (128 MB of scrypt memory); a damaged header may not ask for more than 256 MB
    if not (10 <= log_n <= 20 and 1 <= r <= 16 and 1 <= p <= 4 and 128 * r * (1 << log_n) <= 1 << 28):
        fail(f"The vault {path.name} is damaged.")
    salt, nonce = data[n + 3:n + 19], data[n + 19:n + 31]
    try:
        plain = AESGCM(_vault_key(password, salt, log_n, r, p)).decrypt(nonce, data[n + 31:], data[:n + 31])
        items = json.loads(plain.decode("utf-8"))["accounts"]
        return [Account(**it) for it in items]
    except InvalidTag:
        fail("Wrong vault password, or the vault file was changed.")
    except (ValueError, KeyError, TypeError):
        fail(f"The vault {path.name} is damaged.")


def write_vault(path: Path, password: str, accounts: list[Account], log_n: int | None = None) -> None:
    """Write through a temporary file, keeping the previous vault as '<name>.bak'."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    from smallapps_win.files import is_write_error, remove_partial, write_error_message

    log_n = LOG_N if log_n is None else log_n
    salt, nonce = os.urandom(16), os.urandom(12)
    head = VAULT_MAGIC + bytes([log_n, R, P]) + salt + nonce
    body = json.dumps({"accounts": [asdict(a) for a in accounts]}, ensure_ascii=False).encode("utf-8")
    data = head + AESGCM(_vault_key(password, salt, log_n, R, P)).encrypt(nonce, body, head)
    tmp = path.with_name(path.name + ".part")
    try:
        tmp.write_bytes(data)
        if path.exists():
            bak = path.with_name(path.name + ".bak")
            bak.write_bytes(path.read_bytes())
        os.replace(tmp, path)
    except OSError as e:
        remove_partial(tmp)
        fail(write_error_message(path, e) if is_write_error(e) else f"Could not save the vault ({e}).")


def merge(old: list[Account], new: list[Account]) -> tuple[list[Account], int]:
    """Old accounts plus the new ones whose key is not in the vault yet; returns (accounts, how many added)."""
    have = {a.secret for a in old}
    out, added = list(old), 0
    for a in new:
        if a.secret not in have:
            out.append(a)
            have.add(a.secret)
            added += 1
    return out, added


def remove(old: list[Account], names: list[str]) -> tuple[list[Account], list[str]]:
    """Accounts whose label is not one of `names` (any case); returns (kept, labels removed)."""
    want = {n.strip().lower() for n in names if n.strip()}
    if not want:
        fail("Type the names of the accounts to remove, one per line, in the Accounts box.")
    kept = [a for a in old if a.label.lower() not in want]
    gone = [a.label for a in old if a.label.lower() in want]
    missing = want - {g.lower() for g in gone}
    if missing:
        fail(f"No account named {sorted(missing)[0]!r} is in the vault. Names must match exactly.")
    return kept, gone


def codes(accounts: list[Account], t: float) -> list[list]:
    rows = []
    for a in accounts:
        key = b32decode(a.secret)
        left = a.period - int(t) % a.period
        rows.append([a.label, totp(key, t, a.period, a.digits, a.algorithm), left,
                     totp(key, t + a.period, a.period, a.digits, a.algorithm),
                     f"{a.digits} digits, {a.period} s, {a.algorithm}"])
    return rows
