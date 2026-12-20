"""File Shredder core: overwrite the files you pick, then delete them.

For each file the user picked (never a folder, never a link):
  1. its data is overwritten in place, pass by pass (zeros, then 0xFF, then random bytes: the last pass is
     always random), each pass flushed to the disk (fsync) before the next;
  2. it is cut to 0 bytes and renamed to a random name of the same length, so the old name and size are not
     left in the folder's entry either;
  3. it is deleted (not to the Recycle Bin).

Limits, said plainly in the app: on SSDs and USB sticks the drive itself decides where data is written
(wear levelling), so the old blocks may survive; copies kept elsewhere (OneDrive, Dropbox or Google Drive and
their version history, File History, System Restore / shadow copies, backups, the Recycle Bin, a program's own
temporary copies) are not touched; NTFS-compressed or encrypted (EFS) files can be written to new places on the
disk. Overwriting is a strong step on an ordinary hard disk, not a guarantee.
"""
from __future__ import annotations

import os
import secrets
import stat
from dataclasses import dataclass
from pathlib import Path

from smallapps_win.files import is_link_stat
from smallapps_win.spec import fail, human_size, number

MAX_FILES = 100
MAX_PASSES = 7
CHUNK = 1 << 20
ZERO, ONE, RANDOM = "zeros", "0xFF", "random"
CLOUD_HINTS = ("onedrive", "dropbox", "google drive", "googledrive", "icloud", "box sync", "mega")


class HardLinked(Exception):
    """The file has other names (hard links): overwriting it would wipe those too."""


@dataclass
class Shred:
    path: Path
    size: int = 0
    result: str = ""


def pass_plan(passes: int) -> list[str]:
    """Patterns for n passes: zeros, 0xFF, zeros, 0xFF... and always random bytes last.
    1 -> [random]; 3 -> [zeros, 0xFF, random] (the classic three-pass overwrite)."""
    n = int(number(passes, "Number of overwrite passes", minimum=1, maximum=MAX_PASSES, integer=True))
    return [ZERO if i % 2 == 0 else ONE for i in range(n - 1)] + [RANDOM]


def _norm(p) -> str:
    return os.path.normcase(os.path.abspath(str(p))).rstrip("\\/")


def _inside(child, parent) -> bool:
    c, p = _norm(child), _norm(parent)
    return c == p or c.startswith(p + os.sep)


def protected_folders(env: dict) -> list[str]:
    out = []
    for k in ("SystemRoot", "windir", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "ProgramData",
              "CommonProgramFiles", "CommonProgramFiles(x86)"):
        if env.get(k):
            out.append(env[k])
    sd = env.get("SystemDrive")
    if sd:
        for name in ("Windows", "Program Files", "Program Files (x86)", "ProgramData", "Recovery", "Boot",
                     "System Volume Information", "$Recycle.Bin"):
            out.append(sd.rstrip("\\/") + "\\" + name)
    return out


def pick_files(value: str, env: dict) -> list[Shred]:
    """The files typed or picked (';' or new lines between them), checked one by one."""
    parts = [p.strip().strip('"') for p in str(value or "").replace("\r", "\n").replace(";", "\n").split("\n")]
    paths = [Path(p) for p in parts if p]
    if not paths:
        fail("Choose the files to shred.")
    if len(paths) > MAX_FILES:
        fail(f"Choose at most {MAX_FILES} files at a time, so you can check the list before they are destroyed.")
    seen, out = set(), []
    protected = protected_folders(env)
    for p in paths:
        key = _norm(p)
        if key in seen:
            continue
        seen.add(key)
        try:
            st = os.lstat(p)
        except FileNotFoundError:
            fail(f"File not found: {p}")
        except OSError as e:
            fail(f"Cannot look at {p} ({e.strerror or e}).")
        if is_link_stat(st):
            fail(f"{p} is a link or shortcut to somewhere else; this app never shreds through links. "
                 "Pick the file itself.")
        if stat.S_ISDIR(st.st_mode):
            fail(f"{p} is a folder. File Shredder only takes files; pick the files inside it.")
        if not stat.S_ISREG(st.st_mode):
            fail(f"{p} is not an ordinary file.")
        for d in protected:
            if _inside(p, d):
                fail(f"{p} is inside a Windows or program folder ({d}). Shredding there could break Windows "
                     "or your programs, so it is refused.")
        out.append(Shred(p, st.st_size))
    return out


