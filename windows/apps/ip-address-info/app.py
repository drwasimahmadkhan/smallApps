"""IP Address Info — this PC's local IP details (subnet, router, DNS) and, if you ask, its public IP."""
import os
import subprocess

import core
from smallapps_win.spec import Input, fail


def run_command(args, timeout=60):
    """Run a Windows tool with no console window; (exit code, stdout, stderr) as text."""
    if os.name != "nt":
        fail("This app reads Windows network settings; it works on Windows only.")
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
    return core.run(v, run_command)


SPEC = {
    "slug": "ip-address-info",
    "name": "IP Address Info",
    "tagline": "Local and public IP details",
    "button": "Show IP details",
    "inputs": [
        Input("show", "Adapters", "select", value=core.CONNECTED, options=core.SHOW),
        Input("ipv6", "Also show IPv6 addresses", "check", value=False),
        Input("public", "Look up my public IP address (sends one request to the service below)", "check",
              value=False),
        Input("service", "Public-IP service address",
              help="Type one you trust, e.g. https://api.ipify.org or https://icanhazip.com. "
                   "Only used when the box above is ticked."),
        Input("timeout", "Time limit for the lookup (seconds)", "number", value="5", help="1 to 30"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
