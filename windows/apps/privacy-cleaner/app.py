"""Privacy Cleaner — clear recent-files lists, jump lists, old temp files, thumbnails, error reports and typed
history for this Windows account. Dry run first."""
import os
import subprocess
import time
from pathlib import Path

import core
from smallapps_win.files import WalkStats
from smallapps_win.spec import Input, Result, human_size


class WindowsRegistry:
    """reg.exe, run with a list of arguments (no shell) and a time limit."""

    @staticmethod
    def _run(args: list[str]) -> tuple[int, str]:
        if os.name != "nt":
            return 1, "the registry exists on Windows only"
        try:
            done = subprocess.run(args, capture_output=True, timeout=30,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.TimeoutExpired) as e:
            return 1, str(e)
        return done.returncode, (done.stdout or b"").decode("oem", errors="replace") + \
            (done.stderr or b"").decode("oem", errors="replace")

    def query(self, key: str) -> tuple[int, str]:
        return self._run(["reg", "query", key, "/s"])

    def run(self, args: list[str]) -> tuple[int, str]:
        return self._run(args)


CHECKS = [("recent", core.RECENT), ("jump", core.JUMP), ("temp", core.TEMP), ("thumbs", core.THUMBS),
          ("wer", core.WER), ("typed", core.TYPED)]


def _chosen(v: dict) -> list[str]:
    return [label for key, label in CHECKS if v.get(key)]


def _gather(v: dict, env: dict, now: float, reg):
    chosen = _chosen(v)
    stats = WalkStats()
    items, notes = core.gather(env, chosen, core.days(v.get("days", "1")), now, stats)
    if core.TYPED in chosen:
        items += core.registry_items(reg)
    return chosen, items, notes, stats


def confirm(v: dict, env: dict | None = None, now: float | None = None, reg=None):
    if not v.get("clear"):
        return None
    env = dict(os.environ) if env is None else env
    _, items, _, _ = _gather(v, env, time.time() if now is None else now, reg or WindowsRegistry())
    if not items:
        return None
    lines = "\n".join(f"  {w}: {n:,} item(s), {s}" for w, n, s in core.summary(items))
    jump = ("\n\nJump lists also hold the items you pinned on taskbar and Start icons; those go too."
            if v.get("jump") else "")
    return (f"Clear these for your account? The files listed are deleted (not to the Recycle Bin).\n\n{lines}{jump}"
            "\n\nYour own documents and photos are not touched; only these lists, caches and temp files.")


def compute(v: dict, env: dict | None = None, now: float | None = None, reg=None) -> Result:
    env = dict(os.environ) if env is None else env
    now = time.time() if now is None else now
    reg = reg or WindowsRegistry()
    chosen, items, notes, stats = _gather(v, env, now, reg)
    clearing = bool(v.get("clear"))
    if clearing:
        core.clear_files(items)
        core.clear_registry(items, reg)
        if core.TEMP in chosen:
            t = env.get("TEMP") or env.get("TMP") or str(Path(env["LOCALAPPDATA"], "Temp"))
            if core.inside(t, env["USERPROFILE"]):
                core.remove_empty_dirs(Path(t))
    else:
        for it in items:
            it.result = "would be cleared"
    done = [i for i in items if i.result in ("cleared", "would be cleared")]
    skipped = [i for i in items if i.result.startswith("skipped")]
    if not clearing:
        notes.insert(0, "Dry run: nothing was changed. Tick 'Clear now' to clear what is listed.")
    if skipped:
        notes.append(f"{len(skipped)} item(s) were in use and were left; most are cleared after a restart.")
    if not items:
        notes.insert(0, "Nothing to clear was found for the items chosen.")
    if stats.links:
        notes.append(f"{stats.links} link(s) or junction(s) were not followed.")
    notes.append("Only your own account is touched. Cloud services (OneDrive, Google, Office online) keep their "
                 "own recent lists, which this app does not reach.")
    per = {w: n for w, n, _ in core.summary(done)}
    return Result(items=[("Cleared" if clearing else "Would be cleared",
                          f"{sum(i.count for i in done):,} item(s), {human_size(sum(i.size for i in done))}"),
                         ("Recent files and jump lists", f"{per.get(core.RECENT, 0) + per.get(core.JUMP, 0):,}"),
                         ("Temp files", f"{per.get(core.TEMP, 0):,}"),
                         ("Typed history entries", f"{per.get(core.TYPED, 0):,}"),
                         ("Skipped (in use)", f"{len(skipped):,}")],
                  columns=["What", "Where", "Size", "Result"],
                  rows=[[i.what, i.path + (f" ({i.count} entries)" if i.registry else ""),
                         "" if i.registry else human_size(i.size), i.result] for i in items],
                  note=" ".join(notes))


SPEC = {
    "slug": "privacy-cleaner",
    "name": "Privacy Cleaner",
    "tagline": "Clear recent documents and temp data",
    "button": "Go",
    "inputs": [
        Input("recent", "Recent files list (Explorer and Office)", "check", value=True),
        Input("jump", "Jump lists on taskbar and Start (pinned items there go too)", "check", value=False),
        Input("temp", "Temp files", "check", value=True),
        Input("days", "Only temp files older than (days)", value="1", help="0 = all temp files not in use"),
        Input("thumbs", "Thumbnail cache (small pictures of your files)", "check", value=False),
        Input("wer", "Windows error reports", "check", value=True),
        Input("typed", "Run box, address bar and recent-documents history (registry)", "check", value=True),
        Input("clear", "Clear now (untick for a dry run that only lists)", "check", value=False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
