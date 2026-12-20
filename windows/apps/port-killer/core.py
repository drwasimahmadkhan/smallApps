"""Port Killer core: find the program that holds a TCP or UDP port and stop it, so the port is free again.

Windows' own tools do the work:
  netstat -ano                  every socket with the process id (PID) that owns it
  tasklist /svc /fo csv /nh     the program name (and Windows services) of each PID
  taskkill /PID n [/F]          stop a process (/F = force, needed for console programs such as node)
netstat is read without relying on its words, so it works in any Windows language: a TCP socket is
"listening" when its remote end is port 0 (0.0.0.0:0 or [::]:0); every UDP socket is bound to its port.
Only programs that LISTEN on the port are stopped, never programs that merely talk to another computer
from a port with that number. Windows itself (System, svchost, lsass and other core processes) is never
stopped: those ports belong to Windows services, which are stopped with a service manager instead.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field

from smallapps_win.spec import Result, fail, number

FIND, STOP = "Find what uses the port", "Stop the program using it"
ACTIONS = [FIND, STOP]
PROTOCOLS = ["TCP", "UDP", "TCP and UDP"]
# Core Windows processes: stopping them crashes or logs off Windows, or stops many services at once.
PROTECTED = {"system", "system idle process", "idle", "registry", "smss.exe", "csrss.exe", "wininit.exe",
             "winlogon.exe", "services.exe", "lsass.exe", "lsaiso.exe", "svchost.exe", "fontdrvhost.exe",
             "dwm.exe", "memory compression", "secure system"}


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
    """'0.0.0.0:135' -> ('0.0.0.0', 135); '[::1]:80' -> ('::1', 80); '[fe80::1%12]:139' -> ('fe80::1%12', 139);
    '*:*' -> ('*', None)."""
    t = text.strip()
    host, sep, port = t.rpartition(":")
    if not sep:
        return t, None
    host = host[1:-1] if host.startswith("[") and host.endswith("]") else host
    return host, (int(port) if port.isdigit() else None)


def parse_netstat(text: str) -> list[Socket]:
    """Sockets from 'netstat -ano' (any Windows language: headings and state words are not used)."""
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
    """PID -> program from 'tasklist /svc /fo csv /nh' ("name","pid","services"). Windows writes "N/A" (in its
    own language) when a process runs no service; the word is taken from the System Idle Process (PID 0) or
    System (PID 4), which never run services, so it is recognised in any language."""
    rows = [r for r in csv.reader(io.StringIO(str(text or ""))) if len(r) >= 2 and r[1].strip().isdigit()]
    none = {"N/A"} | {r[2].strip() for r in rows if len(r) > 2 and r[1].strip() in ("0", "4")}
    procs: dict[int, Proc] = {}
    for row in rows:
        svc = row[2].strip() if len(row) > 2 else ""
        services = [] if svc in none else [s.strip() for s in svc.split(",") if s.strip()]
        pid = int(row[1])
        procs[pid] = Proc(pid, row[0].strip(), services)
    return procs


def read_port(value) -> int:
    t = str(value or "").strip()
    if not t:
        fail("Type the port number to free, for example 3000 or 8080.")
    m = re.fullmatch(r"(?:[a-zA-Z][a-zA-Z0-9+.-]*://)?[\w.\[\]:-]*:(\d+)/?\S*", t) if ":" in t else None
    t = m[1] if m else t          # 'localhost:3000' or 'http://localhost:5173/app' -> the port
    return int(number(t, "Port", integer=True, minimum=1, maximum=65535))


def protocols(value) -> tuple[str, ...]:
    if value not in PROTOCOLS:
        fail("Choose TCP, UDP or both.")
    return ("TCP", "UDP") if value == "TCP and UDP" else (value,)


def holders(sockets: list[Socket], port: int, protos: tuple[str, ...]) -> list[Socket]:
    """Sockets that listen on (TCP) or are bound to (UDP) the port, in the chosen protocols."""
    return [s for s in sockets if s.port == port and s.proto in protos and s.listening]


def where(host: str) -> str:
    h = host.split("%")[0]
    if h in ("0.0.0.0", "::", "*"):
        return "all networks"
    if h.startswith("127.") or h == "::1":
        return "this PC only"
    return h


def why_protected(proc: Proc | None, pid: int, own_pid: int) -> str:
    """'' when the process may be stopped, else the reason it is refused."""
    if pid in (0, 4):
        return "it is Windows itself (System)"
    if pid == own_pid:
        return "it is this app"
    if proc is None:
        return "the process has already ended"
    if proc.name.lower() in PROTECTED:
        svc = f" (Windows service{'s' if len(proc.services) > 1 else ''}: {', '.join(proc.services)})" \
            if proc.services else ""
        return f"{proc.name} is a core Windows process{svc}; stop the service instead"
    return ""


def kill_command(pid: int, force: bool) -> list[str]:
    return ["taskkill", "/PID", str(int(pid))] + (["/F"] if force else [])


@dataclass
class Plan:
    port: int
    protos: tuple[str, ...]
    found: list[Socket]
    procs: dict[int, Proc]
    stop: list[int]
    refused: dict[int, str]


def plan(v: dict, netstat_text: str, tasklist_text: str, own_pid: int) -> Plan:
    port = read_port(v.get("port"))
    protos = protocols(v.get("protocol"))
    found = holders(parse_netstat(netstat_text), port, protos)
    procs = parse_tasklist(tasklist_text)
    pids = sorted({s.pid for s in found})
    refused = {p: r for p in pids if (r := why_protected(procs.get(p), p, own_pid))}
    return Plan(port, protos, found, procs, [p for p in pids if p not in refused], refused)


def name_of(p: Plan, pid: int) -> str:
    proc = p.procs.get(pid)
    return f"{proc.name if proc else 'unknown program'} (PID {pid})"


def describe(p: Plan, force: bool) -> str:
    """The question the app asks before stopping anything."""
    what = " and ".join(p.protos)
    if not p.stop:
        return ""
    lines = [f"Stop {name_of(p, pid)}" for pid in p.stop]
    extra = " Unsaved work in it is lost." if force else " It is asked to close; console programs may ignore that."
    return f"{'; '.join(lines)}? It holds {what} port {p.port}.{extra}"


def rows(p: Plan) -> list[list]:
    out = []
    for s in sorted(p.found, key=lambda s: (s.proto, s.pid, s.host)):
        proc = p.procs.get(s.pid)
        status = "will be stopped" if s.pid in p.stop else f"not stopped: {p.refused.get(s.pid, '')}"
        out.append([s.proto, s.port, where(s.host), s.pid, proc.name if proc else "?",
                    ", ".join(proc.services) if proc else "", status])
    return out


COLUMNS = ["Protocol", "Port", "Listening on", "PID", "Program", "Windows services", "Stop?"]


def run(v: dict, tools) -> Result:
    """tools: object with netstat() -> text, tasklist() -> text, kill(args) -> (code, text), wait(seconds),
    own_pid. In the app these call Windows; in tests they are stand-ins."""
    action = v.get("action")
    if action not in ACTIONS:
        fail("Choose what to do.")
    force = bool(v.get("force"))
    p = plan(v, tools.netstat(), tools.tasklist(), tools.own_pid)
    what = " and ".join(p.protos)
    if not p.found:
        return Result(items=[("Port", f"{what} {p.port} is free"), ("Programs using it", "none"),
                             ("Stopped", "nothing")],
                      note="No program listens on this port, so it can be used now.")
    progs = ", ".join(name_of(p, pid) for pid in sorted({s.pid for s in p.found}))
    items = [("Port", f"{what} {p.port} is in use"), ("Used by", progs)]
    if action == FIND or v.get("dry_run"):
        cmds = [" ".join(kill_command(pid, force)) for pid in p.stop]
        items.append(("Would run", "; ".join(cmds) if cmds else "nothing (only Windows processes hold it)"))
        return Result(items=items, columns=COLUMNS, rows=rows(p),
                      note="Nothing was stopped. Choose 'Stop the program using it' to free the port.")
    if not p.stop:
        fail(f"Port {p.port} is held only by Windows ({'; '.join(f'{name_of(p, k)}: {r}' for k, r in p.refused.items())}). "
             "Nothing was stopped.")
    stopped, failed = [], []
    for pid in p.stop:
        code, out = tools.kill(kill_command(pid, force))
        if code == 0:
            stopped.append(name_of(p, pid))
        else:
            failed.append(f"{name_of(p, pid)}: {friendly_kill_error(code, out, force)}")
    tools.wait(1.0)
    still = holders(parse_netstat(tools.netstat()), p.port, p.protos)
    items += [("Stopped", ", ".join(stopped) or "nothing"),
              ("Port now", "free" if not still else
               f"still in use by PID {', '.join(str(s) for s in sorted({s.pid for s in still}))}")]
    if failed:
        items.append(("Could not stop", "; ".join(failed)))
    note = "" if not still else ("The port is still busy: the program may have restarted itself, or it is run by "
                                 "a Windows service. Check the table and try again.")
    return Result(items=items, columns=COLUMNS, rows=rows(p), note=note)


def friendly_kill_error(code: int, text: str, force: bool) -> str:
    low = str(text or "").lower()
    if "access is denied" in low or "zugriff verweigert" in low:
        return "access denied: run Port Killer as administrator to stop programs started by another user or as admin"
    if "forcefully" in low or (not force and code == 1):
        return "it only stops with Force; tick 'Force' and try again"
    if code == 128 or "not found" in low:
        return "it had already ended"
    msg = " ".join(str(text or "").split())[:160]
    return f"taskkill ended with code {code}" + (f" ({msg})" if msg else "")
