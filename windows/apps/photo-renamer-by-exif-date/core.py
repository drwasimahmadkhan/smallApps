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


SOURCES = {0x9003: "date taken", 0x9004: "date digitised", 0x0132: "EXIF date (may be an edit date)"}


def taken_with_source(path: Path) -> tuple[dt.datetime | None, str]:
    """The EXIF date the photo was taken (DateTimeOriginal), else when it was digitised, else the EXIF DateTime
    (which editing software may have changed), with the name of the field it came from."""
    from PIL import Image

    try:
        with Image.open(path) as im:
            ex = im.getexif()
            sub = ex.get_ifd(0x8769)
            found = [(sub.get(0x9003), 0x9003), (sub.get(0x9004), 0x9004), (ex.get(0x0132), 0x0132)]
    except Exception:  # noqa: BLE001 - an unreadable or odd file simply has no date
        return None, ""
    for raw, tag in found:
        if not raw:
            continue
        try:  # cameras without a clock write 0000:00:00 00:00:00, which is no date
            return dt.datetime.strptime(str(raw).strip("\x00 ")[:19], "%Y:%m:%d %H:%M:%S"), SOURCES[tag]
        except ValueError:
            continue
    return None, ""


def taken(path: Path) -> dt.datetime | None:
    return taken_with_source(path)[0]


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
        when, source = taken_with_source(p)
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


def apply(moves: list[tuple[Path, Path | None, str]], log: Path, errors: dict | None = None) -> tuple[int, int]:
    """Rename and write an undo log (old full path;new full path per line), one line as soon as each photo is
    renamed, so the log is right even if the run stops half way. Never replaces an existing file.

    Returns (renamed, failed); `errors`, if given, gets {old path: reason} for every photo not renamed."""
    errors = errors if errors is not None else {}
    done = 0
    f = None
    try:
        for old, new, _ in moves:
            if new is None:
                continue
            try:
                if new.name.lower() == old.name.lower():  # case-only change (Windows names ignore case)
                    tmp = old.with_name(old.name + ".~case")
                    if tmp.exists():
                        errors[old] = f"{tmp.name} is in the way"
                        continue
                    os.rename(old, tmp)
                    try:
                        os.rename(tmp, new)
                    except OSError:
                        os.rename(tmp, old)
                        raise
                elif new.exists():
                    errors[old] = f"{new.name} already exists"
                    continue
                else:
                    os.rename(old, new)
            except OSError as e:
                errors[old] = f"could not rename ({e.strerror or e})"
                continue
            if f is None:
                f = open(log, "a", encoding="utf-8")
            f.write(f"{old};{new}\n")
            f.flush()
            done += 1
    finally:
        if f is not None:
            f.close()
    return done, len(errors)
