"""Ping and Port Checker — see whether computers answer and which of their ports are open."""
import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v)


SPEC = {
    "slug": "ping-and-port-checker",
    "name": "Ping and Port Checker",
    "tagline": "Check hosts and open ports",
    "button": "Check",
    "inputs": [
        Input("hosts", "Computers to check", "multiline", value="127.0.0.1",
              help="One per line: an IP address (192.168.1.1), a name (myserver, example.com) or name:port"),
        Input("ports", "Ports", value="80, 443, 3389",
              help="Numbers, ranges like 8000-8010, or names: http, https, ssh, rdp, smb, mysql, sqlserver"),
        Input("mode", "Check", "select", value=core.MODES[0], options=core.MODES),
        Input("timeout", "Time limit per check (seconds)", "number", value="2"),
        Input("count", "Pings per computer", "number", value="2"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
