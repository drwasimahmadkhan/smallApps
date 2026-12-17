"""Open Ports Viewer core: which programs on this PC listen on which ports, and who can reach them.

Read-only. Windows' own tools are used:
  netstat -ano                  every socket with the process id (PID) that owns it
  tasklist /svc /fo csv /nh     program name and Windows services of each PID
netstat is read by position, not by its words, so it works in any Windows language. A TCP socket is
listening when its remote end is port 0; every UDP socket is bound to its port.

"Reachable from" says who could connect if the Windows Firewall lets them in:
  all networks     bound to 0.0.0.0 or :: (every network card): other devices on your network can try it
  this PC only     bound to 127.0.0.1 or ::1: only programs on this computer
  <address>        bound to one network card's address: devices on that network can try it
The firewall may still block a port that is open to all networks; this app does not read firewall rules.
Port names are the usual meaning from the IANA list; any program can use any port, so check the program.
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field

from smallapps_win.spec import Result, fail, number

SHOW_LISTEN, SHOW_ALL = "Listening ports", "Listening ports and active connections"
SHOWS = [SHOW_LISTEN, SHOW_ALL]
PROTOCOLS = ["TCP and UDP", "TCP", "UDP"]
MAX_FILTER = 100
# Usual meaning of common ports (IANA service names and well-known Windows uses).
KNOWN = {
    20: "FTP data", 21: "FTP", 22: "SSH", 23: "Telnet", 25: "SMTP mail", 53: "DNS", 67: "DHCP server",
    68: "DHCP client", 69: "TFTP", 80: "HTTP web server", 110: "POP3 mail", 123: "NTP time", 135: "Windows RPC",
    137: "NetBIOS name", 138: "NetBIOS datagram", 139: "NetBIOS file sharing", 143: "IMAP mail",
    161: "SNMP", 389: "LDAP", 443: "HTTPS web server", 445: "SMB file and printer sharing", 500: "IPsec IKE (VPN)",
    587: "SMTP mail submission", 631: "IPP printing", 993: "IMAPS mail", 995: "POP3S mail", 1433: "SQL Server",
    1434: "SQL Server browser", 1521: "Oracle database", 1723: "PPTP VPN", 1900: "SSDP / UPnP discovery",
    3306: "MySQL / MariaDB", 3389: "Remote Desktop", 4500: "IPsec NAT-T (VPN)", 5353: "mDNS (Bonjour)",
    5355: "LLMNR name lookup", 5357: "Web Services for Devices", 5432: "PostgreSQL", 5900: "VNC remote control",
    5985: "WinRM remote management", 5986: "WinRM over HTTPS", 6379: "Redis", 7680: "Windows Update delivery",
    8080: "HTTP alternate / dev server", 8443: "HTTPS alternate", 9100: "Printer (raw)", 11211: "Memcached",
    27017: "MongoDB",
}
# Ports that let other computers control this PC or read its files: worth a look when open to all networks.
SENSITIVE = {21, 23, 135, 139, 445, 3389, 5900, 5985, 5986}


@dataclass
class Socket:
    proto: str
    host: str
    port: int
    remote_host: str
    remote_port: int | None
    state: str
    pid: int

    @property
    def listening(self) -> bool:
        return self.proto == "UDP" or self.remote_port == 0


@dataclass
class Proc:
    pid: int
    name: str
    services: list[str] = field(default_factory=list)


def decode(raw: bytes | None) -> str:
    """Console output: UTF-8 when it is valid, else the console's OEM code page (cp437 off Windows)."""
    raw = raw or b""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        pass
    for enc in ("oem", "cp437"):
        try:
            return raw.decode(enc, errors="replace")
        except LookupError:
            continue
    return raw.decode("latin-1")


def split_address(text: str) -> tuple[str, int | None]:
    host, sep, port = text.strip().rpartition(":")
    if not sep:
        return text.strip(), None
    host = host[1:-1] if host.startswith("[") and host.endswith("]") else host
    return host, (int(port) if port.isdigit() else None)


def parse_netstat(text: str) -> list[Socket]:
    """Sockets from 'netstat -ano' (any Windows language)."""
    out = []
    for line in str(text or "").splitlines():
        parts = line.split()
        if len(parts) < 4 or parts[0].upper() not in ("TCP", "UDP") or not parts[-1].isdigit():
            continue
        proto = parts[0].upper()
        host, port = split_address(parts[1])
        rhost, rport = split_address(parts[2])
        if port is None or not 0 <= port <= 65535:
            continue
        state = " ".join(parts[3:-1]) if proto == "TCP" else ""
        out.append(Socket(proto, host, port, rhost, rport, state, int(parts[-1])))
    return out


