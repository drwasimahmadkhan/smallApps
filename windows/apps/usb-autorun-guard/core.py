"""USB Autorun Guard core: check USB drives (or any drive or folder) for autorun.inf files and the tricks USB
viruses use, explain what each finding means, and safely neutralise them.

What is checked, at the top of each drive (where these viruses put their files):
  autorun.inf             its [autorun] section is read: open=, shellexecute= and shell\\...\\command= lines
                          start a program; icon= and label= only change the drive's icon and name (harmless).
                          A FOLDER named autorun.inf is a common "vaccine" that stops viruses writing the file.
  shortcuts (.lnk)        the "shortcut virus" hides your folders and leaves shortcuts with the same names that
                          run cmd.exe, wscript.exe, rundll32.exe and the like. Each shortcut's target is read from
                          the file itself (Microsoft's .lnk format), so nothing is opened or run.
  hidden folders          folders marked hidden + system (other than Windows' own System Volume Information and
                          $RECYCLE.BIN) are usually your own folders hidden by that virus.
  program/script files    .exe .scr .pif .com .bat .cmd .vbs .vbe .js .jse .wsf .hta .ps1 at the top of a USB
                          drive; hidden ones, double extensions (photo.jpg.exe) and names with the right-to-left
                          mark (U+202E) are marked dangerous.
Windows 7 and later never start programs from autorun.inf on USB drives by themselves, but older PCs do, and the
files are still a clear sign of infection. Fixes never delete anything:
  - autorun.inf is renamed to autorun.inf.disabled (or ... (2) if that exists),
  - hidden folders are made visible again (their hidden and system marks are removed).
Suspicious programs and shortcuts are only reported: scan the drive with Microsoft Defender (right-click the
drive, "Scan with Microsoft Defender") and delete them yourself if you did not put them there.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath

from smallapps_win.files import is_link
from smallapps_win.spec import InputError, Result, fail

CHECK, DISABLE, FIX_ALL = ("Only check (change nothing)", "Disable autorun.inf files (rename them)",
                           "Disable autorun.inf and unhide hidden folders")
ACTIONS = [CHECK, DISABLE, FIX_ALL]
ALL_USB, CHOSEN = "All USB drives plugged in", "A drive or folder I choose"
WHERE = [ALL_USB, CHOSEN]
DANGER, WARNING, INFO = "Danger", "Warning", "Info"
HIDDEN, SYSTEM, READONLY = 0x2, 0x4, 0x1
PROGRAMS = {".exe", ".scr", ".pif", ".com", ".bat", ".cmd", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh", ".hta",
            ".ps1", ".msi", ".jar"}
RUNNERS = {"cmd.exe", "wscript.exe", "cscript.exe", "rundll32.exe", "powershell.exe", "pwsh.exe", "mshta.exe",
           "regsvr32.exe", "explorer.exe", "conhost.exe"}
WINDOWS_FOLDERS = {"system volume information", "$recycle.bin", "recycler", "recycled"}
DOCS = {".jpg", ".jpeg", ".png", ".gif", ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".mp3",
        ".mp4", ".avi", ".zip", ".rar"}
MAX_ENTRIES = 5000
MAX_INF = 64 * 1024
RLO = "\u202e"


@dataclass
class Finding:
    drive: str
    item: str
    severity: str
    what: str
    fix: str = ""
    path: Path | None = None
    kind: str = ""        # "autorun" or "hidden" when the app can fix it


def parse_autorun(text: str) -> dict[str, str]:
    """{key: value} of the [autorun] section (keys lower case; 'shell\\open\\command' kept as written)."""
    out, inside = {}, False
    for raw in str(text or "").splitlines():
        line = raw.strip().lstrip("\ufeff")
        if not line or line.startswith(";"):
            continue
        if line.startswith("[") and line.endswith("]"):
            inside = line[1:-1].strip().lower() == "autorun"
            continue
        if inside and "=" in line:
            k, _, val = line.partition("=")
            out[k.strip().lower()] = val.strip()       # quotes kept: first_file() needs them
    return out


def autorun_starts(entries: dict[str, str]) -> list[str]:
    """The command lines an autorun.inf would run (open, shellexecute, shell\\<verb>\\command)."""
    cmds = [entries[k] for k in ("open", "shellexecute") if entries.get(k)]
    cmds += [v for k, v in entries.items() if re.fullmatch(r"shell\\[^\\]+\\command", k) and v]
    return cmds


def first_file(command: str) -> str:
    """'"My Files\\run.exe" /x' -> 'My Files\\run.exe'; 'RECYCLER\\a.exe -q' -> 'RECYCLER\\a.exe'."""
    c = command.strip()
    if c.startswith('"'):
        return c[1:].split('"', 1)[0]
    return c.split()[0] if c.split() else ""
# ---------- reading Windows shortcut (.lnk) files: Microsoft's [MS-SHLLINK] format ----------

LNK_CLSID = bytes.fromhex("0114020000000000c000000000000046")   # 00021401-0000-0000-C000-000000000046
MAX_LNK = 1024 * 1024


@dataclass
class Shortcut:
    target: str = ""
    arguments: str = ""
    working_dir: str = ""
    icon: str = ""
    description: str = ""


def _u16(b: bytes, o: int) -> int:
    if o < 0 or o + 2 > len(b):
        raise ValueError("short")
    return int.from_bytes(b[o:o + 2], "little")


def _u32(b: bytes, o: int) -> int:
    if o < 0 or o + 4 > len(b):
        raise ValueError("short")
    return int.from_bytes(b[o:o + 4], "little")


def _cstr(b: bytes, o: int) -> str:
    if o <= 0 or o >= len(b):
        return ""
    end = b.find(b"\x00", o)
    return b[o:end if end >= 0 else len(b)].decode("mbcs" if os.name == "nt" else "cp1252", errors="replace")


def _wstr(b: bytes, o: int) -> str:
    if o <= 0 or o >= len(b):
        return ""
    end = o
    while end + 1 < len(b) and b[end:end + 2] != b"\x00\x00":
        end += 2
    return b[o:end].decode("utf-16-le", errors="replace")


def _idlist_path(items: bytes) -> str:
    """Best-effort path from the shell item list (used when the shortcut has no LinkInfo)."""
    parts, o = [], 0
    while o + 2 <= len(items):
        size = _u16(items, o)
        if size < 3 or o + size > len(items):
            break
        it = items[o:o + size]
        kind = it[2]
        if kind & 0x70 == 0x20 and len(it) > 5:                # volume: "C:\"
            drive = it[3:6].decode("ascii", errors="replace")
            if re.fullmatch(r"[A-Za-z]:\\", drive):
                parts = [drive.rstrip("\\")]
        elif kind & 0x70 == 0x30 and len(it) > 14:             # file or folder entry
            name = it[14:].split(b"\x00", 1)[0].decode("cp1252", errors="replace")
            sig = it.find(b"\x04\x00\xef\xbe")
            if sig >= 4:
                base = sig - 4
                ver = _u16(it, base + 2)
                off = base + 18 + (18 if ver >= 7 else 0) + (2 if ver >= 3 else 0) + (4 if ver >= 9 else 0) \
                    + (4 if ver >= 8 else 0)
                long_name = _wstr(it, off)
                if long_name and all(ch.isprintable() for ch in long_name):
                    name = long_name
            if name:
                parts.append(name)
        o += size
    return "\\".join(parts)


def read_shortcut(data: bytes) -> Shortcut:
    """Target, arguments, working folder and icon of a .lnk file's bytes. Refuses data that is not a shortcut."""
    if len(data) < 0x4C or _u32(data, 0) != 0x4C or data[4:20] != LNK_CLSID:
        fail("This is not a Windows shortcut (.lnk) file.")
    try:
        flags = _u32(data, 20)
        o = 0x4C
        id_path = ""
        if flags & 0x01:                                       # HasLinkTargetIDList
            size = _u16(data, o)
            id_path = _idlist_path(data[o + 2:o + 2 + size])
            o += 2 + size
        path = ""
        if flags & 0x02:                                       # HasLinkInfo
            info = data[o:o + _u32(data, o)]
            header, li_flags = _u32(info, 4), _u32(info, 8)
            if li_flags & 0x01:
                if header >= 0x24:
                    path = _wstr(info, _u32(info, 28)) + _wstr(info, _u32(info, 32))
                if not path:
                    path = _cstr(info, _u32(info, 16)) + _cstr(info, _u32(info, 24))
            o += len(info)
        unicode = bool(flags & 0x80)
        strings = []
        for bit in (0x04, 0x08, 0x10, 0x20, 0x40):            # name, relative path, working dir, arguments, icon
            if not flags & bit:
                strings.append("")
                continue
            n = _u16(data, o)
            width = 2 if unicode else 1
            raw = data[o + 2:o + 2 + n * width]
            if len(raw) < n * width:
                raise ValueError("short")
            strings.append(raw.decode("utf-16-le" if unicode else "cp1252", errors="replace"))
            o += 2 + n * width
    except ValueError:
        fail("This shortcut file is damaged (it ends too early).")
    target = path or id_path or strings[1]
    return Shortcut(target=target, arguments=strings[3], working_dir=strings[2], icon=strings[4],
                    description=strings[0])


