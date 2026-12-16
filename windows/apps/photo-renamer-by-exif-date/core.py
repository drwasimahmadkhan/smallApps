"""Rename photos to the date and time they were taken, e.g. 2024-05-06 07.08.09.jpg."""
from __future__ import annotations

import datetime as dt
import os
import re
from pathlib import Path

from smallapps_win.spec import fail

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
    if pattern not in PATTERNS:
        fail("Choose a name pattern.")
    if re.search(r'[<>:"/\\|?*\x00-\x1f]', prefix):
        fail('The prefix cannot contain any of these characters: < > : " / \\ | ? *')
    if len(prefix) > 100:
        fail("The prefix is too long (100 characters at most).")
    fmt = PATTERNS[pattern]
    used: dict[Path, set[str]] = {}
    out = []
    for p in paths:
        when, source = taken(p), "date taken"
        if when is None and no_date == NO_DATE[1]:
            try:
                when, source = dt.datetime.fromtimestamp(p.stat().st_mtime), "modified time"
            except (OSError, ValueError, OverflowError):
                when = None
        if when is None:
            out.append((p, None, "no date taken"))
            continue
        base = prefix + when.strftime(fmt)
        taken_names = used.setdefault(p.parent, {q.name.lower() for q in p.parent.iterdir()})
        name, n = f"{base}{p.suffix.lower()}", 2
        if re.fullmatch(re.escape(base) + r"( \(\d+\))?", p.stem):
            if p.suffix == p.suffix.lower():
                out.append((p, None, "already named"))
                continue
            name = p.stem + p.suffix.lower()  # only the extension's case changes
            taken_names.add(name.lower())
            out.append((p, p.with_name(name), source))
            continue
        while name.lower() in taken_names:
            name = f"{base} ({n}){p.suffix.lower()}"
            n += 1
        taken_names.add(name.lower())
        out.append((p, p.with_name(name), source))
    return out


def apply(moves: list[tuple[Path, Path | None, str]], log: Path) -> tuple[int, int]:
    """Rename and write an undo log (old full path;new full path per line). Never replaces an existing file.

    Returns (renamed, failed)."""
    done = failed = 0
    lines = []
    for old, new, _ in moves:
        if new is None:
            continue
        try:
            if new.name.lower() == old.name.lower():  # case-only change (Windows names ignore case)
                tmp = old.with_name(old.name + ".~case")
                os.rename(old, tmp)
                os.rename(tmp, new)
            elif new.exists():
                failed += 1
                continue
            else:
                os.rename(old, new)
        except OSError:
            failed += 1
            continue
        lines.append(f"{old};{new}\n")
        done += 1
    if lines:
        with open(log, "a", encoding="utf-8") as f:
            f.writelines(lines)
    return done, failed
