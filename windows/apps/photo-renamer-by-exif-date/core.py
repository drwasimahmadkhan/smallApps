"""Rename photos to the date and time they were taken, e.g. 2024-05-06 07.08.09.jpg."""
from __future__ import annotations

import datetime as dt
import os
import re
from pathlib import Path

PATTERNS = {"2024-05-06 07.08.09": "%Y-%m-%d %H.%M.%S", "20240506_070809": "%Y%m%d_%H%M%S",
            "2024-05-06": "%Y-%m-%d"}
NO_DATE = ["Leave them as they are", "Use the file's modified time"]


def taken(path: Path) -> dt.datetime | None:
    from PIL import Image

    try:
        with Image.open(path) as im:
            ex = im.getexif()
            raw = ex.get_ifd(0x8769).get(0x9003) or ex.get_ifd(0x8769).get(0x9004) or ex.get(0x0132)
    except Exception:  # noqa: BLE001
        return None
    if not raw:
        return None
    try:
        return dt.datetime.strptime(str(raw).strip("\x00 ")[:19], "%Y:%m:%d %H:%M:%S")
    except ValueError:
        return None


def plan(paths: list[Path], pattern: str, no_date: str, prefix: str = "") -> list[tuple[Path, Path | None, str]]:
    """(old, new or None, source of the date). New names are unique within each folder."""
    fmt = PATTERNS[pattern]
    used: dict[Path, set[str]] = {}
    out = []
    for p in paths:
        when, source = taken(p), "date taken"
        if when is None and no_date == NO_DATE[1]:
            when, source = dt.datetime.fromtimestamp(p.stat().st_mtime), "modified time"
        if when is None:
            out.append((p, None, "no date taken"))
            continue
        base = prefix + when.strftime(fmt)
        taken_names = used.setdefault(p.parent, {q.name.lower() for q in p.parent.iterdir()})
        name, n = f"{base}{p.suffix.lower()}", 2
        if p.suffix == p.suffix.lower() and re.fullmatch(re.escape(base) + r"( \(\d+\))?", p.stem):
            out.append((p, None, "already named"))
            continue
        while name.lower() in taken_names:
            name = f"{base} ({n}){p.suffix.lower()}"
            n += 1
        taken_names.add(name.lower())
        out.append((p, p.with_name(name), source))
    return out


def apply(moves: list[tuple[Path, Path | None, str]], log: Path) -> int:
    """Rename and write an undo log (old;new per line). Never replaces an existing file."""
    done = 0
    with open(log, "a", encoding="utf-8") as f:
        for old, new, _ in moves:
            if new is None or new.exists():
                continue
            os.rename(old, new)
            f.write(f"{old.name};{new.name}\n")
            done += 1
    return done
