"""Open Ports Viewer — which programs listen on which ports, and whether other devices can reach them."""
import os
import subprocess

import core
from smallapps_win.spec import Input, fail


def _run(args, timeout=30):
    if os.name != "nt":
        fail("Open Ports Viewer reads Windows' netstat and tasklist; it works on Windows only.")
    try:
        done = subprocess.run(args, capture_output=True, timeout=timeout,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        fail(f"{args[0]} did not answer within {timeout} seconds. Try again.")
    except OSError as e:
        fail(f"{args[0]} could not run ({e}).")
    return done.returncode, core.decode(done.stdout)


def compute(v: dict):
    code, netstat = _run(["netstat", "-ano"])
    if code != 0:
        fail(f"netstat failed (code {code}).")
    _, tasks = _run(["tasklist", "/svc", "/fo", "csv", "/nh"])
    return core.run(v, netstat, tasks)


SPEC = {
    "slug": "open-ports-viewer",
    "name": "Open Ports Viewer",
    "tagline": "Which apps listen on which ports",
    "button": "Show ports",
    "inputs": [
        Input("show", "Show", "select", value=core.SHOW_LISTEN, options=core.SHOWS),
        Input("protocol", "Protocol", "select", value="TCP and UDP", options=core.PROTOCOLS),
        Input("search", "Only this port or program (optional)",
              help="A port number such as 3389, or part of a program or service name such as chrome"),
        Input("hide_local", "Hide ports only this PC can reach (127.0.0.1)", "check", value=False),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