# ---------- the checks ----------

def decode_text(raw: bytes) -> str:
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def check_autorun(drive: str, path: Path, attrs) -> list[Finding]:
    if path.is_dir():
        return [Finding(drive, path.name, INFO, "A folder named autorun.inf: a common 'vaccine' that stops viruses "
                                               "from writing an autorun.inf file. Harmless; leave it.")]
    try:
        size = path.stat().st_size
        raw = path.read_bytes()[:MAX_INF]
    except OSError as e:
        return [Finding(drive, path.name, WARNING, f"autorun.inf could not be read ({e.strerror or e}).",
                        "rename it", path, "autorun")]
    entries = parse_autorun(decode_text(raw))
    hidden = " It is hidden." if attrs(path) & (HIDDEN | SYSTEM) else ""
    starts = autorun_starts(entries)
    if starts:
        targets = []
        for c in starts:
            f = first_file(c)
            p = path.parent / PureWindowsPath(f).as_posix() if f and not PureWindowsPath(f).is_absolute() else None
            there = " (the file is on the drive)" if p is not None and p.exists() else ""
            targets.append(f"{f or c}{there}")
        what = ("autorun.inf tells Windows to start a program when the drive is opened: " + "; ".join(targets) +
                "." + hidden + " This is how USB viruses spread to older PCs.")
        return [Finding(drive, path.name, DANGER, what, "rename it to autorun.inf.disabled", path, "autorun")]
    if size > MAX_INF:
        return [Finding(drive, path.name, WARNING, "autorun.inf is unusually large." + hidden,
                        "rename it to autorun.inf.disabled", path, "autorun")]
    bits = ", ".join(f"{k}={v}" for k, v in entries.items() if k in ("icon", "label", "action")) or "nothing"
    return [Finding(drive, path.name, INFO, f"autorun.inf only sets the drive's look ({bits}); it starts no "
                                            "program." + hidden, "rename it if you did not make it", path,
                    "autorun")]


