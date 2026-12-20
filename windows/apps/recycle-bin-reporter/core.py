"""Recycle Bin Reporter core: read the Recycle Bin's own records to show what is in it, how big and how old.

When Windows (Vista and later) moves something to the Recycle Bin it keeps two files in
X:\\$Recycle.Bin\\<your user id>\\ on that drive:
- $R<code>.<ext>: the deleted file or folder itself;
- $I<code>.<ext>: a small record of it. Its layout (little-endian):
    bytes 0-7    version: 1 (Windows Vista, 7, 8) or 2 (Windows 10 and 11)
    bytes 8-15   size in bytes of the deleted file or folder
    bytes 16-23  when it was deleted, as a Windows FILETIME (100-nanosecond steps since 1 Jan 1601 UTC)
    version 1:   bytes 24-543   the original path, UTF-16, 260 characters, ending with a zero character
    version 2:   bytes 24-27    the length of the path in characters (with its ending zero),
                 bytes 28-...   the original path, UTF-16
This app only reads these records; it never deletes or restores anything.
"""
from __future__ import annotations

import csv
import io
import os
import re
import struct
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path, PureWindowsPath
from typing import Callable

from smallapps_win.spec import fail, number

EPOCH_AS_FILETIME = 116_444_736_000_000_000   # 1 Jan 1970 in 100-ns steps since 1 Jan 1601
MAX_RECORD = 65_536
MAX_ITEMS = 200_000
SORTS = ["Biggest first", "Oldest first", "Newest first"]
BUCKETS = [(7, "Deleted in the last 7 days"), (30, "8 to 30 days ago"), (90, "31 to 90 days ago"),
           (None, "More than 90 days ago")]


@dataclass
class Item:
    original: str
    size: int
    deleted: datetime          # UTC
    record: Path
    content: str               # 'file', 'folder' or 'missing'


def filetime_to_utc(ft: int) -> datetime:
    if not 0 < ft < 2_650_467_743_999_999_999:  # up to the year 9999
        raise ValueError("bad deletion time")
    return datetime(1601, 1, 1) + timedelta(microseconds=ft // 10)


def parse_record(data: bytes) -> tuple[int, int, str]:
    """(size, FILETIME, original path) from the bytes of a $I file. ValueError when it is not one."""
    if len(data) < 28:
        raise ValueError("too short")
    version, size, ft = struct.unpack_from("<qqq", data, 0)
    if version == 1:
        if len(data) < 24 + 520:
            raise ValueError("too short for a version 1 record")
        raw = data[24:24 + 520]
    elif version == 2:
        (chars,) = struct.unpack_from("<I", data, 24)
        if chars == 0 or chars > 32_768 or len(data) < 28 + 2 * chars:
            raise ValueError("bad path length")
        raw = data[28:28 + 2 * chars]
    else:
        raise ValueError(f"unknown record version {version}")
    path = raw.decode("utf-16-le", errors="replace").split("\x00", 1)[0]
    if size < 0 or not path:
        raise ValueError("bad size or empty path")
    return size, ft, path


def records(folder: Path) -> list[Path]:
    """$I files in a Recycle Bin folder: a user's folder (S-1-5-...), or $Recycle.Bin itself (all users'
    folders that can be read)."""
    out = []
    try:
        entries = list(os.scandir(folder))
    except OSError as e:
        fail(f"Cannot read {folder} ({e.strerror or e}).")
    for e in entries:
        try:
            if e.name.startswith("$I") and e.is_file(follow_symlinks=False):
                out.append(Path(e.path))
            elif e.name.upper().startswith("S-1-") and e.is_dir(follow_symlinks=False):
                for sub in os.scandir(e.path):
                    if sub.name.startswith("$I") and sub.is_file(follow_symlinks=False):
                        out.append(Path(sub.path))
        except OSError:
            continue  # another user's bin: not readable, and none of our business
    return sorted(out, key=lambda p: str(p).lower())


def read_items(paths: list[Path]) -> tuple[list[Item], int]:
    """Items, and the count of records that could not be read."""
    items, bad = [], 0
    if len(paths) > MAX_ITEMS:
        fail(f"The Recycle Bin has more than {MAX_ITEMS:,} items; this app reads at most that many.")
    for p in paths:
        try:
            if p.stat().st_size > MAX_RECORD:
                raise ValueError("too big for a record")
            size, ft, original = parse_record(p.read_bytes())
            deleted = filetime_to_utc(ft)
        except (OSError, ValueError, struct.error):
            bad += 1
            continue
        content = p.with_name("$R" + p.name[2:])
        kind = "folder" if content.is_dir() else "file" if content.exists() else "missing"
        items.append(Item(original, size, deleted, p, kind))
    return items, bad


def sid_from_whoami(text: str) -> str | None:
    """The user id from 'whoami /user /fo csv /nh' ("pc\\name","S-1-5-21-...")."""
    for row in csv.reader(io.StringIO(text or "")):
        for cell in row:
            if re.fullmatch(r"S-1-[0-9-]+", cell.strip()):
                return cell.strip()
    return None


def kind_of(item: Item) -> str:
    if item.content == "folder":
        return "folder"
    ext = PureWindowsPath(item.original).suffix.lower()
    return ext[1:] if ext else "no extension"


def age_days(item: Item, now_utc: datetime) -> int:
    return max(0, (now_utc - item.deleted).days)


def min_age(value) -> int:
    return int(number(str(value).strip() or "0", "Only items deleted more than (days) ago", integer=True,
                      minimum=0, maximum=36500))


def report(items: list[Item], now_utc: datetime, older: int, sort: str,
           to_local: Callable[[datetime], datetime]):
    """(summary lines, table rows, bucket lines) for items deleted more than `older` days ago."""
    if sort not in SORTS:
        fail("Choose how to sort the list.")
    chosen = [i for i in items if age_days(i, now_utc) >= older]
    key = {SORTS[0]: lambda i: (-i.size, i.deleted), SORTS[1]: lambda i: (i.deleted, -i.size),
           SORTS[2]: lambda i: (-i.deleted.timestamp(), -i.size)}[sort]
    chosen.sort(key=key)
    buckets = []
    lower = -1
    for top, label in BUCKETS:
        sel = [i for i in chosen if age_days(i, now_utc) > lower and (top is None or age_days(i, now_utc) <= top)]
        buckets.append((label, len(sel), sum(i.size for i in sel)))
        lower = top if top is not None else lower
    types: dict[str, list[int]] = {}
    for i in chosen:
        t = types.setdefault(kind_of(i), [0, 0])
        t[0] += 1
        t[1] += i.size
    rows = [[to_local(i.deleted).strftime("%Y-%m-%d %H:%M"), age_days(i, now_utc), i.size, kind_of(i),
             i.original, "" if i.content != "missing" else "content already gone"] for i in chosen]
    return chosen, rows, buckets, sorted(types.items(), key=lambda kv: (-kv[1][1], kv[0]))