def cloud_like(path: Path) -> bool:
    low = str(path).lower()
    return any(h in low for h in CLOUD_HINTS)


def confirm_text(files: list[Shred], plan: list[str]) -> str:
    lines = [f"  {f.path}  ({human_size(f.size)})" for f in files]
    cloud = [f for f in files if cloud_like(f.path)]
    warn = ("\n\nSome of these are in a cloud-synced folder: the copy and version history kept online are NOT "
            "removed; delete them on the website too." if cloud else "")
    return (f"Permanently destroy these {len(files)} file(s)? They are overwritten {len(plan)} time(s) and "
            "deleted; they do not go to the Recycle Bin and cannot be brought back.\n\n" + "\n".join(lines) + warn)


def _pattern(kind: str, n: int) -> bytes:
    if kind == ZERO:
        return bytes(n)
    if kind == ONE:
        return b"\xff" * n
    return secrets.token_bytes(n)


def overwrite(path: Path, plan: list[str], chunk: int = CHUNK) -> int:
    """Overwrite the file's whole length once per pass, flushing each pass to the disk. Returns the size."""
    fd = os.open(path, os.O_RDWR | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "r+b", buffering=0) as f:
        st = os.fstat(f.fileno())  # asked of the open file: on Windows this always has the link count
        if st.st_nlink > 1:
            raise HardLinked()
        size = st.st_size
        for kind in plan:
            f.seek(0)
            left = size
            fixed = _pattern(kind, min(chunk, size)) if kind != RANDOM else b""
            while left:
                n = min(chunk, left)
                f.write(fixed[:n] if kind != RANDOM else _pattern(RANDOM, n))
                left -= n
            f.flush()
            os.fsync(f.fileno())
        f.truncate(0)
        f.flush()
        os.fsync(f.fileno())
    return size


def random_name(path: Path) -> Path:
    """A random name of the same length in the same folder (at least 8 characters), not used yet."""
    n = max(8, min(len(path.name), 64))
    for _ in range(20):
        cand = path.with_name("".join(secrets.choice("abcdefghijklmnopqrstuvwxyz0123456789") for _ in range(n)))
        if not os.path.lexists(cand):
            return cand
    return path


def shred_one(item: Shred, plan: list[str], wipe_name: bool = True) -> None:
    p = item.path
    try:
        st = os.lstat(p)
        if is_link_stat(st) or not stat.S_ISREG(st.st_mode):
            item.result = "skipped: no longer an ordinary file"
            return
        if not st.st_mode & stat.S_IWRITE or getattr(st, "st_file_attributes", 0) & 1:  # FILE_ATTRIBUTE_READONLY
            item.result = "skipped: the file is read-only (untick Read-only in its Properties first)"
            return
        item.size = overwrite(p, plan)
    except HardLinked:
        item.result = ("skipped: the file has other names (hard links); overwriting would also wipe them. "
                       "Delete the other names first")
        return
    except FileNotFoundError:
        item.result = "skipped: already gone"
        return
    except PermissionError:
        item.result = "skipped: in use by another program or no permission (close it and try again)"
        return
    except OSError as e:
        item.result = f"skipped: could not be overwritten ({e.strerror or e})"
        return
    target = p
    if wipe_name:
        cand = random_name(p)
        try:
            os.rename(p, cand)
            target = cand
        except OSError:
            target = p
    try:
        os.unlink(target)
        item.result = f"shredded ({len(plan)} pass{'es' if len(plan) > 1 else ''})"
    except OSError as e:
        item.result = (f"overwritten but NOT deleted ({e.strerror or e}); the file is now empty"
                       + (f" and named {target.name}" if target != p else ""))


def shred(files: list[Shred], plan: list[str], wipe_name: bool = True) -> list[Shred]:
    for f in files:
        shred_one(f, plan, wipe_name)
    return files
