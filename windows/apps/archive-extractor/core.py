"""Archive Extractor core: extract many .zip files safely.

- every zip goes into its own new folder, never over existing files;
- entries that try to escape the folder ('../', 'C:\\') are refused (zip-slip);
- the total unpacked size is checked against a cap and the free disk space first (zip bombs);
- a zip that fails half-way has its new folder removed, so nothing half-extracted is left.
Only classic zip passwords (ZipCrypto) can be opened: Python cannot decrypt AES zips made by 7-Zip/WinRAR."""
from __future__ import annotations

import os
import shutil
import time
import zipfile
from pathlib import Path, PurePosixPath

from smallapps_win.files import WalkStats, walk_files
from smallapps_win.spec import fail

MAX_TOTAL = 50 * 1024 ** 3        # 50 GB unpacked per zip
MAX_RATIO = 1000                   # a 1 MB zip that claims 1 GB+ is treated as a zip bomb
MAX_ENTRIES = 200_000
BAD_CHARS = set('<>:"|?*') | {chr(i) for i in range(32)}
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}



def find_zips(folder: Path, recursive: bool, stats: WalkStats | None = None) -> list[Path]:
    """Zip files in the folder (and subfolders). files.walk_files never follows links or Windows junctions,
    so the search cannot leave the folder or loop, and a linked .zip file is not picked up either."""
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    found = [p for p in walk_files(folder, recursive, stats=stats) if p.suffix.lower() == ".zip"]
    return sorted(found, key=lambda p: str(p).lower())


def entry_name(info: zipfile.ZipInfo) -> str:
    """The entry's name with Windows-made zips' code page fixed: names without the UTF-8 flag are
    stored in the DOS code page, which Python reads as cp437; re-read those as UTF-8 if that is valid."""
    name = info.filename
    if not info.flag_bits & 0x800:
        try:
            raw = name.encode("cp437")
            name = raw.decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return name


def safe_parts(name: str) -> list[str] | None:
    """Path parts inside the target folder, or None if the entry would land outside it or is not a valid
    Windows name."""
    name = name.replace("\\", "/")
    if name.startswith("/") or (len(name) > 1 and name[1] == ":"):
        return None
    parts = [p for p in PurePosixPath(name).parts if p not in ("", ".")]
    if any(p == ".." for p in parts):
        return None
    for p in parts:
        if set(p) & BAD_CHARS or p.rstrip(". ") != p or p.split(".")[0].rstrip(" ").upper() in RESERVED:
            return None
    return parts


def inspect(path: Path) -> dict:
    """Entries, sizes and problems of one zip without extracting it."""
    info = {"path": path, "files": 0, "bytes": 0, "packed": path.stat().st_size, "encrypted": False,
            "unsafe": [], "top": set(), "error": ""}
    try:
        with zipfile.ZipFile(path) as z:
            entries = z.infolist()
    except (zipfile.BadZipFile, OSError) as e:
        info["error"] = "not a valid zip file" if isinstance(e, zipfile.BadZipFile) else f"cannot read: {e.strerror or e}"
        return info
    except NotImplementedError as e:
        info["error"] = f"unsupported zip: {e}"
        return info
    if len(entries) > MAX_ENTRIES:
        info["error"] = f"more than {MAX_ENTRIES:,} entries"
        return info
    for e in entries:
        parts = safe_parts(entry_name(e))
        if parts is None:
            info["unsafe"].append(entry_name(e))
            continue
        if parts:
            info["top"].add(parts[0] if (len(parts) > 1 or e.is_dir()) else "\0file")
        if e.flag_bits & 0x1:
            info["encrypted"] = True
        if not e.is_dir():
            info["files"] += 1
            info["bytes"] += e.file_size
    if info["bytes"] > MAX_TOTAL:
        info["error"] = f"unpacks to more than {MAX_TOTAL // 1024 ** 3} GB"
    elif info["bytes"] > 1024 ** 3 and info["bytes"] > MAX_RATIO * max(1, info["packed"]):
        info["error"] = "looks like a zip bomb (unpacks to over 1000 times its size)"
    return info


def single_top(info: dict) -> str | None:
    """The one folder every entry is inside, if there is exactly one (so we do not nest it twice)."""
    top = info["top"]
    return next(iter(top)) if len(top) == 1 and "\0file" not in top else None


def target_for(info: dict, dest_root: Path | None, flatten: bool, taken: set | None = None) -> Path:
    """A new folder for this zip; `taken` holds folders already planned for other zips in this run."""
    base = dest_root if dest_root is not None else info["path"].parent
    name = single_top(info) if flatten and single_top(info) else info["path"].stem.strip(" .") or "archive"
    taken = taken if taken is not None else set()
    t, i = base / name, 2
    while t.exists() or os.path.normcase(str(t)) in taken:
        t, i = base / f"{name} ({i})", i + 1
    taken.add(os.path.normcase(str(t)))
    return t


def extract(info: dict, target: Path, password: str = "", flatten: bool = True) -> int:
    """Extract into the new folder `target`. Returns files written. Removes `target` again on failure."""
    if info["error"]:
        fail(info["error"])
    if info["unsafe"]:
        fail(f"{len(info['unsafe'])} unsafe path(s) such as {info['unsafe'][0]!r}")
    if info["encrypted"] and not password:
        fail("password-protected: enter the password")
    try:
        free = shutil.disk_usage(target.parent if target.parent.exists() else info["path"].parent).free
    except OSError:
        free = None
    if free is not None and info["bytes"] > free:
        fail(f"it needs {info['bytes'] / 1024 ** 3:.1f} GB but the drive has only {free / 1024 ** 3:.1f} GB free")
    strip = single_top(info) if flatten else None
    try:
        target.mkdir(parents=True)
    except FileExistsError:
        fail(f"the folder {target.name} appeared meanwhile; run again to use a new name")
    except OSError as err:
        fail(f"could not make the folder {target} ({getattr(err, 'strerror', None) or err})")
    written = 0
    try:
        with zipfile.ZipFile(info["path"]) as z:
            if password:
                z.setpassword(password.encode("utf-8"))
            for e in z.infolist():
                parts = safe_parts(entry_name(e))
                if strip:
                    parts = parts[1:]
                if not parts:
                    continue
                out = target.joinpath(*parts)
                if e.is_dir():
                    out.mkdir(parents=True, exist_ok=True)
                    continue
                out.parent.mkdir(parents=True, exist_ok=True)
                with z.open(e) as src, open(out, "xb") as dst:   # 'x': a repeated name in the zip never overwrites
                    shutil.copyfileobj(src, dst, 1 << 20)
                try:
                    ts = time.mktime(e.date_time + (0, 0, -1))
                    os.utime(out, (ts, ts))
                except (OverflowError, ValueError, OSError):
                    pass
                written += 1
    except RuntimeError as err:          # wrong password
        shutil.rmtree(target, ignore_errors=True)
        msg = str(err).lower()
        fail("wrong password" if "password" in msg else f"could not be read ({err})")
    except NotImplementedError:
        shutil.rmtree(target, ignore_errors=True)
        fail("encryption or compression this app cannot open (AES zips need 7-Zip)")
    except FileExistsError:
        shutil.rmtree(target, ignore_errors=True)
        fail("the same file name appears twice (Windows names ignore upper/lower case)")
    except (zipfile.BadZipFile, OSError, EOFError, ValueError) as err:
        shutil.rmtree(target, ignore_errors=True)
        fail(f"damaged, or could not be written ({getattr(err, 'strerror', None) or err})")
    return written
