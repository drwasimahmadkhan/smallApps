"""Media Library Indexer core: find music and video files and read their length and tags.

Only the Python standard library is used, so the readers are small and careful:
- length from MP3 (Xing/VBRI header, else constant bit rate), M4A/MP4/MOV/3GP, FLAC, WAV and AVI;
- title, artist, album and year from MP3 (ID3v2 and ID3v1), M4A/MP4 (iTunes tags) and FLAC.
Other types (MKV, WebM, OGG, WMA ...) are listed with a blank length. A damaged file never stops the scan."""
from __future__ import annotations

import os
import stat
import struct
from pathlib import Path

from smallapps_win.spec import fail

MOUNT_POINT = 0xA0000003
AUDIO = {".mp3", ".m4a", ".aac", ".flac", ".wav", ".ogg", ".opus", ".wma", ".amr", ".aiff", ".aif"}
VIDEO = {".mp4", ".m4v", ".mov", ".mkv", ".avi", ".wmv", ".webm", ".3gp", ".flv", ".mpg", ".mpeg", ".ts", ".vob"}
KINDS = ["Music and video", "Music only", "Video only"]
MAX_FILES = 50000
MAX_MOOV = 64 * 1024 * 1024


def is_link(path: str, st: os.stat_result | None = None) -> bool:
    try:
        if st is None or (getattr(st, "st_file_attributes", 0) & 0x400 and not getattr(st, "st_reparse_tag", 0)):
            st = os.lstat(path)  # a reparse point whose tag was not filled in: look again
    except OSError:
        return True
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == MOUNT_POINT


def find_media(folder: Path, kinds: str, recursive: bool) -> tuple[list[tuple[Path, int, str]], int]:
    """[(path, size, 'Music'|'Video')] and the count of unreadable folders/items. Links are not followed."""
    if kinds not in KINDS:
        fail("Choose music, video or both.")
    exts = {}
    if kinds != KINDS[2]:
        exts.update({e: "Music" for e in AUDIO})
    if kinds != KINDS[1]:
        exts.update({e: "Video" for e in VIDEO})
    out, errors = [], 0
    stack = [str(folder)]
    while stack:
        here = stack.pop()
        try:
            with os.scandir(here) as it:
                entries = sorted(it, key=lambda e: e.name.lower())
        except OSError:
            errors += 1
            continue
        subdirs = []
        for e in entries:
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                errors += 1
                continue
            if stat.S_ISDIR(st.st_mode):
                if recursive and not is_link(e.path, st):
                    subdirs.append(e.path)
            elif stat.S_ISREG(st.st_mode):
                kind = exts.get(os.path.splitext(e.name)[1].lower())
                if kind:
                    out.append((Path(e.path), st.st_size, kind))
                    if len(out) > MAX_FILES:
                        fail(f"More than {MAX_FILES:,} media files. Choose a smaller folder.")
        stack.extend(reversed(subdirs))
    return out, errors


def fmt_duration(seconds: float | None) -> str:
    if seconds is None:
        return ""
    s = int(seconds + 0.5)
    h, m, s = s // 3600, s // 60 % 60, s % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


# ---------- text helpers ----------
def _text(data: bytes, enc: int) -> str:
    try:
        if enc == 1:
            s = data.decode("utf-16")
        elif enc == 2:
            s = data.decode("utf-16-be")
        elif enc == 3:
            s = data.decode("utf-8")
        else:
            s = data.decode("latin-1")
    except UnicodeDecodeError:
        s = data.decode("latin-1", errors="replace")
    return s.split("\x00")[0].strip()


def _syncsafe(b: bytes) -> int:
    return (b[0] << 21) | (b[1] << 14) | (b[2] << 7) | b[3]


# ---------- MP3 ----------
BITRATES = {  # kbps by (MPEG-1?, layer) for indexes 1..14
    (True, 3): [32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320],
    (True, 2): [32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384],
    (True, 1): [32, 64, 96, 128, 160, 192, 224, 256, 288, 320, 352, 384, 416, 448],
    (False, 3): [8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160],
    (False, 2): [8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160],
    (False, 1): [32, 48, 56, 64, 80, 96, 112, 128, 144, 160, 176, 192, 224, 256],
}
RATES = {3: [44100, 48000, 32000], 2: [22050, 24000, 16000], 0: [11025, 12000, 8000]}
ID3_FRAMES = {"TIT2": "title", "TPE1": "artist", "TALB": "album", "TYER": "year", "TDRC": "year",
              "TT2": "title", "TP1": "artist", "TAL": "album", "TYE": "year"}


