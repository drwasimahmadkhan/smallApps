"""Startup Folder Manager core: the shortcuts and files in Windows' Startup folders (everything there opens when
you sign in), what each one really starts, which are broken, and adding, removing and restoring them.

  This user's Startup folder   %APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\Startup
  All users' Startup folder    %ProgramData%\\Microsoft\\Windows\\Start Menu\\Programs\\StartUp (changes need
                               administrator rights)
Each shortcut's target and arguments are read from the .lnk file itself (Microsoft's [MS-SHLLINK] format), so
nothing is opened or run. A shortcut whose target is missing is "broken"; one on a drive that is not plugged in
is reported as such, not as broken. Task Manager's Startup tab can also switch an item off without moving it;
that state (HKCU/HKLM ...\\Explorer\\StartupApproved\\StartupFolder, first byte even = on, odd = off) is shown.
Removing never deletes: the file is moved to a folder you choose (default Documents\\Removed startup items), from
where "Put back" moves it into the Startup folder again. Names are never overwritten: "(2)" is added instead.
New shortcuts are made by Windows' own WScript.Shell object (run by the app through PowerShell).
"""
from __future__ import annotations

import ntpath
import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath

from smallapps_win.spec import InputError, Result, fail

LIST, ADD, REMOVE, REMOVE_BROKEN, RESTORE = ("List startup items", "Add a program or file to startup",
                                             "Remove an item (move it out)", "Remove all broken shortcuts",
                                             "Put a removed item back")
ACTIONS = [LIST, ADD, REMOVE, REMOVE_BROKEN, RESTORE]
USER, COMMON = "This user", "All users"
SCOPES = [USER, COMMON]
SKIP = {"desktop.ini", "thumbs.db"}
RUNS_ITSELF = {".exe", ".bat", ".cmd", ".vbs", ".js", ".ps1", ".com", ".scr", ".msc", ".wsf"}
BAD_CHARS = set('<>:"/\\|?*') | {chr(i) for i in range(32)}
RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
MAX_NAME = 120
MAX_ARGS = 1000
MAX_ITEMS = 2000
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


# ---------- the Startup folders ----------

@dataclass
class Item:
    scope: str
    path: Path
    kind: str = ""
    target: str = ""
    arguments: str = ""
    state: str = ""          # "broken", "drive not connected", "ok", "" (unknown)
    task_manager_off: bool = False
    problem: str = ""

    @property
    def name(self) -> str:
        return self.path.name


def expand(path: str, env: dict) -> str:
    """'%windir%\\notepad.exe' -> 'C:\\Windows\\notepad.exe' using the given environment (case-insensitive)."""
    low = {k.lower(): v for k, v in env.items()}
    return re.sub(r"%([^%]+)%", lambda m: low.get(m[1].lower(), m[0]), path)


def read_url(raw: bytes) -> str:
    text = raw.decode("utf-8", errors="replace")
    m = re.search(r"^\s*URL\s*=\s*(.+?)\s*$", text, re.IGNORECASE | re.MULTILINE)
    return m[1] if m else ""


def approved_off(state) -> bool:
    return isinstance(state, (bytes, bytearray)) and len(state) > 0 and state[0] % 2 == 1


def inspect(item: Item, tools, env: dict, approved: dict) -> Item:
    ext = item.path.suffix.lower()
    item.task_manager_off = approved_off(approved.get(item.name))
    try:
        raw = item.path.read_bytes()[:MAX_LNK] if ext in (".lnk", ".url") else b""
    except OSError as e:
        item.kind, item.problem = "Shortcut", f"could not be read ({e.strerror or e})"
        return item
    if ext == ".lnk":
        item.kind = "Shortcut"
        try:
            sc = read_shortcut(raw)
        except InputError as e:
            item.problem = str(e)
            item.state = "broken"
            return item
        item.target, item.arguments = sc.target, sc.arguments
        real = expand(sc.target, env)
        if not real:
            item.state = ""
        elif re.match(r"[A-Za-z]:\\", real) and not tools.drive_present(real[:3]):
            item.state = "drive not connected"
        elif re.match(r"([A-Za-z]:\\|\\\\)", real):
            item.state = "ok" if tools.exists(real) else "broken"
    elif ext == ".url":
        item.kind, item.target = "Web link", read_url(raw)
        item.state = "ok" if item.target else "broken"
    elif ext in RUNS_ITSELF:
        item.kind, item.target, item.state = "Runs itself", str(item.path), "ok"
    else:
        item.kind, item.target, item.state = "Opens with its program", str(item.path), "ok"
    return item


def scan(tools, env: dict) -> list[Item]:
    items = []
    for scope, folder in tools.folders():
        if not folder or not Path(folder).is_dir():
            continue
        approved = tools.approved(scope)
        try:
            names = sorted(os.listdir(folder), key=str.lower)[:MAX_ITEMS]
        except OSError:
            continue
        for n in names:
            p = Path(folder) / n
            if n.lower() in SKIP or not p.is_file() or p.is_symlink():
                continue
            items.append(inspect(Item(scope, p), tools, env, approved))
    return items


