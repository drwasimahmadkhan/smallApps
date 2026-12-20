"""Driver Lister — every installed device driver with its version and date, and devices that have problems."""
import os
import subprocess
from datetime import date

import core
from smallapps_win.spec import Input, fail


def run_command(args, timeout=180):
    """Run a Windows tool with no console window; (exit code, stdout, stderr) as text."""
    if os.name != "nt":
        fail("This app lists Windows device drivers; it works on Windows only.")
    try:
        done = subprocess.run(args, capture_output=True, timeout=timeout,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError:
        fail(f"{args[0]} was not found on this PC.")
    except subprocess.TimeoutExpired:
        fail(f"Windows took longer than {timeout} seconds to list the drivers. Try again.")
    except OSError as e:
        fail(f"{args[0]} could not run ({e}).")
    out = (done.stdout or b"").decode("utf-8", errors="replace")
    err = (done.stderr or b"").decode("utf-8", errors="replace")
    return done.returncode, out, err


def compute(v: dict):
    return core.run(v, run_command, date.today())


SPEC = {
    "slug": "driver-lister",
    "name": "Driver Lister",
    "tagline": "Installed drivers report",
    "button": "List drivers",
    "inputs": [
        Input("show", "Show", "select", value=core.ALL, options=core.SHOW),
        Input("search", "Search (device, class, provider or .inf)", help="For example: display, Realtek, net"),
        Input("years", "Call a driver old after (years)", "number", value="5", help="1 to 30"),
        Input("hide_ms", "Hide Microsoft's built-in drivers", "check", value=False),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