def read_id3v2(head: bytes) -> tuple[dict, int]:
    """Tags from an ID3v2 tag at the start of the file, and the tag's total length."""
    if len(head) < 10 or head[:3] != b"ID3":
        return {}, 0
    major, flags = head[3], head[5]
    size = _syncsafe(head[6:10]) + 10 + (10 if flags & 0x10 else 0)
    tags: dict = {}
    pos, end = 10, min(size, len(head))
    if flags & 0x40 and major >= 3:  # extended header
        ext = _syncsafe(head[10:14]) if major == 4 else struct.unpack(">I", head[10:14])[0] + 4
        pos += ext
    while pos + (6 if major == 2 else 10) <= end:
        if major == 2:
            fid, fsize, hdr = head[pos:pos + 3].decode("latin-1"), int.from_bytes(head[pos + 3:pos + 6], "big"), 6
        else:
            fid = head[pos:pos + 4].decode("latin-1")
            raw = head[pos + 4:pos + 8]
            fsize, hdr = (_syncsafe(raw) if major == 4 else struct.unpack(">I", raw)[0]), 10
        if not fid.strip("\x00") or fsize <= 0 or not fid.isalnum():
            break
        body = head[pos + hdr:pos + hdr + fsize]
        key = ID3_FRAMES.get(fid)
        if key and body and key not in tags:
            value = _text(body[1:], body[0])
            if key == "year":
                value = value[:4]
            if value:
                tags[key] = value
        pos += hdr + fsize
    return tags, size


def read_id3v1(tail: bytes) -> dict:
    if len(tail) < 128 or tail[-128:-125] != b"TAG":
        return {}
    t = tail[-128:]
    out = {}
    for key, a, b in (("title", 3, 33), ("artist", 33, 63), ("album", 63, 93), ("year", 93, 97)):
        v = t[a:b].split(b"\x00")[0].decode("latin-1").strip()
        if v:
            out[key] = v
    return out


def mp3_info(path: Path, size: int) -> tuple[float | None, dict]:
    with open(path, "rb") as f:
        head = f.read(10)
        tags, start = read_id3v2(head)
        if start:
            f.seek(0)
            tags, start = read_id3v2(f.read(min(start, 16 * 1024 * 1024)))
        f.seek(start)
        block = f.read(64 * 1024)
        f.seek(max(0, size - 128))
        tail = f.read(128)
    for k, v in read_id3v1(tail).items():
        tags.setdefault(k, v)
    audio_end = size - (128 if tail[:3] == b"TAG" else 0)
    for i in range(len(block) - 4):
        if block[i] != 0xFF or block[i + 1] & 0xE0 != 0xE0:
            continue
        b1, b2, b3 = block[i + 1], block[i + 2], block[i + 3]
        ver, layer_bits = (b1 >> 3) & 3, (b1 >> 1) & 3
        br_i, sr_i = b2 >> 4, (b2 >> 2) & 3
        if ver == 1 or layer_bits == 0 or br_i in (0, 15) or sr_i == 3:
            continue
        layer = 4 - layer_bits
        mpeg1 = ver == 3
        bitrate = BITRATES[(mpeg1, layer)][br_i - 1] * 1000
        rate = RATES[ver][sr_i]
        per_frame = 384 if layer == 1 else 1152 if (layer == 2 or mpeg1) else 576
        mono = (b3 >> 6) == 3
        side = (17 if mono else 32) if mpeg1 else (9 if mono else 17)
        x = block[i + 4 + side:i + 4 + side + 12]
        if x[:4] in (b"Xing", b"Info") and x[7] & 1:
            frames = struct.unpack(">I", x[8:12])[0]
            if frames:
                return frames * per_frame / rate, tags
        v = block[i + 36:i + 54]
        if v[:4] == b"VBRI":
            frames = struct.unpack(">I", v[14:18])[0]
            if frames:
                return frames * per_frame / rate, tags
        audio = audio_end - (start + i)
        return (audio * 8 / bitrate if audio > 0 else None), tags
    return None, tags


# ---------- MP4 / M4A / MOV ----------
ILST = {b"\xa9nam": "title", b"\xa9ART": "artist", b"aART": "artist", b"\xa9alb": "album", b"\xa9day": "year"}


def _atoms(data: bytes, start: int = 0, end: int | None = None):
    end = len(data) if end is None else end
    pos = start
    while pos + 8 <= end:
        size, kind = struct.unpack(">I4s", data[pos:pos + 8])
        hdr = 8
        if size == 1:
            size, hdr = struct.unpack(">Q", data[pos + 8:pos + 16])[0], 16
        elif size == 0:
            size = end - pos
        if size < hdr or pos + size > end:
            return
        yield kind, pos + hdr, pos + size
        pos += size


