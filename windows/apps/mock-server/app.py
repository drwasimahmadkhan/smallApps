"""Mock Server — answer HTTP requests with fixed JSON so an app or website can be built before its API exists."""
import socket

import core
from smallapps_win.spec import Input, Result, fail

COLUMNS = ["Method", "Path", "Status", "Address", "Takes"]


def lan_addresses():
    try:
        return sorted({a for a in socket.gethostbyname_ex(socket.gethostname())[2] if not a.startswith("127.")})
    except OSError:
        return []


def confirm(v: dict):
    if v["action"] == core.ACTIONS[0] and v["lan"]:
        return ("Every device on your network (Wi-Fi) will be able to call these mock endpoints while the server "
                "runs, and Windows may ask to allow it through the firewall. Continue?")
    return None


def compute(v: dict) -> Result:
    action = v["action"]
    if action in (core.ACTIONS[0], core.ACTIONS[3]):
        routes = core.parse_routes(core.load_text(v["routes"], v["file"]))
        port, delay = core.check_options(v["port"], v["delay"])
        if action == core.ACTIONS[3]:
            return Result(items=[("Routes", str(len(routes))), ("Methods", ", ".join(sorted({r.method for r in routes}))),
                              ("With {name} parts", str(sum(1 for r in routes if r.params)))],
                          columns=COLUMNS, rows=core.route_rows(routes), note="The routes are valid JSON and ready.")
        info = core.start(routes, port, delay, bool(v["cors"]), bool(v["lan"]))
        lan = ", ".join(f"http://{a}:{info['port']}" for a in lan_addresses()) if v["lan"] else "no (only this computer)"
        return Result(items=[("Running at", info["url"]), ("On your network", lan or "on, but no address found"),
                             ("Routes", str(info["routes"])), ("Delay", f"{delay} ms"),
                             ("CORS", "allowed from any page" if v["cors"] else "off")],
                      columns=COLUMNS, rows=core.route_rows(routes, info["url"]),
                      note="Runs until you press Stop or close this window. To change the routes, Stop and Start again.")
    if action == core.ACTIONS[1]:
        info = core.stop()
        if not info:
            fail("The mock server is not running.")
        return Result(items=[("Stopped", info["url"]), ("Requests answered", f"{info['requests']:,}"),
                             ("Routes", str(info["routes"]))], note="The port is free again.")
    if action == core.ACTIONS[2]:
        info, log, routes = core.status()
        if not info:
            return Result(items=[("Status", "not running"), ("Routes", "-"), ("Requests", "0")],
                          note="Choose Start to begin.")
        missed = sum(1 for row in log if row[3] in ("404", "405"))
        return Result(items=[("Status", f"running since {info['started']}"), ("Running at", info["url"]),
                             ("Requests", f"{len(log):,} (last {core.LOG_SIZE} kept)"), ("Not mocked (404/405)", str(missed))],
                      columns=["Time", "Method", "Path", "Status", "Route"], rows=list(reversed(log)),
                      note="Newest first. A 404 row shows a call your app makes that has no mock yet.")
    fail("Choose what to do.")


SPEC = {
    "slug": "mock-server",
    "name": "Mock Server",
    "tagline": "Return fixed JSON for endpoints",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.ACTIONS[0], options=core.ACTIONS),
        Input("routes", "Routes (JSON: \"METHOD /path [status]\": reply)", "multiline", value=core.EXAMPLE,
              help="{id} in a path matches any value and is put into the reply wherever \"{id}\" appears"),
        Input("file", "Or load routes from a .json file", "file", filetypes=[("JSON", "*.json")]),
        Input("port", "Port", "number", value=3001, help="0 = any free port"),
        Input("delay", "Delay before each reply (ms)", "number", value=0, help="Try 1500 to see loading spinners"),
        Input("cors", "Allow calls from web pages on other ports (CORS)", "check", value=True),
        Input("lan", "Let other devices on my network call it (phones)", "check", value=False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
