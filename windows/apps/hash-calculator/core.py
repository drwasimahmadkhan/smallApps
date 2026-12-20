"""Hash Calculator core: MD5, SHA-1 and SHA-256 of files in one read, and checksum lists in sha256sum format."""
from __future__ import annotations

import hashlib
import os
import re
import stat as stat_mod
from pathlib import Path

from smallapps_win.spec import fail

ALGOS = ["MD5", "SHA-1", "SHA-256"]
LIB = {"MD5": "md5", "SHA-1": "sha1", "SHA-256": "sha256"}
LENGTH = {32: "MD5", 40: "SHA-1", 64: "SHA-256"}
EXT = {"MD5": ".md5", "SHA-1": ".sha1", "SHA-256": ".sha256"}
CHUNK = 1 << 20
MAX_FILES = 10000
OWN_LIST = re.compile(r"checksums( \(\d+\))?\.(md5|sha1|sha256)", re.I)


def hashes(path: Path, algos: list[str]) -> dict[str, str]:
    """Every chosen hash of a file, reading it once in 1 MB blocks (so big ISO files need little memory)."""
    hs = {a: hashlib.new(LIB[a]) for a in algos}
    with open(path, "rb") as f:
        while True:
            block = f.read(CHUNK)
            if not block:
                break
            for h in hs.values():
                h.update(block)
    return {a: h.hexdigest() for a, h in hs.items()}


def clean_expected(text: str) -> tuple[str, str] | None:
    """A pasted hash ('AB12 CD34…', with spaces, dashes or colons) -> (algorithm, lower-case hex), or None if blank."""
    t = re.sub(r"[\s:\-]", "", text or "").lower()
    if not t:
        return None
    if not re.fullmatch(r"[0-9a-f]+", t):
        fail("The hash to compare may only contain the digits 0-9 and letters a-f.")
    if len(t) not in LENGTH:
        fail(f"The hash to compare has {len(t)} characters; MD5 has 32, SHA-1 40 and SHA-256 64.")
    return LENGTH[len(t)], t


def is_link(path: str) -> bool:
    """A symlink or a Windows junction (never followed, so files outside the folder are not hashed)."""
    try:
        st = os.lstat(path)
    except OSError:
        return True
    return stat_mod.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == 0xA0000003


def folder_files(folder: Path, recursive: bool) -> tuple[list[Path], int]:
    """Regular files under folder, in a stable order, and how many items could not be read or were links."""
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    out: list[Path] = []
    skipped = 0

    def on_error(_e):
        nonlocal skipped
        skipped += 1

    for dirpath, dirs, files in os.walk(folder, onerror=on_error):
        keep = []
        for d in sorted(dirs, key=str.lower):
            if is_link(os.path.join(dirpath, d)):
                skipped += 1
            elif recursive:
                keep.append(d)
        dirs[:] = keep
        for name in sorted(files, key=str.lower):
            p = os.path.join(dirpath, name)
            if OWN_LIST.fullmatch(name):
                continue
            try:
                st = os.stat(p, follow_symlinks=False)
            except OSError:
                skipped += 1
                continue
            if stat_mod.S_ISREG(st.st_mode):
                out.append(Path(p))
            else:
                skipped += 1
        if len(out) > MAX_FILES:
            fail(f"The folder has more than {MAX_FILES:,} files. Choose a smaller folder.")
    return out, skipped


def checksum_list(results: list[tuple[Path, dict]], algo: str, base: Path) -> str:
    """sha256sum / md5sum format: 'hash *name' (binary mode), names relative to base with / separators."""
    lines = []
    for p, hs in results:
        try:
            name = p.relative_to(base).as_posix()
        except ValueError:
            name = p.name
        lines.append(f"{hs[algo]} *{name}")
    return "\n".join(lines) + "\n"
