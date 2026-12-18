"""Broken Shortcut Cleaner — remove shortcuts pointing nowhere."""
import os
from pathlib import Path

import core
from smallapps_win.files import WalkStats, need_folder
from smallapps_win.spec import Input, Result, fail

DESKTOP, PUBLIC, START, OTHER = "My desktop", "Public desktop (all users)", "My Start menu", "Another folder"
CSIDL = {DESKTOP: 0x10, PUBLIC: 0x19, START: 0x02, "documents": 0x05}


def known_folder(key) -> Path | None:
    if os.name != "nt":
        return {DESKTOP: Path.home() / "Desktop", "documents": Path.home() / "Documents"}.get(key)
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(32768)
        if ctypes.windll.shell32.SHGetFolderPathW(None, CSIDL[key], None, 0, buf) == 0 and buf.value:
            return Path(buf.value)
    except (OSError, AttributeError):
        pass
    return None


def recycle(paths: list[Path]) -> None:
    """Send files to the Recycle Bin with Windows' own SHFileOperation (they can be restored from there)."""
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        if ctypes.sizeof(ctypes.c_void_p) == 4:
            _pack_ = 1  # shellapi.h packs this structure to 1 byte on 32-bit Windows
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", ctypes.c_void_p),
                    ("pTo", ctypes.c_void_p), ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", ctypes.c_void_p)]

    names = core.recycle_list(paths)
    buf = (ctypes.c_wchar * len(names))(*names)  # keeps the zeros between names
    op = SHFILEOPSTRUCTW(None, 3, ctypes.cast(buf, ctypes.c_void_p), None, core.RECYCLE_FLAGS, False, None,
                         None)  # FO_DELETE to the Recycle Bin; asks first where a drive has no Recycle Bin
    ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))


def quiet_exists(path: str) -> bool | None:
    """core.exists_or_unknown, but an empty card reader or DVD drive cannot pop up an "insert a disk" box on
    Windows."""
    if os.name != "nt":
        return core.exists_or_unknown(path)
    import ctypes

    k32 = ctypes.windll.kernel32
    old = k32.SetErrorMode(1)  # SEM_FAILCRITICALERRORS
    try:
        return core.exists_or_unknown(path)
    finally:
        k32.SetErrorMode(old)


def compute(v: dict, exists=quiet_exists, env: dict | None = None) -> Result:
    env = dict(os.environ) if env is None else env
    where = v.get("where") or DESKTOP
    if where == OTHER:
        folder = need_folder(v.get("folder"), "folder with shortcuts")
    elif where in (DESKTOP, PUBLIC, START):
        folder = known_folder(where)
        if folder is None or not folder.is_dir():
            fail(f"{where} was not found on this computer. Choose 'Another folder'.")
    else:
        fail("Choose where to look for shortcuts.")
    action = v.get("action") or core.ACTIONS[0]
    if action not in core.ACTIONS:
        fail("Choose what to do with broken shortcuts.")
    t = (v.get("target") or "").strip().strip('"')
    docs = known_folder("documents") or folder
    target = Path(t) if t else docs / "Broken shortcuts"
    stats = WalkStats()
    links = core.scan(folder, bool(v.get("recursive")), env, exists, stats, skip=[target])
    chosen = core.to_remove(links, bool(v.get("drives_too")))
    done, log_error = 0, ""
    if chosen and action == core.ACTIONS[1]:
        done, log_error = core.move_to(chosen, target)
    elif chosen and action == core.ACTIONS[2]:
        if os.name != "nt":
            fail("The Recycle Bin can only be used on Windows. Choose 'Move them to a folder'.")
        recycle([l.path for l in chosen])
        for l in chosen:
            l.result = "in the Recycle Bin" if not l.path.exists() else "could not be removed"
        done = sum(l.result == "in the Recycle Bin" for l in chosen)
    order = {core.BROKEN: 0, core.NO_DRIVE: 1, core.NETWORK: 2, core.UNKNOWN: 3, core.WORKS: 4}
    links.sort(key=lambda l: (order[l.state], str(l.path).lower()))
    rows = [[l.path.name, l.state, l.target, l.result, str(l.path.parent)] for l in links]
    count = lambda s: sum(l.state == s for l in links)  # noqa: E731
    items = [("Broken shortcuts", str(count(core.BROKEN))), ("Working shortcuts", str(count(core.WORKS))),
             ("Drive not connected", str(count(core.NO_DRIVE))),
             ("Not checked (network or unreadable)", str(count(core.NETWORK) + count(core.UNKNOWN)))]
    if action != core.ACTIONS[0]:
        items.insert(0, ("Shortcuts removed", f"{done} of {len(chosen)}"))
    notes = []
    if action == core.ACTIONS[1] and done:
        notes.append(log_error or f"Moved to {target}; '{core.LOG}' there lists where each one was.")
    if chosen and action != core.ACTIONS[0] and done < len(chosen):
        notes.append(f"{len(chosen) - done} could not be removed; the Done column says why.")
    elif action == core.ACTIONS[0]:
        notes.append("Nothing was changed." if chosen else "No broken shortcuts found.")
    if count(core.NO_DRIVE) and not v.get("drives_too"):
        notes.append("Shortcuts to drives that are not plugged in are kept; plug the drive in or tick the option.")
    if stats.unreadable:
        notes.append(f"{stats.unreadable} folder(s) could not be read.")
    return Result(items=items, columns=["Shortcut", "State", "Points to", "Done", "Folder"], rows=rows,
                  note=" ".join(notes))


def confirm(v: dict):
    a = v.get("action")
    if a == core.ACTIONS[1]:
        return "Move the broken shortcuts into the chosen folder? Only the shortcuts move, nothing else."
    if a == core.ACTIONS[2]:
        return "Send the broken shortcuts to the Recycle Bin? You can restore them from there."
    return None


SPEC = {
    "slug": "broken-shortcut-cleaner",
    "name": "Broken Shortcut Cleaner",
    "tagline": "Remove shortcuts pointing nowhere",
    "button": "Check shortcuts",
    "inputs": [
        Input("where", "Look in", "select", value=DESKTOP, options=[DESKTOP, PUBLIC, START, OTHER],
              help="Removing from the Public desktop needs 'Run as administrator'"),
        Input("folder", "Another folder", "folder"),
        Input("recursive", "Include subfolders", "check", value=True),
        Input("action", "Then", "select", value=core.ACTIONS[0], options=core.ACTIONS),
        Input("drives_too", "Also remove shortcuts to drives that are not plugged in", "check", value=False),
        Input("target", "Folder for moved shortcuts (empty = Documents\\Broken shortcuts)", "folder"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
