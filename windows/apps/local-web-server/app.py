"""Local Web Server — serve a folder over HTTP (127.0.0.1 by default) until you stop it or close the window."""
import core
from smallapps_win.spec import Input, Result, fail


def confirm(v: dict):
    if v["action"] == core.ACTIONS[0] and v["lan"]:
        return (f"Every device on your network (Wi-Fi) will be able to open the files in\n{v['folder']}\n"
                "while the server runs. Windows may also ask to allow it through the firewall. Continue?")
    return None


def compute(v: dict) -> Result:
    action = v["action"]
    if action == core.ACTIONS[0]:
        info = core.start(v["folder"], v["port"], bool(v["lan"]), bool(v["listing"]), bool(v["hide"]))
        files, index = core.folder_summary(info["folder"], info["hide"])
        lan = ", ".join(info["lan"]) if info["lan"] else ("on, but no network address was found" if v["lan"]
                                                          else "no (only this computer)")
        return Result(items=[("Serving at", info["url"]), ("On your network", lan), ("Folder", info["folder"]),
                             ("Start page", "index.html" if index else ("folder listing" if info["listing"]
                                                                       else "none (add an index.html)")),
                             ("Files at the top", f"{files:,}")],
                      columns=["Time", "Client", "Method", "Path", "Status"], rows=[],
                      note="Open the address in a browser. The server runs until you press Stop or close this "
                           "window. Files are read when asked for, so edits show on the next reload. "
                           + ("Hidden files (.env, .git...) are not served." if info["hide"] else
                              "Hidden files ARE served."))
    if action == core.ACTIONS[1]:
        info = core.stop()
        if not info:
            fail("The server is not running.")
        return Result(items=[("Stopped", info["url"]), ("Folder", info["folder"]),
                             ("Requests answered", f"{info['requests']:,}")], note="The port is free again.")
    if action == core.ACTIONS[2]:
        info, log = core.status()
        if not info:
            return Result(items=[("Status", "not running"), ("Folder", "-"), ("Requests", "0")],
                          note="Choose Start serving to begin.")
        return Result(items=[("Status", f"running since {info['started']}"), ("Serving at", info["url"]),
                             ("Folder", info["folder"]), ("Requests", f"{len(log):,} (last {core.LOG_SIZE} kept)")],
                      columns=["Time", "Client", "Method", "Path", "Status"], rows=list(reversed(log)),
                      note="Newest requests first.")
    fail("Choose what to do.")


SPEC = {
    "slug": "local-web-server",
    "name": "Local Web Server",
    "tagline": "Serve a folder over HTTP",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.ACTIONS[0], options=core.ACTIONS),
        Input("folder", "Folder to serve", "folder", help="Its index.html opens first, if it has one"),
        Input("port", "Port", "number", value=8000, help="0 = any free port"),
        Input("lan", "Let other devices on my network open it (phones, other PCs)", "check", value=False),
        Input("listing", "Show folder listings", "check", value=True),
        Input("hide", "Do not serve hidden files (.env, .git, ...)", "check", value=True),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
