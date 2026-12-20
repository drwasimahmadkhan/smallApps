"""Permission Auditor — files shared with everyone on a folder."""
import os
import subprocess
from pathlib import Path

import core
from smallapps_win.files import is_link, need_folder
from smallapps_win.spec import Input, Result, fail

MAX_FOLDERS = 5000
MAX_SINGLE = 500     # items asked about one by one when a folder listing leaves them out


def icacls(target: str) -> str:
    """What `icacls target /C` prints (Windows only)."""
    if os.name != "nt":
        fail("Permissions are read with Windows' icacls tool; this app works on Windows only.")
    try:
        done = subprocess.run(["icacls", target, "/C"], capture_output=True, timeout=300,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as e:
        fail(f"icacls could not run ({e}).")
    raw = done.stdout or b""
    if raw.count(b"\0") > len(raw) // 4:          # some systems print UTF-16
        return raw.decode("utf-16-le", errors="replace")
    try:
        return raw.decode("oem")
    except (LookupError, UnicodeDecodeError):
        return raw.decode("cp437", errors="replace")


def as_printed(path: str) -> str:
    """How icacls prints a path: characters the console's code page lacks become '?'."""
    if os.name != "nt":
        return path
    try:
        return path.encode("oem", errors="replace").decode("oem")
    except LookupError:
        return path


def walk(root: Path) -> tuple[dict[Path, list[Path]], int, int]:
    """{folder: its files and folders} for every folder below root, never through links or junctions;
    plus counts of links skipped and folders not readable."""
    tree, links, unreadable = {}, 0, 0
    stack = [root]
    while stack:
        d = stack.pop()
        try:
            entries = sorted(os.scandir(d), key=lambda e: e.name.lower())
        except OSError:
            unreadable += 1
            continue
        kids = []
        for e in entries:
            if is_link(e.path):
                links += 1
                continue
            kids.append(Path(e.path))
            try:
                if e.is_dir(follow_symlinks=False):
                    stack.append(Path(e.path))
            except OSError:
                unreadable += 1
        tree[d] = kids
        if len(tree) > MAX_FOLDERS:
            fail(f"The folder has more than {MAX_FOLDERS:,} folders inside. Choose a smaller folder.")
        if sum(len(k) for k in tree.values()) > core.MAX_ITEMS:
            fail(f"The folder has more than {core.MAX_ITEMS:,} files. Choose a smaller folder.")
    return tree, links, unreadable


def compute(v: dict, run=icacls, printed=as_printed) -> Result:
    root = need_folder(v.get("folder"), "folder to check")
    names = core.broad_names(v.get("groups", core.DEFAULT_BROAD))
    only_change = bool(v.get("only_change"))
    every = bool(v.get("every"))
    tree, links, unreadable = walk(root)
    entries = core.parse_icacls(run(str(root)), {printed(str(root)): str(root)})
    retries = 0
    for folder, kids in tree.items():
        if kids:
            entries.update(core.parse_icacls(run(str(folder / "*")), {printed(str(k)): str(k) for k in kids}))
        for k in kids:  # an item the folder listing left out (hidden files on some systems): ask about it alone
            if str(k) not in entries and retries < MAX_SINGLE:
                retries += 1
                entries.update(core.parse_icacls(run(str(k)), {printed(str(k)): str(k)}))
    checked = shared = changeable = errors = 0
    rows = []
    for path in [str(root)] + sorted((str(k) for kids in tree.values() for k in kids), key=str.lower):
        e = entries.get(path)
        if e is None or e.error:
            errors += 1
            continue
        checked += 1
        aces = core.exposure(e, names)
        if only_change:
            aces = [a for a in aces if core.can_change([a])]
        if not aces:
            continue
        shared += 1
        changeable += core.can_change(aces)
        if not (every or path == str(root) or any(not a.inherited for a in aces)):
            continue  # only inherits what its folder already shows
        rel = "." if path == str(root) else str(Path(path).relative_to(root))
        for a in aces:
            rows.append([rel, core.who(a.account), a.level, "inherited" if a.inherited else "set on this item"])
    items = [("Shared with a broad group", f"{shared:,}"), ("Of those, the group can change", f"{changeable:,}"),
             ("Files and folders checked", f"{checked:,}"), ("Could not be read", f"{errors:,}")]
    notes = []
    if not every and shared:
        notes.append("Items that only inherit the same access from their folder are counted but not listed; "
                     "tick 'List every item' to see them all.")
    if not shared:
        notes.append("No file or folder here gives access to the groups listed.")
    notes.append("Nothing was changed. To change access: right-click > Properties > Security.")
    if links:
        notes.append(f"{links} link(s) or junction(s) were not followed.")
    if unreadable:
        notes.append(f"{unreadable} folder(s) could not be opened.")
    return Result(items=items, columns=["File or folder", "Who", "Access", "Where it is set"], rows=rows,
                  note=" ".join(notes))


SPEC = {
    "slug": "permission-auditor",
    "name": "Permission Auditor",
    "tagline": "Files shared with everyone on a folder",
    "button": "Check permissions",
    "inputs": [
        Input("folder", "Folder to check", "folder"),
        Input("groups", "Broad groups to look for", value=core.DEFAULT_BROAD,
              help="Separate with ;. Windows prints group names in its own language; add yours if it is missing"),
        Input("only_change", "Only show access that allows changing or deleting", "check", value=False),
        Input("every", "List every item (also ones that only inherit access from their folder)", "check",
              value=False),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
