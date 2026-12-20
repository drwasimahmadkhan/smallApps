"""Port Killer — find the program holding a busy port and stop it (after asking)."""
import os
import subprocess
import time

import core
from smallapps_win.spec import Input, fail


def _run(args, timeout=30):
    if os.name != "nt":
        fail("Port Killer reads Windows' netstat and tasklist; it works on Windows only.")
    try:
        done = subprocess.run(args, capture_output=True, timeout=timeout,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        fail(f"{args[0]} did not answer within {timeout} seconds. Try again.")
    except OSError as e:
        fail(f"{args[0]} could not run ({e}).")
    return done.returncode, core.decode(done.stdout) + core.decode(done.stderr)


class WindowsTools:
    own_pid = os.getpid()

    @staticmethod
    def netstat():
        code, text = _run(["netstat", "-ano"])
        if code != 0:
            fail(f"netstat failed (code {code}).")
        return text

    @staticmethod
    def tasklist():
        return _run(["tasklist", "/svc", "/fo", "csv", "/nh"])[1]

    @staticmethod
    def kill(args):
        return _run(args)

    @staticmethod
    def wait(seconds):
        time.sleep(seconds)


def confirm(v: dict):
    if v.get("action") != core.STOP or v.get("dry_run"):
        return None
    p = core.plan(v, WindowsTools.netstat(), WindowsTools.tasklist(), WindowsTools.own_pid)
    return core.describe(p, bool(v.get("force"))) or None


def compute(v: dict):
    return core.run(v, WindowsTools)


SPEC = {
    "slug": "port-killer",
    "name": "Port Killer",
    "tagline": "Free a busy port by stopping its process",
    "button": "Go",
    "inputs": [
        Input("port", "Port", value="3000", help="The busy port, e.g. 3000, 8080 or localhost:5173"),
        Input("protocol", "Protocol", "select", value="TCP", options=core.PROTOCOLS,
              help="Web and dev servers use TCP"),
        Input("action", "What to do", "select", value=core.FIND, options=core.ACTIONS),
        Input("force", "Force (needed for console programs such as node, python, java)", "check", value=True),
        Input("dry_run", "Only show what would be stopped", "check", value=False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
