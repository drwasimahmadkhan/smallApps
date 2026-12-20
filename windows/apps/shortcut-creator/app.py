"""Shortcut Creator — create desktop shortcuts in bulk."""
import os
import subprocess
from pathlib import Path

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result, fail

DESKTOP, OTHER = "My desktop", "Another folder"


def desktop() -> Path:
    if os.name == "nt":
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(32768)
            # CSIDL_DESKTOPDIRECTORY = 0x10: the real desktop folder, also when it is moved to OneDrive
            if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf) == 0 and buf.value:
                return Path(buf.value)
        except (OSError, AttributeError):
            pass
    return Path.home() / "Desktop"


def run_powershell(script: str) -> str:
    """Run one script; return what it printed (the OK / EXISTS / ERR lines)."""
    try:
        done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand",
                               core.encoded(script)], capture_output=True, timeout=180,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"ERR-ALL|{e}"
    out = (done.stdout or b"").decode("utf-8", errors="replace")
    if done.returncode != 0 and "|" not in out:
        err = (done.stderr or b"").decode("utf-8", errors="replace")
        out += "\nERR-ALL|" + " ".join(err.split())[:200]
    return out


def compute(v: dict, runner=None) -> Result:
    where = v.get("where") or DESKTOP
    if where == DESKTOP:
        place = desktop()
        if not place.is_dir():
            fail(f"The desktop folder was not found ({place}). Choose 'Another folder'.")
    elif where == OTHER:
        place = need_folder(v.get("folder"), "folder for the shortcuts")
    else:
        fail("Choose where to put the shortcuts.")
    plans = core.plan(v.get("targets", ""), place)
    create = bool(v.get("create"))
    if create:
        for p in plans:
            if p.status == core.READY and p.kind == "web":
                core.write_url(p)
        scripts = core.ps_scripts(plans)
        if scripts:
            if runner is None and os.name != "nt":
                for p in plans:
                    if p.status == core.READY:
                        p.status = "shortcuts to files and folders can only be made on Windows"
            else:
                for script, batch in scripts:
                    out = (runner or run_powershell)(script)
                    why = next((ln.split("|", 1)[1] for ln in out.splitlines() if ln.startswith("ERR-ALL|")), "")
                    core.apply_output(plans, out, batch, why)
    made = sum(p.status == core.MADE for p in plans)
    ready = sum(p.status == core.READY for p in plans)
    bad = sum(p.status not in (core.READY, core.MADE) for p in plans)
    kinds = {"web": "web page (.url)", "file": "file (.lnk)", "folder": "folder (.lnk)"}
    rows = [[p.line, p.name, kinds.get(p.kind, ""), p.target, p.status] for p in plans]
    if create:
        items = [("Shortcuts made", str(made)), ("Not made", str(bad)), ("Put in", str(place))]
        note = "Existing shortcuts were left as they were."
    else:
        items = [("Ready to make", str(ready)), ("Problems", str(bad)), ("Will go in", str(place))]
        note = "Preview only, nothing was made. Tick 'Make the shortcuts' and run again."
    return Result(items=items, columns=["Line", "Name", "Shortcut to", "Target", "Result"], rows=rows, note=note)


def confirm(v: dict):
    if v.get("create"):
        return "Make the shortcuts listed? Existing shortcuts are never replaced."
    return None


SPEC = {
    "slug": "shortcut-creator",
    "name": "Shortcut Creator",
    "tagline": "Create desktop shortcuts in bulk",
    "button": "Check",
    "inputs": [
        Input("targets", "Files, folders or web addresses", "multiline",
              help="One per line, with its full path or https:// address. To choose the shortcut's name write  "
                   "Name | target,  e.g.  Accounts | D:\\Shop\\accounts.xlsx"),
        Input("where", "Put the shortcuts on", "select", value=DESKTOP, options=[DESKTOP, OTHER]),
        Input("folder", "Another folder", "folder"),
        Input("create", "Make the shortcuts (otherwise only check)", "check", value=False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
