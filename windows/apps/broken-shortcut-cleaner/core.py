"""Broken Shortcut Cleaner core: read Windows shortcut (.lnk) files, find the ones whose target is gone, and
take them away (into a folder or the Recycle Bin), never deleting anything outright.

A .lnk file (Microsoft's "Shell Link Binary File Format", MS-SHLLINK) starts with a 76-byte header whose flags
say which parts follow: an item list (LinkTargetIDList), a LinkInfo block holding the target's path on a drive
(LocalBasePath, plus a Unicode copy in newer files) or on a network share (NetName + CommonPathSuffix), then
counted strings (name, relative path, working folder, arguments, icon) and extra blocks, one of which may hold
the target with environment variables such as %ProgramFiles%. The target is read from these, in the order
Windows would use them. Shortcuts whose target cannot be read (Control Panel items, "This PC", some Store apps)
are never called broken.

A shortcut counts as broken only when its drive is there but the file or folder is not. Shortcuts to a drive
that is not plugged in, or to a network share, are reported separately and kept unless the user says so.
"""
from __future__ import annotations

import csv
import os
import re
import shutil
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from smallapps_win.files import WalkStats, csv_safe_cell, unique_path, walk_files
from smallapps_win.spec import fail

CLSID = bytes.fromhex("0114020000000000c000000000000046")   # 00021401-0000-0000-C000-000000000046
HAS_IDLIST, HAS_LINKINFO, HAS_NAME, HAS_RELPATH, HAS_WORKDIR, HAS_ARGS, HAS_ICON, IS_UNICODE = (
    0x1, 0x2, 0x4, 0x8, 0x10, 0x20, 0x40, 0x80)
HAS_DARWIN_ID = 0x1000   # an "advertised" shortcut made by Windows Installer: it opens the program through the
                         # installer, so its stored path says nothing about whether it works
ENV_BLOCK = 0xA0000001
MAX_LNK = 1 << 20
WORKS, BROKEN, NO_DRIVE, NETWORK, UNKNOWN = ("works", "broken: target not found", "drive not connected",
                                            "network: not checked", "target cannot be read or checked")
ACTIONS = ["Only list them", "Move them to a folder", "Send them to the Recycle Bin (Windows)"]
LOG = "moved shortcuts.csv"


@dataclass
class Link:
    path: Path
    target: str = ""
    state: str = UNKNOWN
    result: str = ""


def _cstr(data: bytes, off: int, unicode: bool) -> str:
    if off <= 0 or off >= len(data):
        return ""
    if unicode:
        end = off
        while end + 1 < len(data) and data[end:end + 2] != b"\0\0":
            end += 2
        return data[off:end].decode("utf-16-le", errors="replace")
    end = data.find(b"\0", off)
    return data[off:end if end >= 0 else len(data)].decode("mbcs" if os.name == "nt" else "cp1252",
                                                           errors="replace")


def parse_lnk(data: bytes) -> dict:
    """{'local', 'network', 'relative', 'workdir', 'env'} strings found in a .lnk file. ValueError if it is not one."""
    if len(data) < 76 or struct.unpack_from("<I", data, 0)[0] != 0x4C or data[4:20] != CLSID:
        raise ValueError("not a Windows shortcut")
    flags = struct.unpack_from("<I", data, 20)[0]
    pos = 76
    out = {"local": "", "network": "", "relative": "", "workdir": "", "env": "",
           "installer": bool(flags & HAS_DARWIN_ID)}
    if flags & HAS_IDLIST:
        (size,) = struct.unpack_from("<H", data, pos)
        pos += 2 + size
    if flags & HAS_LINKINFO:
        info_size, head_size, info_flags, _vol, base_off, net_off, suffix_off = struct.unpack_from("<7I", data, pos)
        info = data[pos:pos + info_size]
        if len(info) < info_size or info_size < 28:
            raise ValueError("damaged shortcut")
        uni = head_size >= 0x24
        base_u = suffix_u = 0
        if uni:
            base_u, suffix_u = struct.unpack_from("<2I", info, 28)
        suffix = _cstr(info, suffix_u, True) if uni and suffix_u else _cstr(info, suffix_off, False)
        if info_flags & 0x1:
            base = _cstr(info, base_u, True) if uni and base_u else _cstr(info, base_off, False)
            out["local"] = base + suffix
        if info_flags & 0x2 and net_off:
            _size, _nflags, name_off = struct.unpack_from("<3I", info, net_off)
            net = _cstr(info, net_off + name_off, False)
            if name_off > 0x14:
                (name_u,) = struct.unpack_from("<I", info, net_off + 20)
                net = _cstr(info, net_off + name_u, True) or net
            out["network"] = net.rstrip("\\") + ("\\" + suffix if suffix else "")
        pos += info_size
    unicode = bool(flags & IS_UNICODE)
    for flag, key in ((HAS_NAME, None), (HAS_RELPATH, "relative"), (HAS_WORKDIR, "workdir"), (HAS_ARGS, None),
                      (HAS_ICON, None)):
        if flags & flag:
            (count,) = struct.unpack_from("<H", data, pos)
            pos += 2
            n = count * (2 if unicode else 1)
            raw = data[pos:pos + n]
            pos += n
            if key:
                out[key] = raw.decode("utf-16-le", errors="replace") if unicode else raw.decode("cp1252", "replace")
    while pos + 8 <= len(data):
        size, sig = struct.unpack_from("<2I", data, pos)
        if size < 8:
            break
        if sig == ENV_BLOCK and size >= 0x314:
            out["env"] = (_cstr(data, pos + 8 + 260, True)) or _cstr(data, pos + 8, False)
        pos += size
    return out