def check_shortcut(drive: str, path: Path, folders_hidden: set[str]) -> Finding | None:
    try:
        raw = path.read_bytes()[:MAX_LNK]
        sc = read_shortcut(raw)
    except OSError as e:
        return Finding(drive, path.name, WARNING, f"Shortcut could not be read ({e.strerror or e}).")
    except InputError:   # not a real .lnk
        return Finding(drive, path.name, WARNING, "A file named like a shortcut that is not a real shortcut.")
    exe = PureWindowsPath(sc.target).name.lower() if sc.target else ""
    args = sc.arguments
    same_name = path.stem.lower() in folders_hidden
    script_in_args = re.search(r"\.(vbs|vbe|js|jse|wsf|exe|scr|bat|cmd|dll|ps1)\b", args, re.IGNORECASE)
    shown = f"{sc.target} {args}".strip() or "(no target)"
    if exe in RUNNERS or same_name or (script_in_args and exe not in ("", "explorer.exe")):
        why = []
        if same_name:
            why.append(f"it has the same name as the hidden folder \"{path.stem}\"")
        if exe in RUNNERS:
            why.append(f"it runs {exe}")
        if script_in_args:
            why.append("it starts a script or program from the drive")
        return Finding(drive, path.name, DANGER, f"Shortcut virus sign: {' and '.join(why)}. It runs: {shown}",
                       "do not open it; scan the drive with Microsoft Defender, then delete it")
    if sc.target and re.match(r"[A-Za-z]:\\", sc.target) and not sc.target.upper().startswith(drive.upper()[:2]):
        return Finding(drive, path.name, INFO, f"Shortcut to another drive: {shown}")
    return None


