"""File Splitter & Joiner core.

Parts are named like 7-Zip and HJSplit name them (movie.mp4.001, movie.mp4.002, ...), so parts made here can be
joined by those tools too, and the other way round. A small .sha256 file is written next to the parts so the
joined file can be checked against the original.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from smallapps_win.files import unique_path
from smallapps_win.spec import fail

CHUNK = 1 << 20
MAX_PARTS = 999
UNITS = {"KB": 1024, "MB": 1024 ** 2, "GB": 1024 ** 3}
PART_RE = re.compile(r"^(?P<base>.+)\.(?P<num>\d{3})$")


def part_name(original: str, n: int) -> str:
    return f"{original}.{n:03d}"


def plan_split(size: int, part_size: int) -> list[int]:
    """Sizes of the parts: full parts, then whatever is left over in the last one."""
    if size <= 0:
        fail("The file is empty; there is nothing to split.")
    if part_size <= 0:
        fail("Part size must be greater than 0.")
    if part_size >= size:
        fail("The file is already smaller than one part. Choose a smaller part size.")
    full, rest = divmod(size, part_size)
    sizes = [part_size] * full + ([rest] if rest else [])
    if len(sizes) > MAX_PARTS:
        fail(f"That would make {len(sizes):,} parts; the most is {MAX_PARTS}. Choose a bigger part size.")
    return sizes


def split(src: Path, part_size: int, out_dir: Path) -> tuple[list[tuple[Path, int]], str]:
    """Write the parts and a .sha256 file into out_dir. Returns ([(part, size)], sha256 of the whole file)."""
    if not src.is_file():
        fail(f"File not found: {src}")
    if not out_dir.is_dir():
        fail(f"Folder not found: {out_dir}")
    sizes = plan_split(src.stat().st_size, part_size)
    targets = [out_dir / part_name(src.name, i) for i in range(1, len(sizes) + 1)]
    clash = next((t for t in targets + [out_dir / (src.name + ".sha256")] if t.exists()), None)
    if clash:
        fail(f"{clash.name} already exists in {out_dir}. Choose another folder or move the old parts first.")
    h = hashlib.sha256()
    written: list[tuple[Path, int]] = []
    created: list[Path] = []
    try:
        with open(src, "rb") as f:
            for target, want in zip(targets, sizes):
                left = want
                with open(target, "xb") as out:  # "x": never overwrite
                    created.append(target)
                    while left:
                        block = f.read(min(CHUNK, left))
                        if not block:
                            raise OSError("the file got shorter while it was being split")
                        h.update(block)
                        out.write(block)
                        left -= len(block)
                written.append((target, want))
    except OSError as e:
        for t in created:  # remove only the parts this run made, so no half set is left behind
            try:
                t.unlink()
            except OSError:
                pass
        fail(f"Splitting stopped: {getattr(e, 'strerror', None) or e}. No parts were kept.")
    digest = h.hexdigest()
    (out_dir / (src.name + ".sha256")).write_text(f"{digest} *{src.name}\n", encoding="utf-8")
    return written, digest


def find_parts(first: Path) -> tuple[str, list[Path]]:
    """From any part (or the first one), the original name and every part in order. Refuses gaps."""
    m = PART_RE.match(first.name)
    if not m:
        fail(f"{first.name} is not a part file. Choose the file ending in .001.")
    base = m.group("base")
    folder = first.parent
    parts = []
    n = 1
    while (folder / part_name(base, n)).is_file():
        parts.append(folder / part_name(base, n))
        n += 1
    if not parts:
        fail(f"{part_name(base, 1)} was not found next to {first.name}.")
    later = sorted(int(PART_RE.match(p.name).group("num")) for p in folder.glob(f"{glob_escape(base)}.[0-9][0-9][0-9]")
                   if PART_RE.match(p.name) and PART_RE.match(p.name).group("base") == base)
    if later and later[-1] > len(parts):
        fail(f"Part {part_name(base, len(parts) + 1)} is missing, but later parts exist. "
             "Put every part in the same folder.")
    return base, parts


def glob_escape(name: str) -> str:
    return re.sub(r"([\[\]*?])", r"[\1]", name)


def read_checksum(folder: Path, base: str) -> str | None:
    p = folder / (base + ".sha256")
    if not p.is_file():
        return None
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    m = re.search(r"\b([0-9a-fA-F]{64})\b", text)
    return m.group(1).lower() if m else None


def join(first: Path, out_dir: Path) -> dict:
    """Join every part into out_dir/<original name> (or 'name (2).ext' if that exists).

    Writes to a temporary file and renames it at the end, so a failure never leaves a half file."""
    if not first.is_file():
        fail(f"File not found: {first}")
    if not out_dir.is_dir():
        fail(f"Folder not found: {out_dir}")
    base, parts = find_parts(first)
    if len(parts) < 2:
        fail(f"Only {parts[0].name} was found. Put all the parts in the same folder.")
    dest = unique_path(out_dir / base)
    tmp = unique_path(dest.with_name(dest.name + ".joining"))
    h = hashlib.sha256()
    total = 0
    try:
        with open(tmp, "xb") as out:
            for p in parts:
                with open(p, "rb") as f:
                    while True:
                        block = f.read(CHUNK)
                        if not block:
                            break
                        h.update(block)
                        out.write(block)
                        total += len(block)
        tmp.replace(dest)
    except OSError as e:
        try:
            tmp.unlink()
        except OSError:
            pass
        fail(f"Joining stopped: {e.strerror or e}. No file was kept.")
    digest = h.hexdigest()
    expected = read_checksum(first.parent, base)
    if expected is None:
        check = "no .sha256 file found, so it could not be checked"
    elif expected == digest:
        check = "matches the original (SHA-256)"
    else:
        check = "DOES NOT MATCH the original; a part may be damaged or from another file"
    return {"dest": dest, "parts": [(p, p.stat().st_size) for p in parts], "size": total, "sha256": digest,
            "check": check, "ok": expected == digest}
