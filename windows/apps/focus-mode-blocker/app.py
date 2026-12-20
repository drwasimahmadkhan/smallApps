"""Focus Mode Blocker — block distracting sites for a period through the hosts file, and unblock only its own lines."""
import os
import subprocess
from datetime import datetime

import core
from smallapps_win.spec import Input


def default_path() -> str:
    if os.name == "nt":
        return os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "drivers", "etc", "hosts")
    return "/etc/hosts"


def flush_dns() -> bool:
    """Make Windows forget names it already looked up, so the change applies at once."""
    if os.name != "nt":
        return False
    try:
        return subprocess.run(["ipconfig", "/flushdns"], capture_output=True, timeout=20,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def confirm(v: dict):
    return core.confirm_text(v, datetime.now())


def compute(v: dict):
    res = core.run(v, datetime.now())
    if v.get("action") in (core.BLOCK, core.UNBLOCK) and dict(res.items).get("Result") in ("blocked", "unblocked"):
        if os.name == "nt":
            res.items.append(("DNS cache", "cleared" if flush_dns() else "could not be cleared; run ipconfig /flushdns"))
    return res


def make_view(values: dict):
    return core.FocusView(core.hosts_path(values.get("path")), bool(values.get("auto", True)), after_change=flush_dns)


SPEC = {
    "slug": "focus-mode-blocker",
    "name": "Focus Mode Blocker",
    "tagline": "Block distracting sites for a period",
    "button": "Go",
    "inputs": [
        Input("sites", "Sites to block", "multiline", value="youtube.com\nfacebook.com",
              help="One per line, or paste web addresses. www. and m. are blocked too"),
        Input("preset", "Add a ready list", "select", value=next(iter(core.LISTS)), options=list(core.LISTS)),
        Input("minutes", "Block for (minutes)", "number", value="60", help="5 to 720"),
        Input("until", "Or block until (time of day, optional)", help="Like 17:30 or 5:30 pm; overrides the minutes"),
        Input("action", "What to do", "select", value=core.STATUS, options=core.ACTIONS),
        Input("auto", "Unblock by itself when the time is up (while the timer window is open)", "check", value=True),
        Input("path", "Hosts file", "file", value=default_path(),
              filetypes=[("Hosts file", "hosts*"), ("All files", "*.*")],
              help="Blocking and unblocking need 'Run as administrator'. A backup is saved before every change"),
    ],
    "compute": compute,
    "confirm": confirm,
    "live": make_view,
    "live_button": "Open timer window",
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
