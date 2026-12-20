"""Browser History Cleaner — clear the history (and, if chosen, cache, cookies or saved passwords) of the browsers
installed for this Windows account. Dry run first; running browsers are skipped."""
import os
import subprocess

import core
from smallapps_win.files import WalkStats
from smallapps_win.spec import Input, Result, fail, human_size


def tasklist() -> str | None:
    """The running programs as `tasklist /fo csv /nh` prints them, or None when they cannot be listed."""
    if os.name != "nt":
        return None
    try:
        done = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, timeout=30,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (done.stdout or b"").decode("oem", errors="replace") if done.returncode == 0 else None


def _what(v: dict) -> list[str]:
    return [k for k, key in ((core.HISTORY, "history"), (core.CACHE, "cache"), (core.COOKIES, "cookies"),
                             (core.PASSWORDS, "passwords")) if v.get(key)]


def confirm(v: dict, env: dict | None = None):
    if not v.get("clear"):
        return None
    env = dict(os.environ) if env is None else env
    targets, _ = core.plan(env, v.get("browser") or core.ALL, _what(v), WalkStats())
    if not targets:
        return None
    warn = ""
    if v.get("cookies"):
        warn += "\n\nClearing cookies signs you out of websites (Gmail, Facebook, bank sites...)."
    if v.get("passwords"):
        warn += ("\n\nWARNING: saved passwords will be DELETED from these browsers on this PC. Make sure you know "
                 "your passwords or have them in a password manager or your Google/Microsoft account first.")
    return (f"Clear this from the browsers below? It cannot be undone.\n\n{core.describe(targets)}{warn}\n\n"
            "Close the browsers first; a running browser is skipped.")


ASK = object()  # compute() lists the running programs itself


def compute(v: dict, env: dict | None = None, tasks=ASK) -> Result:
    env = dict(os.environ) if env is None else env
    what = _what(v)
    stats = WalkStats()
    targets, notes = core.plan(env, v.get("browser") or core.ALL, what, stats)
    listing = tasklist() if tasks is ASK else tasks  # None: they could not be listed
    busy = core.running(listing) if listing is not None else set()
    clearing = bool(v.get("clear"))
    if clearing and listing is None:
        fail("Could not check which browsers are running, so nothing was cleared. Close your browsers and try again.")
    running_names = sorted({t.browser for t in targets if {b.name: b.exe for b in core.BROWSERS}[t.browser] in busy})
    if clearing:
        core.clear(targets, busy)
    for t in targets:
        if not clearing:
            t.result = (f"would be cleared, but {t.browser} is running: close it first" if t.browser in running_names
                        else "would be cleared")
    done = [t for t in targets if t.result.startswith(("cleared", "would be cleared"))]
    found = sorted({t.browser for t in targets})
    head = "Would be freed" if not clearing else "Cleared"
    items = [(head, human_size(sum(t.size for t in done))),
             ("Browsers found", ", ".join(found) or "none with anything to clear"),
             ("Items", f"{len(done)} of {len(targets)}"),
             ("Browsers running now", ", ".join(running_names) or "none")]
    if not clearing:
        notes.insert(0, "Dry run: nothing was deleted. Tick 'Clear now' to clear what is listed.")
    if running_names:
        notes.append("Close " + ", ".join(running_names) + " first (Edge and Chrome can keep running in the "
                     "background: check the tray icons, or turn off 'Startup boost' / 'Continue running background apps').")
    if what and core.HISTORY in what:
        notes.append("If sync is on in a browser, history kept in your Google or Microsoft account may come back; "
                     "clear it there too. The History file also holds the list of past downloads.")
    if stats.links:
        notes.append(f"{stats.links} link(s) inside cache folders were not followed.")
    if not targets:
        notes.insert(0, "Nothing to clear was found for the browsers and items chosen.")
    return Result(items=items, columns=["Browser", "Profile", "What", "Path", "Size", "Result"],
                  rows=[[t.browser, t.profile, t.what, str(t.path) + (" (folder)" if t.is_dir else ""),
                         human_size(t.size), t.result] for t in targets], note=" ".join(notes))


SPEC = {
    "slug": "browser-history-cleaner",
    "name": "Browser History Cleaner",
    "tagline": "Clear history from installed browsers",
    "button": "Go",
    "inputs": [
        Input("browser", "Browser", "select", value=core.ALL, options=core.CHOICES),
        Input("history", "Browsing and download history", "check", value=True),
        Input("cache", "Cached files (cache)", "check", value=True),
        Input("cookies", "Cookies (signs you out of websites)", "check", value=False),
        Input("passwords", "Saved passwords (WARNING: deletes them from this PC)", "check", value=False),
        Input("clear", "Clear now (untick for a dry run that only lists)", "check", value=False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
