"""Wi-Fi Password Viewer — the Wi-Fi networks this PC remembers, their security and saved passwords."""
import os
import subprocess

import core
from smallapps_win.spec import Input, fail


def netsh(args):
    """Run netsh with no console window; (exit code, output text)."""
    if os.name != "nt":
        fail("Saved Wi-Fi passwords are kept by Windows; this app works on Windows only.")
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
    "slug": "wifi-password-viewer",
    "name": "Wi‑Fi Password Viewer",
    "tagline": "Saved Wi-Fi passwords on your PC",
    "button": "Show networks",
    "inputs": [
        Input("show", "Show passwords on screen", "check", value=False,
              help="Only for your own PC. Some passwords need the app to run as administrator."),
        Input("filter", "Only networks whose name contains", help="Leave empty for all saved networks"),
        Input("save", "Also save the list to a file (optional)", "savefile",
              filetypes=[("CSV", "*.csv"), ("Text", "*.txt")],
              help="Passwords go into the file only when they are shown. Keep the file private."),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
