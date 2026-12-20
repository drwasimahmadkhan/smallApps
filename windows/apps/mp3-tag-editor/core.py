"""MP3 Tag Editor core: read and change the title, artist, album, year and track number of many MP3s.

Only the tags are touched, never the sound. The app reads and writes ID3v2.3 and ID3v2.4 tags (what Windows,
phones and car players use) and keeps every other frame (cover picture, lyrics, comments...) byte for byte.
A file without a tag gets a new ID3v2.3 tag. An old ID3v1 tag at the end of the file (128 bytes, "TAG") is
updated too where the file has one; it holds Western letters only, so other scripts show as ? there (players
read the ID3v2 tag first). ID3v2.2 tags (from very old iTunes versions) are reported and left unchanged.

Text in ID3v2.3 is written as Latin-1 when it fits, else as UTF-16 with a byte-order mark; ID3v2.4 uses UTF-8.
A changed file is written to a temporary file first and then put in place, so a failure never leaves a
half-written MP3.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from smallapps_win.files import is_link, remove_partial, split_paths, unique_path, walk_files, write_error_message
from smallapps_win.spec import fail, number

MAX_FILE = 1024 * 1024 * 1024   # 1 GB: far above any song or long podcast episode
MAX_FILES = 5000
MAX_TEXT = 250
PADDING = 512                   # spare room after the frames, so players and later edits can grow the tag
TEXT_IDS = {"title": "TIT2", "artist": "TPE1", "album": "TALB", "track": "TRCK"}
YEAR_ID = {3: "TYER", 4: "TDRC"}
KEEP, LIST_ORDER, LIST_TOTAL, FROM_NAME = ("Keep current", "Number in list order (1, 2, 3...)",
                                           "Number in list order with total (1/12...)",
                                           "Take from the number at the start of the file name")
TRACK_MODES = [KEEP, LIST_ORDER, LIST_TOTAL, FROM_NAME]
PREVIEW, WRITE = "Preview the changes (nothing is written)", "Write the tags"


# ---------- byte helpers ----------

def syncsafe(n: int) -> bytes:
    """28-bit size written 7 bits per byte (top bit always 0), as ID3v2 headers need."""
    if n >= 1 << 28:
        raise ValueError("tag too large")
    return bytes([(n >> 21) & 0x7F, (n >> 14) & 0x7F, (n >> 7) & 0x7F, n & 0x7F])


def unsyncsafe(b: bytes) -> int:
    return (b[0] << 21) | (b[1] << 14) | (b[2] << 7) | b[3]


def decode_text(data: bytes) -> str:
    """The text of a T*** frame (encoding byte, then the text; several values are joined with ' / ')."""
    if not data:
        return ""
    enc, body = data[0], data[1:]
    try:
        if enc == 0:
            parts = body.split(b"\x00")
            vals = [p.decode("latin-1") for p in parts]
        elif enc == 3:
            vals = body.decode("utf-8", "replace").split("\x00")
        elif enc in (1, 2):
            if len(body) % 2:
                body = body[:-1]
            units = [body[i:i + 2] for i in range(0, len(body), 2)]
            chunks, cur = [], []
            for u in units:  # UTF-16 strings end with a two-byte zero
                if u == b"\x00\x00":
                    chunks.append(b"".join(cur))
                    cur = []
                else:
                    cur.append(u)
            chunks.append(b"".join(cur))
            vals = []
            for c in chunks:
                if enc == 2:
                    vals.append(c.decode("utf-16-be", "replace"))
                elif c[:2] == b"\xff\xfe":
                    vals.append(c[2:].decode("utf-16-le", "replace"))
                elif c[:2] == b"\xfe\xff":
                    vals.append(c[2:].decode("utf-16-be", "replace"))
                else:
                    vals.append(c.decode("utf-16-le", "replace"))
        else:
            return ""
    except UnicodeDecodeError:
        return ""
    return " / ".join(v for v in (x.strip() for x in vals) if v)


def encode_text(text: str, major: int) -> bytes:
    if major == 4:
        return b"\x03" + text.encode("utf-8")
    try:
        return b"\x00" + text.encode("latin-1")
    except UnicodeEncodeError:
        return b"\x01\xff\xfe" + text.encode("utf-16-le")


# ---------- reading a file's tags ----------

@dataclass
class Frame:
    id: str
    flags: bytes
    data: bytes


@dataclass
class Tags:
    major: int = 0                 # 0 = no ID3v2 tag, else 2, 3 or 4
    frames: list[Frame] = field(default_factory=list)
    audio_start: int = 0           # where the ID3v2 tag (and its padding) ends
    v1: bytes | None = None        # the 128-byte ID3v1 tag, if any
    problem: str = ""

    def text(self, fid: str) -> str:
        f = next((f for f in self.frames if f.id == fid), None)
        return decode_text(f.data) if f else ""

    def values(self) -> dict:
        v = {k: self.text(fid) for k, fid in TEXT_IDS.items()}
        v["year"] = self.text("TDRC") or self.text("TYER")
        if self.v1:  # fall back to ID3v1 for fields the ID3v2 tag does not have
            v1 = read_v1(self.v1)
            for k in v:
                v[k] = v[k] or v1.get(k, "")
        return v


def _deunsync(b: bytes) -> bytes:
    return b.replace(b"\xff\x00", b"\xff")


def _valid_id(fid: bytes) -> bool:
    return len(fid) == 4 and all(48 <= c <= 57 or 65 <= c <= 90 for c in fid)


def parse(raw: bytes) -> Tags:
    t = Tags()
    if len(raw) >= 128 and raw[-128:-125] == b"TAG":
        t.v1 = raw[-128:]
    if raw[:3] != b"ID3" or len(raw) < 10:
        return t
    major, flags = raw[3], raw[5]
    if raw[4] == 0xFF or major == 0xFF or any(b & 0x80 for b in raw[6:10]):
        t.problem = "the ID3v2 tag header is damaged"
        return t
    size = unsyncsafe(raw[6:10])
    end = 10 + size + (10 if major == 4 and flags & 0x10 else 0)
    if end > len(raw):
        t.problem = "the ID3v2 tag says it is longer than the file"
        return t
    t.major, t.audio_start = major, end
    if major == 2:
        t.problem = "it has an old ID3v2.2 tag, which this app does not change"
        return t
    if major not in (3, 4):
        t.problem = f"it has an ID3v2.{major} tag, which this app does not know"
        return t
    body = raw[10:10 + size]
    if major == 3 and flags & 0x80:
        body = _deunsync(body)
    pos = 0
    if flags & 0x40:  # extended header: skipped (and not written back)
        if major == 3:
            pos = 4 + int.from_bytes(body[:4], "big")
        else:
            pos = unsyncsafe(body[:4]) if not any(b & 0x80 for b in body[:4]) else len(body)
        if pos > len(body):
            t.problem = "the ID3v2 extended header is damaged"
            t.major = 0
            return t
    while pos + 10 <= len(body):
        fid = body[pos:pos + 4]
        if fid[:1] == b"\x00":
            break  # padding
        if not _valid_id(fid):
            break
        sb = body[pos + 4:pos + 8]
        if major == 4 and not any(b & 0x80 for b in sb):
            n = unsyncsafe(sb)
            m = int.from_bytes(sb, "big")
            nxt = body[pos + 10 + n:pos + 14 + n]
            # some old writers put plain sizes in ID3v2.4 tags: use them when only they lead to the next frame
            if n != m and not (_valid_id(nxt) or nxt[:1] in (b"", b"\x00")):
                alt = body[pos + 10 + m:pos + 14 + m]
                if _valid_id(alt) or alt[:1] in (b"", b"\x00"):
                    n = m
        else:
            n = int.from_bytes(sb, "big")
        if pos + 10 + n > len(body):
            t.problem = f"the {fid.decode()} frame is cut off"
            break
        t.frames.append(Frame(fid.decode("ascii"), body[pos + 8:pos + 10], body[pos + 10:pos + 10 + n]))
        pos += 10 + n
    return t


def read_v1(v1: bytes) -> dict:
    def s(b: bytes) -> str:
        return b.split(b"\x00")[0].decode("latin-1").strip()

    out = {"title": s(v1[3:33]), "artist": s(v1[33:63]), "album": s(v1[63:93]), "year": s(v1[93:97])}
    out["track"] = str(v1[126]) if v1[125] == 0 and v1[126] else ""
    return out


# ---------- writing ----------

def _frame_bytes(f: Frame, major: int) -> bytes:
    size = syncsafe(len(f.data)) if major == 4 else len(f.data).to_bytes(4, "big")
    return f.id.encode("ascii") + size + f.flags + f.data


def build_tag(tags: Tags, changes: dict) -> bytes:
    """A new ID3v2 tag: every old frame kept in place, the changed text frames replaced or added."""
    major = tags.major if tags.major in (3, 4) else 3
    frames = list(tags.frames)
    wanted = {TEXT_IDS[k]: v for k, v in changes.items() if k in TEXT_IDS}
    if "year" in changes:
        wanted[YEAR_ID[major]] = changes["year"]
        frames = [f for f in frames if f.id != YEAR_ID[7 - major]]  # TYER in a v2.4 tag or TDRC in v2.3
    for fid, val in wanted.items():
        new = Frame(fid, b"\x00\x00", encode_text(val, major))
        at = next((i for i, f in enumerate(frames) if f.id == fid), None)
        if at is None:
            frames.append(new)
        else:
            frames[at] = new
            frames = frames[:at + 1] + [f for f in frames[at + 1:] if f.id != fid]  # no second copy
    body = b"".join(_frame_bytes(f, major) for f in frames) + b"\x00" * PADDING
    return b"ID3" + bytes([major, 0, 0]) + syncsafe(len(body)) + body


def build_v1(v1: bytes, changes: dict) -> bytes:
    b = bytearray(v1)

    def put(start: int, length: int, text: str) -> None:
        enc = text.encode("latin-1", "replace")[:length]
        b[start:start + length] = enc.ljust(length, b"\x00")

    for k, (start, length) in {"title": (3, 30), "artist": (33, 30), "album": (63, 30), "year": (93, 4)}.items():
        if k in changes:
            put(start, length, changes[k])
    if "track" in changes:
        n = int(changes["track"].split("/")[0])
        if n <= 255:
            b[125], b[126] = 0, n
    return bytes(b)


def new_file_bytes(raw: bytes, tags: Tags, changes: dict) -> bytes:
    end = len(raw) - (128 if tags.v1 else 0)
    audio = raw[tags.audio_start:end]
    v1 = build_v1(tags.v1, changes) if tags.v1 else b""
    return build_tag(tags, changes) + audio + v1


# ---------- the batch ----------

def clean_text(value, label: str) -> str:
    t = " ".join(str(value or "").split())
    if len(t) > MAX_TEXT:
        fail(f"{label} is too long (at most {MAX_TEXT} characters).")
    if "\x00" in t:
        fail(f"{label} cannot contain a null character.")
    return t


def year_text(value) -> str:
    t = str(value or "").strip()
    if not t:
        return ""
    if not re.fullmatch(r"\d{4}", t):
        fail("Year should be four digits, like 2024 (or leave it empty to keep each file's year).")
    number(t, "Year", minimum=1000, maximum=2100, integer=True)
    return t


def name_title(stem: str) -> str:
    """'03 - Tere Bina' -> 'Tere Bina'; '1. Intro' -> 'Intro'; 'Song_Name' -> 'Song Name'."""
    s = re.sub(r"^\s*\d{1,3}\s*(?:[-._)]+\s*|\s+)", "", stem)
    s = s.replace("_", " ")
    return " ".join(s.split()) or stem.strip()


def name_number(stem: str) -> int | None:
    m = re.match(r"^\s*(\d{1,3})(?!\d)", stem)
    return int(m.group(1)) if m and 0 < int(m.group(1)) <= 999 else None


def natural_key(p: Path):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", p.name.lower())]


def collect(files: str, folder: str, subfolders: bool) -> tuple[list[Path], int]:
    out: list[Path] = []
    if (files or "").strip():
        out += split_paths(files, "MP3 files", suffixes=(".mp3",))
    links = 0
    f = (folder or "").strip().strip('"')
    if f:
        d = Path(f)
        if not d.is_dir():
            fail(f"Folder not found: {d}")
        from smallapps_win.files import WalkStats
        st = WalkStats()
        out += sorted((p for p in walk_files(d, subfolders, stats=st) if p.suffix.lower() == ".mp3"),
                      key=lambda p: [str(p.parent).lower()] + natural_key(p))
        links = st.links
    if not (files or "").strip() and not f:
        fail("Choose some MP3 files or a folder of MP3s.")
    seen, uniq = set(), []
    for p in out:
        k = os.path.normcase(os.path.abspath(p))
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    if not uniq:
        fail("No MP3 files found there.")
    if len(uniq) > MAX_FILES:
        fail(f"That is {len(uniq):,} MP3 files. Choose at most {MAX_FILES:,} at a time.")
    return uniq, links


def plan(paths: list[Path], v: dict) -> tuple[list[tuple[Path, dict]], list[str]]:
    """For each file, the fields to change. Checks the form first."""
    title = clean_text(v.get("title"), "Title")
    artist = clean_text(v.get("artist"), "Artist")
    album = clean_text(v.get("album"), "Album")
    year = year_text(v.get("year"))
    track = v.get("track") or KEEP
    if track not in TRACK_MODES:
        fail("Choose how to set the track numbers.")
    if title and len(paths) > 1 and "{name}" not in title and "{n}" not in title:
        fail("A typed title would give every file the same title. Type {name} to use each file's name, "
             "or choose one file.")
    if not (title or artist or album or year or track != KEEP):
        fail("Type at least one thing to change (title, artist, album or year), or choose how to number tracks.")
    out, notes = [], []
    for i, p in enumerate(paths, 1):
        ch: dict = {}
        if title:
            ch["title"] = title.replace("{name}", name_title(p.stem)).replace("{n}", str(i))
        if artist:
            ch["artist"] = artist
        if album:
            ch["album"] = album
        if year:
            ch["year"] = year
        if track in (LIST_ORDER, LIST_TOTAL):
            ch["track"] = f"{i}/{len(paths)}" if track == LIST_TOTAL else str(i)
        elif track == FROM_NAME:
            n = name_number(p.stem)
            if n is not None:
                ch["track"] = str(n)
            else:
                notes.append(f"{p.name}: no number at the start of the name, track number kept")
        out.append((p, ch))
    return out, notes


def write_file(src: Path, dest: Path, data: bytes, in_place: bool) -> None:
    tmp = unique_path(dest.with_name(dest.name + ".part"))
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if in_place:
            os.replace(tmp, dest)
        else:
            from smallapps_win.files import move_no_replace
            move_no_replace(tmp, dest)
    except FileExistsError:
        remove_partial(tmp)
        raise ValueError(f"a file named {dest.name} appeared meanwhile; nothing written")
    except OSError as e:
        remove_partial(tmp)
        raise ValueError(write_error_message(dest, e)) from e


def run(v: dict) -> tuple[list[list], dict]:
    paths, links = collect(v.get("files", ""), v.get("folder", ""), bool(v.get("subfolders")))
    if v.get("order") == "By file name":
        paths = sorted(paths, key=natural_key)
    jobs, notes = plan(paths, v)
    write = v.get("action") == WRITE
    out_dir = None
    o = str(v.get("out") or "").strip().strip('"')
    if o:
        out_dir = Path(o)
        if not out_dir.is_dir():
            fail(f"Folder not found: {out_dir}")
    rows, counts = [], {"changed": 0, "same": 0, "failed": 0}
    for p, ch in jobs:
        try:
            if is_link(p):
                raise ValueError("it is a shortcut link, not a file; skipped")
            size = p.stat().st_size
            if size > MAX_FILE:
                raise ValueError("larger than 1 GB; skipped")
            raw = p.read_bytes()
            tags = parse(raw)
            if tags.problem:  # an unknown or damaged tag is never rewritten: frames could be lost
                raise ValueError(tags.problem + "; not changed")
            if len(raw) - tags.audio_start - (128 if tags.v1 else 0) < 4:
                raise ValueError("the file has no sound in it (empty or only tags); not changed")
            old = tags.values()
            new = {**old, **ch}
            status = ""
            if all(old.get(k, "") == val for k, val in ch.items()):
                status, key = "Already like this", "same"
            elif not write:
                status, key = "Will change", "changed"
            else:
                data = new_file_bytes(raw, tags, ch)
                if out_dir:
                    dest = unique_path(out_dir / p.name)
                    write_file(p, dest, data, in_place=False)
                    status = f"Saved as {dest.name}"
                else:
                    write_file(p, p, data, in_place=True)
                    status = "Changed"
                key = "changed"
            counts[key] += 1
            rows.append([p.name, new["title"], new["artist"], new["album"], new["year"], new["track"], status])
        except (OSError, ValueError) as e:
            counts["failed"] += 1
            msg = e.strerror if isinstance(e, OSError) and e.strerror else str(e)
            rows.append([p.name, "", "", "", "", "", f"Not changed: {msg}"])
    counts["links"] = links
    counts["notes"] = notes
    counts["write"] = write
    counts["files"] = len(paths)
    counts["out"] = str(out_dir) if out_dir else ""
    return rows, counts
