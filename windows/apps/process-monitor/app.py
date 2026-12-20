"""Process Monitor — the programs using the most CPU and memory, and ending one after you confirm."""
import os
import subprocess

import core
from smallapps_win.spec import Input, fail


def run_command(args, timeout=60):
    """Run a Windows tool with no console window; (exit code, stdout, stderr) as text."""
    if os.name != "nt":
        fail("This app reads Windows processes; it works on Windows only.")
    try:
        done = subprocess.run(args, capture_output=True, timeout=timeout,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError:
        fail(f"{args[0]} was not found on this PC.")
    except subprocess.TimeoutExpired:
        fail(f"Windows took longer than {timeout} seconds to answer. Try again.")
    except OSError as e:
        fail(f"{args[0]} could not run ({e}).")
    return done.returncode, core.decode_console(done.stdout or b""), core.decode_console(done.stderr or b"")


def confirm(v: dict):
    if os.name != "nt":
        return None
    return core.confirm_text(v, run_command, os.getpid())


def compute(v: dict):
    return core.run(v, run_command, os.getpid())


SPEC = {
    "slug": "process-monitor",
    "name": "Process Monitor",
    "tagline": "Top processes by CPU and memory",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.SHOW, options=core.ACTIONS),
        Input("sort", "Sort by", "select", value=core.BY_CPU, options=core.SORTS),
        Input("top", "How many to show", "number", value="15", help="1 to 500"),
        Input("seconds", "Measure CPU over (seconds)", "number", value="2", help="0.5 to 10"),
        Input("group", "Add up processes with the same name (e.g. all chrome.exe)", "check", value=False),
        Input("pid", "PID of the process to end", "number", help="From the PID column of the list"),
        Input("force", "Force (like Task Manager's End task; unsaved work is lost)", "check", value=False),
        Input("tree", "Also end the programs it started", "check", value=False),
        Input("dry_run", "Dry run: only show what would be done", "check", value=True),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
