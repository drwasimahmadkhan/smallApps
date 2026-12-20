"""System Info Viewer — CPU, RAM, disk and Windows details in one place (read only)."""
import os
import subprocess
from datetime import datetime

import core
from smallapps_win.spec import Input, fail


def run_command(args, timeout=90):
    """Run a Windows tool with no console window; (exit code, stdout, stderr) as text."""
    if os.name != "nt":
        fail("This app reads Windows system details; it works on Windows only.")
    try:
        done = subprocess.run(args, capture_output=True, timeout=timeout,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError:
        fail(f"{args[0]} was not found on this PC.")
    except subprocess.TimeoutExpired:
        fail(f"Windows took longer than {timeout} seconds to answer. Try again.")
    except OSError as e:
        fail(f"{args[0]} could not run ({e}).")
    out = (done.stdout or b"").decode("utf-8", errors="replace")
    err = (done.stderr or b"").decode("utf-8", errors="replace")
    return done.returncode, out, err


def compute(v: dict):
    return core.run(v, run_command, datetime.now())


SPEC = {
    "slug": "system-info-viewer",
    "name": "System Info Viewer",
    "tagline": "CPU, RAM, disk and OS details at a glance",
    "button": "Show details",
    "inputs": [
        Input("show", "Show", "select", value=core.ALL, options=core.SHOW),
        Input("drives", "Drives", "select", value=core.LOCAL, options=core.DRIVES),
        Input("units", "Sizes", "select", value=core.BINARY, options=core.UNITS,
              help="A '1 TB' disk is 1000³-based on the box but shows as about 931 GB in Windows"),
        Input("low_space", "Warn when a drive has less free space than (%)", "number", value="10",
              help="0 to 100"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