def pick(items: list[Item], typed, what="startup item") -> Item:
    t = " ".join(str(typed or "").split())
    if not t:
        fail(f"Type the {what}: its number in the list or its file name.")
    if re.fullmatch(r"\d+", t):
        n = int(t)
        if not 1 <= n <= len(items):
            fail(f"There is no item {n}; the list has {len(items)}.")
        return items[n - 1]
    exact = [i for i in items if i.name.lower() == t.lower() or i.path.stem.lower() == t.lower()]
    if len(exact) == 1:
        return exact[0]
    if len(exact) > 1:
        fail(f"\"{t}\" is in both Startup folders. Type its number instead.")
    fail(f"There is no {what} called \"{t}\". List them to see the names.")


def unique(path: Path) -> Path:
    if not path.exists():
        return path
    n = 2
    while True:
        cand = path.with_name(f"{path.stem} ({n}){path.suffix}")
        if not cand.exists():
            return cand
        n += 1


def shortcut_name(typed: str, target: str) -> str:
    t = " ".join(str(typed or "").split()) or ntpath.splitext(ntpath.basename(target))[0] or "Startup item"
    if any(c in BAD_CHARS for c in t):
        fail('A shortcut name cannot contain < > : " / \\ | ? * or control characters.')
    if t.rstrip(". ").lower() in RESERVED or not t.rstrip(". "):
        fail(f"\"{t}\" cannot be used as a file name in Windows.")
    if len(t) > MAX_NAME:
        fail(f"A shortcut name has at most {MAX_NAME} characters.")
    return t.rstrip(". ")


def removed_folder(v: dict, default: str) -> Path:
    t = str(v.get("keep") or "").strip().strip('"') or default
    p = Path(t)
    if p.exists() and not p.is_dir():
        fail(f"{p} is a file, not a folder.")
    if not p.exists():
        if not p.parent.is_dir():
            fail(f"Folder not found: {p.parent}")
        try:
            p.mkdir()
        except OSError as e:
            fail(f"Could not make the folder {p} ({e.strerror or e}).")
    return p


def move(src: Path, dest_folder: Path) -> Path:
    dest = unique(dest_folder / src.name)
    try:
        shutil.move(str(src), str(dest))     # dest is a new name; a move to another drive copies, then deletes
    except OSError as e:
        fail(f"Could not move {src.name} ({e.strerror or e}). Items of all users need the app to run as "
             "administrator.")
    return dest


def list_result(items: list[Item]) -> Result:
    rows = []
    for i, it in enumerate(items, 1):
        state = {"ok": "OK", "broken": "BROKEN (target missing)", "drive not connected": "Drive not connected",
                 "": "-"}[it.state]
        if it.problem:
            state = f"BROKEN: {it.problem}" if it.state == "broken" else f"{state} ({it.problem})"
        if it.task_manager_off:
            state += "; switched off in Task Manager"
        rows.append([i, it.name, it.scope, it.kind, it.target, it.arguments, state])
    broken = [it for it in items if it.state == "broken"]
    on = [it for it in items if not it.task_manager_off]
    res_items = [("Startup items", str(len(items))),
                 ("Start at sign-in", str(len(on))),
                 ("Broken shortcuts", ", ".join(it.name for it in broken) or "none"),
                 ("In all users' folder", str(sum(it.scope == COMMON for it in items)))]
    note = ("Everything in these folders opens when you sign in. Programs started from the registry or by "
            "scheduled tasks are not here (Startup Apps Manager lists the registry ones). To act on an item, "
            "choose an action and type its number or name.")
    if not items:
        note = "Both Startup folders are empty. " + note
    return Result(items=res_items, columns=["#", "Name", "Folder", "Kind", "Starts", "Arguments", "State"],
                  rows=rows, note=note)


def describe(v: dict, items: list[Item], removed: list[Path], keep: str) -> str | None:
    action = v.get("action") or LIST
    if action == REMOVE:
        it = pick(items, v.get("item"))
        return (f"Move \"{it.name}\" out of {it.scope.lower()}'s Startup folder into {keep}?\n\nIt will no longer "
                "open at sign-in. Nothing is deleted; 'Put a removed item back' undoes it.")
    if action == REMOVE_BROKEN:
        broken = [it for it in items if it.state == "broken"]
        if not broken:
            return None
        return (f"Move these {len(broken)} broken shortcut(s) into {keep}?\n\n" +
                "\n".join(f"- {it.name} -> {it.target or '(no target)'}" for it in broken[:15]))
    if action == RESTORE:
        p = pick_removed(removed, v.get("item"))
        return f"Put \"{p.name}\" back into the Startup folder? It will open at every sign-in."
    if action == ADD:
        target = check_target(v.get("target"))
        scope = v.get("scope") or USER
        return (f"Make a shortcut \"{shortcut_name(v.get('name'), target)}.lnk\" in {scope.lower()}'s Startup "
                f"folder?\n\nIt starts: {target} {str(v.get('arguments') or '').strip()}".rstrip() +
                "\n\nIt will open at every sign-in" + (" of every user (needs administrator rights)."
                                                       if scope == COMMON else "."))
    return None