def parse_tasklist(text: str) -> dict[int, Proc]:
    """PID -> program from 'tasklist /svc /fo csv /nh'. The "N/A" word (in Windows' language) is taken from
    PID 0 and 4, which never run services."""
    rows = [r for r in csv.reader(io.StringIO(str(text or ""))) if len(r) >= 2 and r[1].strip().isdigit()]
    none = {"N/A"} | {r[2].strip() for r in rows if len(r) > 2 and r[1].strip() in ("0", "4")}
    procs = {}
    for row in rows:
        svc = row[2].strip() if len(row) > 2 else ""
        procs[int(row[1])] = Proc(int(row[1]), row[0].strip(),
                                  [] if svc in none else [s.strip() for s in svc.split(",") if s.strip()])
    return procs


def reach(host: str) -> str:
    h = host.split("%")[0]
    if h in ("0.0.0.0", "::"):
        return "all networks"
    if h.startswith("127.") or h == "::1":
        return "this PC only"
    if h.lower().startswith("fe80:"):
        return "local link only"
    return "network of " + h


def port_name(port: int) -> str:
    if port in KNOWN:
        return KNOWN[port]
    if 49152 <= port <= 65535:
        return "dynamic port (often Windows RPC or an app)"
    return ""


def read_filter(value) -> tuple[int | None, str]:
    """'' -> no filter; '3389' -> that port; text -> part of the program or service name."""
    t = " ".join(str(value or "").split())
    if not t:
        return None, ""
    if len(t) > MAX_FILTER:
        fail(f"The search is too long; type at most {MAX_FILTER} characters.")
    if t.isdigit() or (t[:1] in "+-" and t[1:].isdigit()):
        return int(number(t, "Port to look for", integer=True, minimum=0, maximum=65535)), ""
    return None, t.lower()


def run(v: dict, netstat_text: str, tasklist_text: str) -> Result:
    show = v.get("show")
    if show not in SHOWS:
        fail("Choose what to show.")
    proto = v.get("protocol")
    if proto not in PROTOCOLS:
        fail("Choose TCP, UDP or both.")
    protos = ("TCP", "UDP") if proto == "TCP and UDP" else (proto,)
    port_wanted, text_wanted = read_filter(v.get("search"))
    socks = parse_netstat(netstat_text)
    if not socks and "proto" not in str(netstat_text).lower():
        fail("netstat gave no sockets. Run the app again; if it keeps happening, netstat may be blocked.")
    procs = parse_tasklist(tasklist_text)
    hide_local = bool(v.get("hide_local"))

    def program(pid: int) -> Proc:
        if pid == 0:
            return Proc(0, "System Idle Process")
        return procs.get(pid) or Proc(pid, "ended (the program closed)")

    picked = []
    seen = set()
    for s in socks:
        if s.proto not in protos or (show == SHOW_LISTEN and not s.listening):
            continue
        if hide_local and s.listening and reach(s.host) == "this PC only":
            continue
        pr = program(s.pid)
        if port_wanted is not None and port_wanted not in (s.port, s.remote_port):
            continue
        if text_wanted and text_wanted not in (pr.name + " " + " ".join(pr.services)).lower():
            continue
        key = (s.proto, s.host, s.port, s.remote_host, s.remote_port, s.pid)
        if key in seen:
            continue
        seen.add(key)
        picked.append((s, pr))
    listen = [(s, p) for s, p in picked if s.listening]
    conns = [(s, p) for s, p in picked if not s.listening]
    open_net = {(s.proto, s.port) for s, _ in listen if reach(s.host) != "this PC only"}
    sensitive = sorted({s.port for s, _ in listen if s.port in SENSITIVE and reach(s.host) == "all networks"})

    rows = []
    for s, pr in sorted(listen, key=lambda x: (x[0].proto, x[0].port, x[0].host)):
        rows.append([s.proto, s.port, "listening", s.host, reach(s.host), s.pid, pr.name, ", ".join(pr.services),
                     port_name(s.port)])
    for s, pr in sorted(conns, key=lambda x: (x[1].name.lower(), x[0].port)):
        rows.append([s.proto, s.port, s.state or "connected", f"{s.remote_host}:{s.remote_port}", "", s.pid,
                     pr.name, ", ".join(pr.services), port_name(s.remote_port or 0)])
    items = [
        ("Listening ports", f"{len({(s.proto, s.port) for s, _ in listen})}"),
        ("Open to other devices", f"{len(open_net)} (the firewall may still block them)"),
        ("Programs listening", f"{len({p.name.lower() for _, p in listen})}"),
    ]
    if show == SHOW_ALL:
        items.append(("Active connections", str(len(conns))))
    if sensitive:
        items.append(("Worth checking", ", ".join(f"{p} {KNOWN[p]}" for p in sensitive)))
    note = ("Nothing matches the search." if not rows else
            "Read only: nothing was changed. 'all networks' means other devices on your Wi-Fi or LAN can try to "
            "connect, unless the Windows Firewall blocks them. A program shown as 'ended' closed while the "
            "list was being read.")
    return Result(items=items, rows=rows, note=note,
                  columns=["Protocol", "Port", "State", "Address", "Reachable from", "PID", "Program",
                           "Windows services", "Usually"])