def scan_root(root: Path, attrs) -> tuple[list[Finding], int]:
    """Findings at the top of one drive or folder, and how many entries were looked at."""
    drive = str(root)
    try:
        entries = sorted(os.scandir(root), key=lambda e: e.name.lower())
    except OSError as e:
        return [Finding(drive, "", WARNING, f"Could not be read ({e.strerror or e}).")], 0
    if len(entries) > MAX_ENTRIES:
        entries = entries[:MAX_ENTRIES]
    found: list[Finding] = []
    hidden_dirs = set()
    for e in entries:
        p = Path(e.path)
        if is_link(p):
            found.append(Finding(drive, e.name, WARNING, "A link to another place (not followed)."))
            continue
        low = e.name.lower()
        if e.is_dir(follow_symlinks=False) and low != "autorun.inf" and low not in WINDOWS_FOLDERS:
            a = attrs(p)
            if a & HIDDEN and a & SYSTEM or a & HIDDEN and not e.name.strip(" \u00a0\u2002\u2003_"):
                hidden_dirs.add(low)
                blank = not e.name.strip(" \u00a0\u2002\u2003_")
                found.append(Finding(drive, repr(e.name) if blank else e.name, WARNING,
                                     ("A hidden folder with a blank name, where the shortcut virus moves your "
                                      "files." if blank else "A hidden system folder: usually your own folder, "
                                                             "hidden by the shortcut virus."),
                                     "make it visible again", p, "hidden"))
    for e in entries:
        p = Path(e.path)
        low = e.name.lower()
        if not e.is_file(follow_symlinks=False) or is_link(p):
            if low == "autorun.inf" and e.is_dir(follow_symlinks=False):
                found += check_autorun(drive, p, attrs)
            continue
        ext = os.path.splitext(low)[1]
        if low == "autorun.inf":
            found += check_autorun(drive, p, attrs)
        elif ext == ".lnk":
            f = check_shortcut(drive, p, hidden_dirs)
            if f:
                found.append(f)
        elif ext in PROGRAMS or RLO in e.name:
            a = attrs(p)
            inner = os.path.splitext(os.path.splitext(low)[0])[1]
            reasons = []
            if RLO in e.name:
                reasons.append("its name hides its real type with a right-to-left mark")
            if inner in DOCS and ext in PROGRAMS:
                reasons.append(f"a program pretending to be a {inner} file")
            if a & HIDDEN:
                reasons.append("it is hidden")
            if reasons:
                found.append(Finding(drive, e.name.replace(RLO, "[RLO]"), DANGER,
                                     f"Program file at the top of the drive: {', '.join(reasons)}.",
                                     "do not open it; scan with Microsoft Defender, then delete it"))
            else:
                found.append(Finding(drive, e.name, WARNING, "A program or script at the top of the drive. Fine if "
                                                             "you put it there; otherwise do not open it.",
                                     "scan with Microsoft Defender if you do not know it"))
    return found, len(entries)


def free_name(path: Path) -> Path:
    cand = path.with_name(path.name + ".disabled")
    n = 2
    while cand.exists():
        cand = path.with_name(f"{path.name}.disabled ({n})")
        n += 1
    return cand


def roots(v: dict, usb_drives: list[str]) -> list[Path]:
    where = v.get("where") or ALL_USB
    if where not in WHERE:
        fail("Choose where to look.")
    if where == ALL_USB:
        if not usb_drives:
            fail("No USB drive is plugged in. Plug one in, or choose a drive or folder to check.")
        return [Path(d) for d in usb_drives]
    t = str(v.get("folder") or "").strip().strip('"')
    if not t:
        fail("Choose the drive or folder to check (for example E:\\).")
    p = Path(t)
    if not p.is_dir():
        fail(f"Drive or folder not found: {p}")
    return [p]


