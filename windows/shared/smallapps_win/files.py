"""File helpers shared by Windows apps: parse path lists, never overwrite, page ranges."""
from __future__ import annotations

import re
from pathlib import Path

from .spec import fail


def split_paths(value: str, label: str = "files", must_exist: bool = True, suffixes: tuple[str, ...] = ()) -> list[Path]:
    """Paths separated by ';' or new lines (as the file picker and paste produce)."""
    parts = [p.strip().strip('"') for p in re.split(r"[;\n]+", value or "")]
    paths = [Path(p) for p in parts if p]
    if not paths:
        fail(f"Choose the {label}.")
    for p in paths:
        if must_exist and not p.is_file():
            fail(f"File not found: {p}")
        if suffixes and p.suffix.lower() not in suffixes:
            fail(f"{p.name} is not a {'/'.join(s.lstrip('.').upper() for s in suffixes)} file.")
    return paths


def need_folder(value: str, label: str = "folder") -> Path:
    v = (value or "").strip().strip('"')
    if not v:
        fail(f"Choose a {label}.")
    p = Path(v)
    if not p.is_dir():
        fail(f"Folder not found: {p}")
    return p


def unique_path(path: Path) -> Path:
    """path, or 'name (2).ext', 'name (3).ext'... so nothing is ever overwritten."""
    if not path.exists():
        return path
    n = 2
    while True:
        cand = path.with_name(f"{path.stem} ({n}){path.suffix}")
        if not cand.exists():
            return cand
        n += 1


def output_file(value: str, default: Path, suffix: str) -> Path:
    """Chosen save path (suffix added if missing) or a default next to the input; never overwrites."""
    v = (value or "").strip().strip('"')
    p = Path(v) if v else default
    if p.suffix.lower() != suffix:
        p = p.with_name(p.name + suffix)
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return unique_path(p)


def page_ranges(spec: str, total: int) -> list[int]:
    """'1-3, 5, 8-' -> zero-based page indexes, in the order given. 'all' or '' -> every page."""
    s = (spec or "").strip().lower()
    if s in ("", "all"):
        return list(range(total))
    out: list[int] = []
    for part in re.split(r"\s*,\s*", s):
        m = re.fullmatch(r"(\d+)?\s*-\s*(\d+)?|(\d+)", part)
        if not m or part == "-":
            fail(f'"{part}" is not a page or range. Use forms like 1-3, 5, 8-.')
        if m.group(3):
            a = b = int(m.group(3))
        else:
            a = int(m.group(1)) if m.group(1) else 1
            b = int(m.group(2)) if m.group(2) else total
        if a < 1 or b > total or a > b:
            fail(f'Pages "{part}" are outside 1 to {total}.')
        out.extend(range(a - 1, b))
    return out
