"""Event Log Viewer (errors) — recent critical events and errors from the Windows logs, explained (read only)."""
import os
import subprocess
from datetime import datetime, timezone

import core
from smallapps_win.spec import Input, fail


def run_command(args, timeout=180):
    """Run a Windows tool with no console window; (exit code, stdout, stderr) as text."""
    if os.name != "nt":
        fail("This app reads the Windows event logs; it works on Windows only.")
    try:
        done = subprocess.run(args, capture_output=True, timeout=timeout,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError:
        fail(f"{args[0]} was not found on this PC.")
    except subprocess.TimeoutExpired:
        fail(f"Reading the event log took longer than {timeout} seconds. Choose fewer days or fewer events.")
    except OSError as e:
        fail(f"{args[0]} could not run ({e}).")
    out = (done.stdout or b"").decode("utf-8", errors="replace")
    err = (done.stderr or b"").decode("utf-8", errors="replace")
    return done.returncode, out, err


def compute(v: dict):
    now = datetime.now(timezone.utc)
    return core.run(v, run_command, now, now.astimezone().tzinfo)


SPEC = {
    "slug": "event-log-viewer-errors",
    "name": "Event Log Viewer (errors)",
    "tagline": "Recent system errors",
    "button": "Show errors",
    "inputs": [
        Input("log", "Log", "select", value=core.SYSTEM, options=core.LOGS,
              help="System: Windows and drivers. Application: programs."),
        Input("level", "Show", "select", value=core.ERRORS, options=core.LEVELS),
        Input("days", "Look back (days)", "number", value="7", help="0.1 to 90"),
        Input("max", "Most events to read", "number", value="500", help="10 to 5000, newest first"),
        Input("search", "Only events mentioning (optional)", help="A source, event ID or word, e.g. disk or 41"),
        Input("group", "Group repeats (count each kind of event)", "check", value=True),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
