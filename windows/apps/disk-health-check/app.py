"""Disk Health Check — the SMART health of every drive, with temperature and wear where Windows shows them."""
import os
import subprocess

import core
from smallapps_win.spec import Input, fail


def run_command(args, timeout=120):
    """Run a Windows tool with no console window; (exit code, stdout, stderr) as text."""
    if os.name != "nt":
        fail("This app reads drive health from Windows; it works on Windows only.")
    try:
        done = subprocess.run(args, capture_output=True, timeout=timeout,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError:
        fail(f"{args[0]} was not found on this PC.")
    except subprocess.TimeoutExpired:
        fail(f"Windows took longer than {timeout} seconds to answer. A drive may be busy or failing; try again.")
    except OSError as e:
        fail(f"{args[0]} could not run ({e}).")
    out = (done.stdout or b"").decode("utf-8", errors="replace")
    err = (done.stderr or b"").decode("utf-8", errors="replace")
    return done.returncode, out, err


def compute(v: dict):
    return core.run(v, run_command)


SPEC = {
    "slug": "disk-health-check",
    "name": "Disk Health Check",
    "tagline": "SMART status of drives",
    "button": "Check drives",
    "inputs": [
        Input("temp", "Warn when a drive is hotter than (°C)", "number", value="60",
              help="Most drives are happy below 50-60 °C"),
        Input("wear", "Warn when an SSD has used this much of its life (%)", "number", value="80"),
        Input("removable", "Include USB and SD card drives", "check", value=False),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