def plan(found: list[Finding], action: str) -> list[Finding]:
    if action not in ACTIONS:
        fail("Choose what to do.")
    if action == CHECK:
        return []
    return [f for f in found if f.kind == "autorun" and f.path is not None and f.path.is_file()
            or action == FIX_ALL and f.kind == "hidden"]


def describe(todo: list[Finding]) -> str | None:
    if not todo:
        return None
    lines = [(f"- rename {f.path} to {free_name(f.path).name}" if f.kind == "autorun" else
              f"- make the folder {f.path} visible again") for f in todo[:15]]
    more = f"\n...and {len(todo) - 15} more" if len(todo) > 15 else ""
    return "Make these changes?\n\n" + "\n".join(lines) + more + "\n\nNothing is deleted."


def policy_text(no_drive_type_autorun: int | None, autoplay_off: bool | None) -> str:
    """Windows' AutoRun policy (NoDriveTypeAutoRun: bit 0x04 = removable drives) and the AutoPlay pop-up."""
    if isinstance(no_drive_type_autorun, int) and no_drive_type_autorun & 0x04:
        run_part = "off (turned off by policy)"
    else:
        run_part = "Windows 7 and later never start programs from a USB drive's autorun.inf"
    play = {True: "AutoPlay pop-up is off", False: "AutoPlay pop-up is on (it asks before doing anything)",
            None: "AutoPlay setting not known"}[autoplay_off]
    return f"{run_part}; {play}"


def run(v: dict, tools) -> Result:
    """tools: usb_drives() -> [roots]; attrs(path) -> int; set_attrs(path, value) -> error or '';
    autorun_policy() -> text."""
    action = v.get("action") or CHECK
    if action not in ACTIONS:
        fail("Choose what to do.")
    places = roots(v, tools.usb_drives() if (v.get("where") or ALL_USB) == ALL_USB else [])
    found, looked = [], 0
    for r in places:
        f, n = scan_root(r, tools.attrs)
        found += f
        looked += n
    done, todo = [], plan(found, action)
    for f in todo:
        if f.kind == "autorun":
            new = free_name(f.path)
            try:
                f.path.rename(new)
                done.append(f"renamed {f.path} to {new.name}")
                f.fix = f"DONE: renamed to {new.name}"
            except OSError as e:
                f.fix = f"NOT renamed: {e.strerror or e} (the drive may be write-protected)"
        else:
            a = tools.attrs(f.path)
            err = tools.set_attrs(f.path, a & ~(HIDDEN | SYSTEM))
            f.fix = "DONE: visible again" if not err else f"NOT changed: {err}"
            if not err:
                done.append(f"made {f.path} visible")
    order = {DANGER: 0, WARNING: 1, INFO: 2}
    found.sort(key=lambda f: (order[f.severity], f.drive.lower(), f.item.lower()))
    rows = [[f.severity, f.drive, f.item, f.what, f.fix] for f in found]
    danger = sum(f.severity == DANGER for f in found)
    warn = sum(f.severity == WARNING for f in found)
    verdict = ("Signs of a USB virus found" if danger else "Some things to check" if warn else "Nothing suspicious")
    items = [("Result", verdict), ("Drives or folders checked", ", ".join(str(p) for p in places)),
             ("Dangerous", str(danger)), ("To check", str(warn)), ("Changes made", str(len(done))),
             ("Windows AutoRun for USB drives", tools.autorun_policy())]
    note = ("Only the top level of each drive is checked, which is where these viruses put their files. "
            "Nothing was deleted. ")
    if danger:
        note += ("Do not open the shortcuts or programs marked Danger. Right-click the drive and choose 'Scan with "
                 "Microsoft Defender', then delete what it finds. Your hidden files are usually still there: "
                 "choose 'Disable autorun.inf and unhide hidden folders' to see them again.")
    if action != CHECK and not todo:
        note += "There was nothing for this action to change."
    return Result(items=items, columns=["Severity", "Drive", "Item", "What it means", "Fix"], rows=rows,
                  note=note.strip())