def pick_removed(removed: list[Path], typed) -> Path:
    t = " ".join(str(typed or "").split())
    if not t:
        fail("Type the name of the removed item to put back (as listed in the folder of removed items).")
    hits = [p for p in removed if p.name.lower() == t.lower() or p.stem.lower() == t.lower()]
    if not hits:
        names = ", ".join(p.name for p in removed[:8]) or "none"
        fail(f"No removed item is called \"{t}\". Removed items: {names}.")
    return hits[0]


def check_target(value) -> str:
    t = str(value or "").strip().strip('"')
    if not t:
        fail("Choose the program or file that should open at sign-in.")
    if not Path(t).is_file():
        fail(f"File not found: {t}")
    if Path(t).suffix.lower() == ".lnk":
        fail("That is already a shortcut. Choose the program it points to, or copy the shortcut into the "
             "Startup folder yourself.")
    return t


def run(v: dict, tools, env: dict) -> Result:
    """tools: folders() -> [(scope, folder)]; approved(scope) -> {name: bytes}; exists(path); drive_present(root);
    make_shortcut(lnk, target, arguments, workdir) -> error text or ''; default_keep -> folder text."""
    action = v.get("action") or LIST
    if action not in ACTIONS:
        fail("Choose what to do.")
    folders = dict(tools.folders())
    items = scan(tools, env)
    if action == LIST:
        return list_result(items)
    if action == ADD:
        target = check_target(v.get("target"))
        scope = v.get("scope") or USER
        if scope not in SCOPES:
            fail("Choose whose Startup folder to use.")
        args = " ".join(str(v.get("arguments") or "").split())
        if len(args) > MAX_ARGS or any(ord(c) < 32 for c in args):
            fail(f"Arguments can have at most {MAX_ARGS} characters and no control characters.")
        folder = Path(folders.get(scope) or "")
        if not folder.is_dir():
            fail(f"{scope}'s Startup folder was not found.")
        lnk = unique(folder / (shortcut_name(v.get("name"), target) + ".lnk"))
        if v.get("dry_run"):
            return Result(items=[("Would add", lnk.name), ("In", str(folder)), ("Starts", f"{target} {args}".strip()),
                                 ("Changed", "nothing (dry run)")], note="Dry run: no shortcut was made.")
        err = tools.make_shortcut(lnk, target, args, str(Path(target).parent))
        if err or not lnk.is_file():
            fail(f"Windows could not make the shortcut ({err or 'no file was written'})." +
                 (" The all-users folder needs the app to run as administrator." if scope == COMMON else ""))
        return Result(items=[("Added", lnk.name), ("In", str(folder)), ("Starts", f"{target} {args}".strip())],
                      note="It will open the next time you sign in. Use 'Remove an item' to undo.")
    keep = removed_folder(v, tools.default_keep)
    if action == RESTORE:
        removed = sorted((p for p in keep.iterdir() if p.is_file()), key=lambda p: p.name.lower())
        p = pick_removed(removed, v.get("item"))
        scope = v.get("scope") or USER
        folder = Path(folders.get(scope) or "")
        if not folder.is_dir():
            fail(f"{scope}'s Startup folder was not found.")
        if v.get("dry_run"):
            return Result(items=[("Would put back", p.name), ("Into", str(folder)), ("Changed", "nothing (dry run)")],
                          note="Dry run: nothing was moved.")
        dest = move(p, folder)
        return Result(items=[("Put back", dest.name), ("Into", str(folder)), ("Opens at sign-in", "yes")],
                      note="If it was also switched off in Task Manager, switch it on there too.")
    chosen = [pick(items, v.get("item"))] if action == REMOVE else [it for it in items if it.state == "broken"]
    if not chosen:
        return Result(items=[("Broken shortcuts", "none"), ("Moved", "0")], note="Nothing to remove.")
    if v.get("dry_run"):
        return Result(items=[("Would move", str(len(chosen))), ("Into", str(keep)), ("Changed", "nothing (dry run)")],
                      columns=["Name", "Folder", "Starts"], rows=[[c.name, c.scope, c.target] for c in chosen],
                      note="Dry run: nothing was moved.")
    rows = []
    for c in chosen:
        try:
            dest = move(c.path, keep)
            rows.append([c.name, c.scope, f"moved to {dest}"])
        except InputError as e:
            rows.append([c.name, c.scope, f"NOT moved: {e}"])
    moved = sum(r[2].startswith("moved") for r in rows)
    return Result(items=[("Moved out of startup", f"{moved} of {len(chosen)}"), ("Kept in", str(keep))],
                  columns=["Name", "Folder", "Result"], rows=rows,
                  note="Nothing was deleted. 'Put a removed item back' moves an item into the Startup folder again.")
