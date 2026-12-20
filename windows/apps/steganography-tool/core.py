"""Steganography Tool core: hide text in the lowest bit of an image's red, green and blue values, and read it back.

Layout of the hidden bytes (each byte most significant bit first, one bit per colour value, pixels left to
right and top to bottom, red then green then blue; alpha is never touched):
  b"STG1" | flags (1 byte, bit 0 = locked with a password) | length of data (4 bytes, big-endian)
  | CRC-32 of data (4 bytes) | data
data is the message in UTF-8, or, with a password: salt (16) | scrypt log2(N) (1) | nonce (12) | AES-256-GCM
ciphertext + tag, with the key from scrypt(password, salt, N, r=8, p=1). Changing a value's last bit changes it by at most 1 in 255, which the eye does
not see. The result must stay a PNG: JPEG, WhatsApp and most social sites re-compress pictures and wipe it.
The password keeps the message unreadable; it does not hide that something may be hidden.
"""
from __future__ import annotations

import os
import struct
import zlib
from pathlib import Path

from smallapps_win.files import output_file
from smallapps_win.images import DEEP_MODES, open_image, save_image, to_8bit
from smallapps_win.spec import fail

MODES = ["Hide text in an image", "Read hidden text from an image"]
MAGIC = b"STG1"
HEADER = struct.Struct(">4sBII")  # 13 bytes
LOG_N, R, P = 15, 8, 1
MAX_MESSAGE = 1024 * 1024
MIN_PASSWORD = 6
LOSSY = (".jpg", ".jpeg", ".jpe", ".webp", ".gif", ".heic")


def _key(password: str, salt: bytes, log_n: int) -> bytes:
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
    return Scrypt(salt=salt, length=32, n=1 << log_n, r=R, p=P).derive(password.encode("utf-8"))


def pack(message: str, password: str = "") -> bytes:
    if not message:
        fail("Type the text to hide.")
    try:
        data = message.encode("utf-8")
    except UnicodeEncodeError:
        fail("The text has a broken character in it (half of an emoji?). Retype it.")
    if len(data) > MAX_MESSAGE:
        fail("The text is too long (at most 1 MB).")
    flags = 0
    if password:
        if len(password) < MIN_PASSWORD:
            fail(f"Use a password of at least {MIN_PASSWORD} characters, or leave it empty.")
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        salt, nonce = os.urandom(16), os.urandom(12)
        data = salt + bytes([LOG_N]) + nonce + AESGCM(_key(password, salt, LOG_N)).encrypt(nonce, data, MAGIC)
        flags = 1
    return HEADER.pack(MAGIC, flags, len(data), zlib.crc32(data)) + data


def unpack(blob_reader, password: str = "") -> tuple[str, bool]:
    """blob_reader(n) gives the first n hidden bytes. Returns (message, was locked)."""
    head = blob_reader(HEADER.size)
    magic, flags, length, crc = HEADER.unpack(head)
    if magic != MAGIC:
        fail("No hidden text was found in this image (or it was re-saved as JPEG or resized, which wipes it).")
    data = blob_reader(HEADER.size + length)[HEADER.size:] if length <= MAX_MESSAGE + 64 else b""
    if len(data) != length or zlib.crc32(data) != crc:
        fail("Hidden text was found but it is damaged (the image was probably edited or compressed).")
    if flags & 1:
        if not password:
            fail("This hidden text is locked with a password. Type the password.")
        from cryptography.exceptions import InvalidTag
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        salt, log_n, nonce, ct = data[:16], data[16] if len(data) > 16 else 0, data[17:29], data[29:]
        if not 10 <= log_n <= 20 or len(ct) < 16:
            fail("Hidden text was found but its lock data is damaged.")
        try:
            data = AESGCM(_key(password, salt, log_n)).decrypt(nonce, ct, MAGIC)
        except InvalidTag:
            fail("Wrong password.")
    try:
        return data.decode("utf-8"), bool(flags & 1)
    except UnicodeDecodeError:
        fail("The hidden data is not text.")


def to_pixels(img):
    """8-bit RGB or RGBA copy (16-bit pictures are scaled, not clipped to white) and whether it has alpha."""
    if img.mode in DEEP_MODES:
        img = to_8bit(img)
    alpha = img.mode in ("RGBA", "LA", "PA") or (img.mode == "P" and "transparency" in img.info)
    out = img.convert("RGBA" if alpha else "RGB")
    return out, alpha


def capacity(width: int, height: int) -> int:
    """Bytes of text that fit: 3 bits per pixel, less the 13-byte header."""
    return max(0, width * height * 3 // 8 - HEADER.size)


def embed(img, blob: bytes):
    import numpy as np
    from PIL import Image

    rgb, alpha = to_pixels(img)
    arr = np.array(rgb, dtype=np.uint8)
    flat = arr[..., :3].reshape(-1).copy()
    bits = np.unpackbits(np.frombuffer(blob, dtype=np.uint8))  # most significant bit first
    if len(bits) > len(flat):
        fail(f"The text does not fit: this image holds {capacity(rgb.width, rgb.height):,} bytes of text "
             f"and {len(blob) - HEADER.size:,} are needed. Use a larger image (each pixel holds 3 bits).")
    flat[:len(bits)] = (flat[:len(bits)] & 0xFE) | bits
    arr[..., :3] = flat.reshape(arr[..., :3].shape)
    out = Image.fromarray(arr, "RGBA" if alpha else "RGB")
    if "icc_profile" in img.info:
        out.info["icc_profile"] = img.info["icc_profile"]
    return out


def reader(img):
    import numpy as np

    rgb, _ = to_pixels(img)
    flat = np.array(rgb, dtype=np.uint8)[..., :3].reshape(-1)

    def read(n: int) -> bytes:
        need = n * 8
        if need > len(flat):
            return b"\x00" * n  # too small to hold it: the magic check fails
        return np.packbits(flat[:need] & 1).tobytes()
    return read


def out_path(value: str, src: Path) -> Path:
    v = (value or "").strip().strip('"')
    if v and Path(v).suffix.lower() in LOSSY:
        fail("Save as PNG: JPEG, WebP and GIF change the pixels and would wipe the hidden text.")
    return output_file(v, src.with_name(f"{src.stem} hidden.png"), ".png")


def need_image(value: str) -> Path:
    p = Path((value or "").strip().strip('"'))
    if not str(p) or str(p) == ".":
        fail("Choose an image.")
    if not p.is_file():
        fail(f"File not found: {p}")
    return p


def load(path: Path, upright: bool):
    try:
        return open_image(path, upright=upright)
    except ValueError as e:
        fail(f"{path.name}: {e}.")


def hide(src_value: str, message: str, password: str, save_as: str) -> dict:
    src = need_image(src_value)
    blob = pack(message, password)
    img = load(src, upright=True)
    out = embed(img, blob)
    dest = out_path(save_as, src)
    save_image(out, dest)
    return {"saved": dest, "size": out.size, "bytes": len(blob) - HEADER.size, "cap": capacity(*out.size),
            "locked": bool(password)}


def reveal(src_value: str, password: str) -> tuple[str, bool, tuple[int, int]]:
    src = need_image(src_value)
    img = load(src, upright=False)  # read the pixels exactly as they are stored
    msg, locked = unpack(reader(img), password)
    return msg, locked, img.size
