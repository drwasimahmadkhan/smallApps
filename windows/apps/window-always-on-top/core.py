"""Window Always on Top core: list the open windows, find the one the user means, and report what happened.

app.py lists top-level windows with EnumWindows and pins with SetWindowPos(HWND_TOPMOST) / unpins with
HWND_NOTOPMOST — the same "always on top" switch Task Manager and video players use. It changes nothing but
that window's stacking, and only until the window closes; no settings are saved. Windows does not let a normal
program change a window of a program running as administrator, so those are reported, not skipped silently.
"""
from __future__ import annotations

import re

from smallapps_win.spec import Result, fail, number

LIST, PIN, UNPIN, FRONT, UNPIN_ALL = ("List windows", "Pin a window on top", "Unpin a window",
                                      "Pin the window in front (after a delay)", "Unpin all windows this app pinned")
ACTIONS = [LIST, PIN, UNPIN, FRONT, UNPIN_ALL]
# shell windows that are never offered: the desktop, the taskbar, the Start and notification layers
SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Windows.UI.Core.CoreWindow",
                 "NotifyIconOverflowWindow"}


def visible_windows(raw: list[dict], own_pid: int) -> list[dict]:
    """Windows worth offering, numbered in a stable order (program, then title).
    raw: {'hwnd', 'title', 'exe', 'pid', 'cls', 'topmost', 'tool', 'cloaked'}."""
    keep = [w for w in raw if w.get("title", "").strip() and not w.get("tool") and not w.get("cloaked")
            and w.get("cls") not in SHELL_CLASSES and w.get("pid") != own_pid]
    keep.sort(key=lambda w: (w.get("exe", "").lower(), w["title"].lower(), w["hwnd"]))
    for i, w in enumerate(keep, 1):
        w["n"] = i
    return keep


def find(windows: list[dict], query) -> dict:
    """The one window meant by a list number, the title (or part of it) or the program name (notepad)."""
    q = " ".join(str(query or "").split())
    if not q:
        fail("Type the window's number from the list, or part of its title (e.g. Calculator).")
    if not windows:
        fail("No windows are open that can be pinned.")
    if re.fullmatch(r"#?\d+", q):
        n = int(number(q.lstrip("#"), "Window number", integer=True, minimum=1))
        hit = next((w for w in windows if w.get("n") == n), None)
        if hit is None:
            fail(f"There is no window {n} in the list; there are {len(windows)}. List the windows again.")
        return hit
    ql = q.lower()
    for test in (lambda w: w["title"].lower() == ql,
                 lambda w: w["exe"].lower().removesuffix(".exe") == ql.removesuffix(".exe"),
                 lambda w: w["title"].lower().startswith(ql),
                 lambda w: ql in w["title"].lower()):
        hits = [w for w in windows if test(w)]
        if len(hits) == 1:
            return hits[0]
        if len(hits) > 1:
            shown = "; ".join(f"{w['n']}: {short(w['title'])}" for w in hits[:6])
            fail(f'{len(hits)} windows match "{q}" ({shown}{"; ..." if len(hits) > 6 else ""}). '
                 "Type its number or more of the title.")
    fail(f'No open window has "{q}" in its title. List the windows to see what is open.')


def short(title: str, n: int = 50) -> str:
    return title if len(title) <= n else title[:n - 1] + "…"


def outcome(w: dict, pin: bool, call_ok: bool, now_topmost: bool | None) -> str:
    """What to tell the user after SetWindowPos (call_ok) and reading the style back (now_topmost)."""
    if now_topmost is None:
        return "the window closed meanwhile"
    if now_topmost == pin:
        if w.get("topmost") == pin:
            return "it already was on top" if pin else "it was not on top"
        return "pinned on top" if pin else "unpinned"
    return ("not changed: Windows did not allow it (the program probably runs as administrator: run this app as "
            "administrator to change it) or the program switched itself back")


def table(windows: list[dict], items: list[tuple[str, str]] | None = None, note: str = "") -> Result:
    rows = [[w["n"], short(w["title"], 70), w["exe"] or "?", "yes" if w["topmost"] else ""] for w in windows]
    pinned = sum(1 for w in windows if w["topmost"])
    head = items or []
    head += [("Windows open", str(len(windows))), ("On top now", str(pinned))]
    return Result(items=head, columns=["#", "Window", "Program", "On top"], rows=rows,
                  note=note or "Type a window's number or part of its title, then choose Pin or Unpin. Pinned "
                               "windows stay on top until unpinned or closed.")