def mp4_info(path: Path, size: int) -> tuple[float | None, dict]:
    moov = None
    with open(path, "rb") as f:
        pos = 0
        while pos + 8 <= size:
            f.seek(pos)
            h = f.read(16)
            if len(h) < 8:
                break
            asize, kind = struct.unpack(">I4s", h[:8])
            hdr = 8
            if asize == 1:
                asize, hdr = struct.unpack(">Q", h[8:16])[0], 16
            elif asize == 0:
                asize = size - pos
            if asize < hdr:
                break
            if kind == b"moov":
                if asize > MAX_MOOV:
                    return None, {}
                f.seek(pos + hdr)
                moov = f.read(asize - hdr)
                break
            pos += asize
    if not moov:
        return None, {}
    duration, tags = None, {}
    for kind, a, b in _atoms(moov):
        if kind == b"mvhd":
            ver = moov[a]
            if ver == 1:
                scale, dur = struct.unpack(">IQ", moov[a + 20:a + 32])
            else:
                scale, dur = struct.unpack(">II", moov[a + 12:a + 20])
            if scale and dur not in (0, 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF):
                duration = dur / scale
        elif kind == b"udta":
            for k2, a2, b2 in _atoms(moov, a, b):
                if k2 != b"meta":
                    continue
                for k3, a3, b3 in _atoms(moov, a2 + 4, b2):  # meta has 4 bytes of version/flags
                    if k3 != b"ilst":
                        continue
                    for k4, a4, b4 in _atoms(moov, a3, b3):
                        key = ILST.get(k4)
                        if not key or key in tags:
                            continue
                        for k5, a5, b5 in _atoms(moov, a4, b4):
                            if k5 == b"data" and b5 - a5 > 8:
                                value = moov[a5 + 8:b5].decode("utf-8", errors="replace").strip()
                                if value:
                                    tags[key] = value[:4] if key == "year" else value
    return duration, tags


# ---------- FLAC ----------
def flac_info(path: Path, size: int) -> tuple[float | None, dict]:
    with open(path, "rb") as f:
        data = f.read(min(size, 1024 * 1024))
    if data[:4] != b"fLaC":
        return None, {}
    pos, duration, tags = 4, None, {}
    while pos + 4 <= len(data):
        last, btype = data[pos] & 0x80, data[pos] & 0x7F
        length = int.from_bytes(data[pos + 1:pos + 4], "big")
        body = data[pos + 4:pos + 4 + length]
        if btype == 0 and len(body) >= 18:
            v = int.from_bytes(body[10:18], "big")
            rate, total = v >> 44, v & 0xFFFFFFFFF
            if rate and total:
                duration = total / rate
        elif btype == 4 and len(body) >= 8:
            vlen = struct.unpack("<I", body[:4])[0]
            p = 4 + vlen
            count = struct.unpack("<I", body[p:p + 4])[0]
            p += 4
            for _ in range(min(count, 1000)):
                n = struct.unpack("<I", body[p:p + 4])[0]
                entry = body[p + 4:p + 4 + n].decode("utf-8", errors="replace")
                p += 4 + n
                k, _, val = entry.partition("=")
                key = {"TITLE": "title", "ARTIST": "artist", "ALBUM": "album", "DATE": "year"}.get(k.upper())
                if key and key not in tags and val.strip():
                    tags[key] = val.strip()[:4] if key == "year" else val.strip()
        if last:
            break
        pos += 4 + length
    return duration, tags


# ---------- RIFF: WAV and AVI ----------
def riff_info(path: Path, size: int) -> tuple[float | None, dict]:
    with open(path, "rb") as f:
        head = f.read(12)
        if len(head) < 12 or head[:4] != b"RIFF":
            return None, {}
        form = head[8:12]
        if form == b"AVI ":
            data = f.read(64 * 1024)
            i = data.find(b"avih")
            if i < 0 or i + 28 > len(data):
                return None, {}
            us, = struct.unpack("<I", data[i + 8:i + 12])
            frames, = struct.unpack("<I", data[i + 24:i + 28])
            j = data.find(b"dmlh")  # big (OpenDML) AVI files count every frame here, not in avih
            if 0 <= j and j + 12 <= len(data):
                frames = max(frames, struct.unpack("<I", data[j + 8:j + 12])[0])
            return (us * frames / 1_000_000 if us and frames else None), {}
        if form != b"WAVE":
            return None, {}
        byte_rate = None
        pos = 12
        while pos + 8 <= size:
            f.seek(pos)
            h = f.read(8)
            if len(h) < 8:
                break
            cid, clen = h[:4], struct.unpack("<I", h[4:])[0]
            if cid == b"fmt ":
                fmt = f.read(16)
                byte_rate = struct.unpack("<I", fmt[8:12])[0]
            elif cid == b"data":
                clen = min(clen, size - pos - 8)  # a recording that was cut short
                return (clen / byte_rate if byte_rate else None), {}
            pos += 8 + clen + (clen & 1)
    return None, {}


READERS = {".mp3": mp3_info, ".m4a": mp4_info, ".mp4": mp4_info, ".m4v": mp4_info, ".mov": mp4_info,
           ".3gp": mp4_info, ".flac": flac_info, ".wav": riff_info, ".avi": riff_info}


def media_info(path: Path, size: int) -> tuple[float | None, dict]:
    reader = READERS.get(path.suffix.lower())
    if not reader:
        return None, {}
    try:
        duration, tags = reader(path, size)
    except (OSError, struct.error, ValueError, IndexError, KeyError):
        return None, {}
    if duration is not None and not 0 < duration < 100 * 3600:
        duration = None  # a damaged header, not a real length
    return duration, tags
