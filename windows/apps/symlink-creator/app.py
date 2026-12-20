"""Symlink Creator — create links between folders easily (junctions, symbolic links and hard links)."""
import os

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result


def junction_maker():
    if os.name != "nt":
        return None
    try:
        import _winapi  # part of Python on Windows; makes the same junction as mklink /J
    except ImportError:
        return None
    return _winapi.CreateJunction


def compute(v: dict) -> Result:
    place = need_folder(v.get("place"), "folder to put the links in")
    plans = core.plan(v.get("targets", ""), place, v.get("kind") or core.JUNCTION)
    create = bool(v.get("create"))
    made = core.make(plans, junction_maker()) if create else 0
    ready = sum(p.status == core.READY for p in plans)
    problems = sum(not p.ok for p in plans)
    rows = [[p.line, p.name, str(p.link or ""), str(p.target or ""), p.status] for p in plans]
    if create:
        items = [("Links made", str(made)), ("Not made", str(problems)), ("Lines read", str(len(plans)))]
        note = "Delete a link like any shortcut: the folder or file it points to is not touched."
    else:
        items = [("Ready to make", str(ready)), ("Problems", str(problems)), ("Lines read", str(len(plans)))]
        note = "Preview only, nothing was made. Tick 'Make the links' and run again."
    cmds = "\n".join(c for c in (core.command(p) for p in plans if p.ok) if c)
    return Result(items=items, text=("Same links as Command Prompt lines:\n" + cmds) if cmds else None,
                  columns=["Line", "Link name", "Link", "Points to", "Result"], rows=rows, note=note)


def confirm(v: dict):
    if v.get("create"):
        return "Make the links listed? Nothing that already exists is replaced."
    return None


SPEC = {
    "slug": "symlink-creator",
    "name": "Symlink Creator",
    "tagline": "Create links between folders easily",
    "button": "Check",
    "inputs": [
        Input("targets", "Folders or files to link to", "multiline",
              help="One full path per line. To choose the link's name write  Name | path,  e.g.  "
                   "Photos | D:\\Pictures. Otherwise the link takes the target's name"),
        Input("place", "Put the links in this folder", "folder"),
        Input("kind", "Kind of link", "select", value=core.JUNCTION, options=core.TYPES,
              help="Junction: a folder that opens another folder on this PC. Symbolic link: also files and "
                   "network shares. Hard link: a second name for a file on the same drive"),
        Input("create", "Make the links (otherwise only check)", "check", value=False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
