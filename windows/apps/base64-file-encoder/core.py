"""Base64 File Encoder core: files to Base64 text (plain, MIME-wrapped, data URI, URL-safe) and back."""
from __future__ import annotations

import base64
import binascii
import mimetypes
import re
from pathlib import Path

from smallapps_win.spec import fail

MAX_MB = 100
FORMATS = ["Plain Base64", "Wrapped at 76 characters (email/MIME)", "Data URI (for HTML/CSS)", "URL-safe Base64"]
SIGNATURES = [(b"\x89PNG\r\n\x1a\n", ".png"), (b"\xff\xd8\xff", ".jpg"), (b"GIF8", ".gif"), (b"%PDF-", ".pdf"),
              (b"PK\x03\x04", ".zip"), (b"RIFF", ".webp"), (b"BM", ".bmp"), (b"\x1f\x8b", ".gz"),
              (b"ID3", ".mp3"), (b"OggS", ".ogg")]
EXTRA_TYPES = {".webp": "image/webp", ".svg": "image/svg+xml", ".woff2": "font/woff2", ".woff": "font/woff",
               ".ico": "image/x-icon", ".json": "application/json", ".csv": "text/csv"}


def mime_of(name: str) -> str:
    ext = Path(name).suffix.lower()
    return EXTRA_TYPES.get(ext) or mimetypes.guess_type(name)[0] or "application/octet-stream"


def encode(data: bytes, fmt: str, name: str = "") -> str:
    if fmt not in FORMATS:
        fail("Choose a Base64 format.")
    if fmt == FORMATS[3]:
        return base64.urlsafe_b64encode(data).decode("ascii")
    text = base64.b64encode(data).decode("ascii")
    if fmt == FORMATS[1]:
        return "\r\n".join(text[i:i + 76] for i in range(0, len(text), 76))
    if fmt == FORMATS[2]:
        return f"data:{mime_of(name)};base64,{text}"
    return text


DATA_URI = re.compile(r"\s*data:([\w.+\-]+/[\w.+\-]+)?((?:;[\w\-]+=[^;,]*)*);base64,", re.I)


def decode(text: str, label: str = "The text") -> tuple[bytes, str | None]:
    """Bytes from Base64 text (plain, wrapped, URL-safe or a data URI), and the data URI's type if there was one."""
    mime = None
    m = DATA_URI.match(text)
    if m:
        mime = (m.group(1) or "").lower() or None
        text = text[m.end():]
    elif text.lstrip().lower().startswith("data:"):
        fail(f"{label} is a data URI that is not Base64 (it has no ;base64, part).")
    s = re.sub(r"\s+", "", text)
    if not s:
        fail(f"{label} has no Base64 in it.")
    s = s.replace("-", "+").replace("_", "/")  # URL-safe alphabet
    bad = re.search(r"[^A-Za-z0-9+/=]", s)
    if bad:
        fail(f'{label} is not Base64: it has the character "{bad.group(0)}" at position {bad.start() + 1}.')
    core_part = s.rstrip("=")
    if "=" in core_part:
        fail(f"{label} is not Base64: '=' may only appear at the end.")
    if len(core_part) % 4 == 1:
        fail(f"{label} is not Base64: it has {len(core_part)} characters, which cannot be a whole number of bytes "
             "(part of it may be missing).")
    padded = core_part + "=" * (-len(core_part) % 4)  # missing '=' padding is forgiven
    try:
        return base64.b64decode(padded, validate=True), mime
    except binascii.Error as e:
        fail(f"{label} is not Base64: {e}")


def guess_ext(data: bytes, mime: str | None) -> str:
    if mime:
        ext = {v: k for k, v in EXTRA_TYPES.items()}.get(mime) or mimetypes.guess_extension(mime)
        if ext:
            return ".jpg" if ext in (".jpe", ".jpeg") else ext
    for sig, ext in SIGNATURES:
        if data.startswith(sig):
            if ext == ".webp" and data[8:12] != b"WEBP":
                continue
            return ext
    return ".bin"


def decoded_name(src: Path, data: bytes, mime: str | None) -> str:
    """photo.jpg.b64.txt -> photo.jpg; notes.txt.b64.txt -> notes.txt; logo.txt holding PNG bytes -> logo.png."""
    name = src.name
    low = name.lower()
    for tail in (".b64.txt", ".base64.txt", ".b64", ".base64"):  # what this app (and others) add when encoding
        if low.endswith(tail) and len(name) > len(tail):
            original = name[: -len(tail)]
            return original if Path(original).suffix else original + guess_ext(data, mime)
    stem = Path(name).stem if Path(name).suffix.lower() == ".txt" else name
    return (stem or "decoded") + guess_ext(data, mime)


def as_text(raw: bytes) -> str:
    """Base64 saved by Notepad may be UTF-16 ('Unicode') or have a UTF-8 BOM."""
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    return raw.decode("latin-1")


def read_limited(path: Path) -> bytes:
    if not path.is_file():
        fail(f"File not found: {path}")
    size = path.stat().st_size
    if size > MAX_MB * 1024 * 1024:
        fail(f"{path.name} is {size / 1024 / 1024:,.0f} MB; files up to {MAX_MB} MB can be converted.")
    try:
        return path.read_bytes()
    except OSError as e:
        fail(f"Could not read {path.name}: {e.strerror or e}")