def expand(text: str, env: dict) -> str:
    """%Name% replaced from env (names in any case); unknown names are left as they are."""
    low = {k.lower(): v for k, v in env.items()}
    return re.sub(r"%([^%]+)%", lambda m: low.get(m.group(1).lower(), m.group(0)), text)


def target_of(lnk: Path, info: dict, env: dict) -> str:
    if info.get("installer"):
        return ""  # never judged: see HAS_DARWIN_ID
    if info["env"]:
        return expand(info["env"], env)
    if info["local"]:
        return info["local"]
    if info["network"]:
        return info["network"]
    if info["relative"]:
        return os.path.normpath(os.path.join(str(lnk.parent), info["relative"].replace("\\", os.sep)))
    return ""


def classify(target: str, exists: Callable[[str], bool | None]) -> str:
    """exists(path) is True, False, or None when it cannot be told (no permission): never called broken then."""
    if not target or "%" in target:
        return UNKNOWN
    if target.startswith(("\\\\", "//")):
        return NETWORK
    m = re.match(r"([A-Za-z]):[\\/]", target)
    if m:
        drive = exists(f"{m.group(1).upper()}:\\")
        if drive is None:
            return UNKNOWN
        if not drive:
            return NO_DRIVE
    found = exists(target)
    return UNKNOWN if found is None else WORKS if found else BROKEN


def exists_or_unknown(path: str) -> bool | None:
    """True if the file or folder is there, False if it is not, None when that cannot be told (a folder on the
    way that this user may not open, a path Windows cannot take): os.path.exists would say False then, and a
    working shortcut into another user's folder would be called broken."""
    try:
        os.stat(path)
        return True
    except (FileNotFoundError, NotADirectoryError):
        return False
    except (OSError, ValueError):
        return None


def scan(folder: Path, recursive: bool, env: dict, exists: Callable[[str], bool], stats: WalkStats,
         skip: list[Path] = ()) -> list[Link]:
    links = []
    for p in walk_files(folder, recursive, skip=skip, stats=stats):
        if p.suffix.lower() != ".lnk":
            continue
        link = Link(p)
        try:
            if p.stat().st_size > MAX_LNK:
                raise ValueError("too big")
            info = parse_lnk(p.read_bytes())
        except (OSError, ValueError, struct.error):
            link.state = UNKNOWN
            links.append(link)
            continue
        link.target = target_of(p, info, env)
        link.state = classify(link.target, exists)
        links.append(link)
    return links


def to_remove(links: list[Link], drives_too: bool) -> list[Link]:
    return [l for l in links if l.state == BROKEN or (drives_too and l.state == NO_DRIVE)]


def move_to(links: list[Link], target: Path) -> tuple[int, str]:
    """Move the shortcuts into target (never replacing a file there); a CSV there lists where each was.
    Returns the number moved and a message if that list could not be written ('' when it was)."""
    try:
        target.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        fail(f"Cannot create the folder {target} ({e.strerror or e}).")
    moved, log = 0, []
    for l in links:
        dest = unique_path(target / l.path.name)
        try:
            shutil.move(str(l.path), str(dest))
        except OSError as e:
            l.result = f"could not move ({e.strerror or e})"
            continue
        l.result = "moved"
        moved += 1
        log.append([dest.name, str(l.path), l.target])
    log_error = ""
    if log:
        path = target / LOG
        new = not path.exists()
        try:
            with open(path, "a", newline="", encoding="utf-8-sig" if new else "utf-8") as f:
                w = csv.writer(f)
                if new:
                    w.writerow(["shortcut", "was in", "pointed to"])
                w.writerows([[csv_safe_cell(c) for c in row] for row in log])  # a name like =x.lnk never runs in Excel
        except OSError as e:
            log_error = f"The list '{LOG}' could not be written ({e.strerror or e}); the table above shows where each was."
    return moved, log_error


# SHFileOperation flags: FOF_SILENT | FOF_NOCONFIRMATION | FOF_ALLOWUNDO (= Recycle Bin) | FOF_NOERRORUI, and
# FOF_WANTNUKEWARNING: on a drive without a Recycle Bin (some USB and network drives) Windows would otherwise
# delete for good without a word; with it, Windows asks first.
FOF_SILENT, FOF_NOCONFIRMATION, FOF_ALLOWUNDO, FOF_NOERRORUI, FOF_WANTNUKEWARNING = 0x4, 0x10, 0x40, 0x400, 0x4000
RECYCLE_FLAGS = FOF_SILENT | FOF_NOCONFIRMATION | FOF_ALLOWUNDO | FOF_NOERRORUI | FOF_WANTNUKEWARNING


def recycle_list(paths: list[Path]) -> str:
    """The file list Windows' SHFileOperation wants: full paths, each ending with a zero, and a final zero."""
    return "".join(os.path.abspath(str(p)) + "\0" for p in paths) + "\0"
