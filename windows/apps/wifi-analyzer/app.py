"""Wi-Fi Analyzer — nearby Wi-Fi networks, their signal strength and channels, and the best channel for yours."""
import os
import subprocess

import core
from smallapps_win.spec import Input, fail


def netsh(args):
    """Run netsh with no console window; (exit code, output text)."""
    if os.name != "nt":
        fail("This app reads nearby Wi-Fi networks from Windows; it works on Windows only.")
    try:
        done = subprocess.run(args, capture_output=True, timeout=30,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError:
        fail("netsh was not found on this PC.")
    except subprocess.TimeoutExpired:
        fail("netsh took longer than 30 seconds to answer. Try again.")
    except OSError as e:
        fail(f"netsh could not run ({e}).")
    return done.returncode, core.decode_console((done.stdout or b"") + (done.stderr or b""))


def compute(v: dict):
    return core.run(v, netsh)


SPEC = {
    "slug": "wifi-analyzer",
    "name": "Wi‑Fi Analyzer",
    "tagline": "Nearby networks and signal strength",
    "button": "Scan",
    "inputs": [
        Input("mine", "Your Wi-Fi name (optional)",
              help="Marks your network and leaves it out of the channel advice"),
        Input("band", "Band", "select", value=core.ALL, options=core.BANDS),
        Input("min_signal", "Hide networks weaker than (%)", "number", value="0", help="0 to 100"),
        Input("sort", "Sort by", "select", value=core.BY_SIGNAL, options=core.SORTS),
        Input("per_ap", "List each access point separately (BSSID)", "check", value=False,
              help="Mesh systems and dual-band routers have several"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
