"""Ping and Port Checker core: is a computer answering, and which of its ports accept connections?

Ping uses the system's own ping command (Windows: ping -n COUNT -w MS), so no administrator rights are
needed; its output is read in any Windows language by looking for the "TTL=" that only real replies carry.
"Reply from ...: Destination host unreachable" comes from a router, not from the host, so it is not counted.

A port is checked by opening a TCP connection to it and closing it again at once (nothing is sent):
  open        the connection was accepted: a program is listening there;
  closed      the computer answered "no" at once: it is up, but nothing listens on that port;
  no answer   nothing came back within the time limit: a firewall is dropping it, or the host is off.
Windows prints replies faster than 1 ms as "time<1ms"; they are counted as 1 ms.
Only the hosts and ports typed in are checked; the default is this computer (127.0.0.1).
"""
from __future__ import annotations

import ipaddress
import re
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from smallapps_win.spec import Result, fail, number

MODES = ["Ping and ports", "Ping only", "Ports only"]
MAX_HOSTS = 20
MAX_PORTS = 200
MAX_CHECKS = 500
NAMED = {"ftp": 21, "ssh": 22, "telnet": 23, "smtp": 25, "dns": 53, "http": 80, "pop3": 110, "imap": 143,
         "https": 443, "smb": 445, "smtps": 465, "imaps": 993, "pop3s": 995, "sqlserver": 1433, "mssql": 1433,
         "mysql": 3306, "rdp": 3389, "postgres": 5432, "postgresql": 5432, "vnc": 5900, "redis": 6379,
         "http-alt": 8080, "mongodb": 27017}
_HOST = re.compile(r"(?!-)[A-Za-z0-9-]{1,63}(?<!-)(?:\.(?!-)[A-Za-z0-9-]{1,63}(?<!-))*\.?")


# ---------- reading what was typed ----------

def ports_list(text: str, label: str = "Ports") -> list[int]:
    """'80, 443, 8000-8010, rdp' -> [80, 443, 8000, ..., 8010, 3389] (in the order typed, no repeats)."""
    out: list[int] = []
    for part in re.split(r"[,\s;]+", str(text or "").strip()):
        if not part:
            continue
        low = part.lower()
        if low in NAMED:
            ps = [NAMED[low]]
        else:
            m = re.fullmatch(r"(\d+)\s*-\s*(\d+)", part)
            if m:
                a, b = int(m[1]), int(m[2])
                if a > b:
                    fail(f"The range {part} runs backwards; write the smaller port first, like 8000-8010.")
                if not (1 <= a and b <= 65535):
                    fail(f"Ports are numbers from 1 to 65535; {part} is outside that.")
                if b - a + 1 > MAX_PORTS:
                    fail(f"The range {part} has {b - a + 1:,} ports; check at most {MAX_PORTS} at a time.")
                ps = list(range(a, b + 1))
            else:
                if not re.fullmatch(r"\d+", part):
                    fail(f"\"{part}\" in {label} is not a port. Use numbers like 80, ranges like 8000-8010 or "
                         f"names like http, https, rdp.")
                ps = [int(number(part, label, integer=True, minimum=1, maximum=65535))]
        for p in ps:
            if p not in out:
                out.append(p)
    if len(out) > MAX_PORTS:
        fail(f"That is {len(out):,} ports; check at most {MAX_PORTS} at a time.")
    return out


@dataclass
class Target:
    host: str
    ports: list[int]


def targets(text: str, ports: list[int]) -> list[Target]:
    """Hosts one per line (or with commas). 'host:port' adds that port for that host only."""
    out: list[Target] = []
    for part in re.split(r"[\n,;]+", str(text or "")):
        t = part.strip()
        if not t:
            continue
        t = re.sub(r"^[a-z][a-z0-9+.-]*://", "", t, flags=re.IGNORECASE).split("/")[0]
        extra: list[int] = []
        m = re.fullmatch(r"\[([0-9A-Fa-f:.]+)\]:(\d+)|([^:\s]+):(\d+)", t)
        if m:
            t = m[1] or m[3]
            extra = ports_list(m[2] or m[4], f"the port after {t}")
        t = t.strip("[]")
        if t.startswith("-") or not (_is_ip(t) or _HOST.fullmatch(t)):
            fail(f"\"{part.strip()}\" is not a computer name or IP address. Use forms like 127.0.0.1, "
                 "192.168.1.1, myserver or example.com.")
        if len(t) > 253:
            fail("A host name is too long.")
        out.append(Target(t, extra + [p for p in ports if p not in extra]))
    if not out:
        fail("Type a computer name or IP address, like 127.0.0.1 or 192.168.1.1.")
    if len(out) > MAX_HOSTS:
        fail(f"Check at most {MAX_HOSTS} hosts at a time.")
    return out


def _is_ip(t: str) -> bool:
    try:
        ipaddress.ip_address(t.split("%")[0])
        return True
    except ValueError:
        return False


# ---------- ping ----------

def ping_command(host: str, count: int, timeout_s: float, windows: bool | None = None) -> list[str]:
    windows = sys.platform == "win32" if windows is None else windows
    if windows:
        return ["ping", "-n", str(count), "-w", str(int(timeout_s * 1000)), host]
    return ["ping", "-c", str(count), "-W", str(max(1, round(timeout_s))), host]


_TTL = re.compile(r"\bttl[=:]\s*\d+", re.IGNORECASE)
_TIME = re.compile(r"(?:time|zeit|temps|tiempo|tempo|tijd|czas|時間|время)?\s*[=<]\s*([\d.,]+)\s*ms", re.IGNORECASE)


def parse_ping(output: str, sent: int) -> dict:
    """Replies and times from ping's text. Only lines with TTL= are real replies from the host."""
    times = []
    got = 0
    for line in output.splitlines():
        if _TTL.search(line):
            got += 1
            m = _TIME.search(line)
            if m:
                times.append(float(m[1].replace(",", ".")))
    got = min(got, sent)
    return {"sent": sent, "received": got, "lost": sent - got,
            "min": min(times) if times else None, "avg": sum(times) / len(times) if times else None,
            "max": max(times) if times else None}


def ping(host: str, count: int, timeout_s: float, runner=subprocess.run) -> dict:
    cmd = ping_command(host, count, timeout_s)
    try:
        done = runner(cmd, capture_output=True, timeout=count * (timeout_s + 1) + 5,
                      creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError:
        return {"error": "the ping program was not found on this computer"}
    except subprocess.TimeoutExpired:
        return {"error": "ping did not finish in time"}
    except OSError as e:
        return {"error": f"ping could not run ({e.strerror or e})"}
    raw = done.stdout or b""
    text = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else raw
    if isinstance(raw, bytes) and "\ufffd" in text:
        text = raw.decode("cp437", errors="replace")   # the Windows console code page
    return parse_ping(text, count)


def _ms(x: float) -> str:
    return f"{x:.1f}".rstrip("0").rstrip(".") if x >= 1 else f"{x:.3g}"


def ping_text(r: dict) -> tuple[str, str]:
    if "error" in r:
        return "error", r["error"]
    if r["received"] == 0:
        return "no reply", f"0 of {r['sent']} replies (it may be off, or block ping)"
    t = f"{r['received']} of {r['sent']} replies"
    if r["avg"] is not None:
        t += f", {_ms(r['min'])}/{_ms(r['avg'])}/{_ms(r['max'])} ms (min/avg/max)"
    return ("replies" if r["lost"] == 0 else "some lost"), t


# ---------- ports ----------

def resolve(host: str, timeout_s: float) -> list[tuple]:
    """Addresses for host (IPv4 first). Raises OSError when the name is unknown."""
    ex = ThreadPoolExecutor(1)
    fut = ex.submit(socket.getaddrinfo, host, None, 0, socket.SOCK_STREAM)
    try:
        infos = fut.result(timeout=max(2.0, timeout_s * 2))
    except TimeoutError:
        raise OSError("the name lookup took too long")
    finally:
        ex.shutdown(wait=False)   # a stuck lookup must not hold the app
    seen, out = set(), []
    for fam, _, _, _, sa in sorted(infos, key=lambda i: i[0] != socket.AF_INET):
        if sa[0] not in seen:
            seen.add(sa[0])
            out.append((fam, sa))
    return out


# Windows retries a refused connection for about 2 seconds before reporting it, so a shorter
# limit would show every closed port as "no answer". Port checks on Windows wait at least this long.
WINDOWS_MIN_PORT_WAIT = 3.5


def port_wait(timeout_s: float, windows: bool | None = None) -> float:
    """Seconds to wait for one port: the user's limit, but never below Windows' refusal delay."""
    if windows is None:
        windows = sys.platform == "win32"
    return max(timeout_s, WINDOWS_MIN_PORT_WAIT) if windows else timeout_s


def check_port(addrs: list[tuple], port: int, timeout_s: float) -> tuple[str, float | None]:
    """'open' (with ms), 'closed' or 'no answer' for one port, trying each address of the host."""
    state, ms = "no answer", None
    for fam, sa in addrs:
        s = socket.socket(fam, socket.SOCK_STREAM)
        s.settimeout(timeout_s)
        t0 = time.perf_counter()
        try:
            s.connect((sa[0], port, *sa[2:]) if fam == socket.AF_INET6 else (sa[0], port))
            return "open", (time.perf_counter() - t0) * 1000
        except ConnectionRefusedError:
            state = "closed"
        except (socket.timeout, TimeoutError):
            pass
        except OSError:
            state = "closed" if state == "closed" else "no answer"
        finally:
            s.close()
    return state, ms


def run(v: dict, runner=subprocess.run) -> Result:
    mode = v.get("mode", MODES[0])
    if mode not in MODES:
        fail("Choose what to check.")
    timeout_s = number(v.get("timeout"), "Time limit (seconds)", minimum=0.1, maximum=10)
    count = int(number(v.get("count") or 2, "Pings per host", integer=True, minimum=1, maximum=10))
    ports = ports_list(v.get("ports")) if mode != MODES[1] else []
    tg = targets(v.get("hosts"), ports)
    if mode == MODES[1]:
        for t in tg:
            t.ports = []
    if mode != MODES[1] and not any(t.ports for t in tg):
        fail("Type the ports to check, like 80, 443 or 3389 (or choose 'Ping only').")
    checks = sum(len(t.ports) for t in tg)
    if checks > MAX_CHECKS:
        fail(f"That is {checks:,} port checks; keep it to {MAX_CHECKS} at a time.")

    port_s = port_wait(timeout_s)
    rows: list[list] = []
    resolved: dict[str, list] = {}
    for t in tg:
        try:
            resolved[t.host] = resolve(t.host, timeout_s)
        except OSError:
            resolved[t.host] = []
            rows.append([t.host, "name lookup", "unknown name", "this name could not be found (check the spelling "
                                                                 "or the network)"])
    jobs = []
    with ThreadPoolExecutor(max_workers=32) as ex:
        for t in tg:
            addrs = resolved[t.host]
            if not addrs:
                continue
            if mode != MODES[2]:
                jobs.append((t.host, "ping", ex.submit(ping, t.host, count, timeout_s, runner)))
            for p in t.ports:
                jobs.append((t.host, p, ex.submit(check_port, addrs, p, port_s)))
        for host, what, fut in jobs:
            if what == "ping":
                state, detail = ping_text(fut.result())
                rows.append([host, "ping", state, detail])
            else:
                state, ms = fut.result()
                svc = next((k for k, n in NAMED.items() if n == what), "")
                rows.append([host, f"port {what}" + (f" ({svc})" if svc else ""), state,
                             f"connected in {ms:.0f} ms" if ms is not None else
                             ("nothing listening" if state == "closed" else f"no reply within {port_s:g} s")])
    open_n = sum(1 for r in rows if r[2] == "open")
    items = [("Hosts checked", str(len(tg)))]
    if mode != MODES[1]:
        done = sum(1 for r in rows if r[1].startswith("port "))
        items += [("Open ports", f"{open_n} of {done}" + (f" ({checks - done} not checked: unknown name)"
                                                          if done < checks else "")),
                  ("Closed ports", str(sum(1 for r in rows if r[2] == "closed"))),
                  ("No answer", str(sum(1 for r in rows if r[2] == "no answer")))]
    if mode != MODES[2]:
        items.append(("Answered ping", f"{sum(1 for r in rows if r[1] == 'ping' and r[2] in ('replies', 'some lost'))} "
                                       f"of {len(tg)}"))
    for h, addrs in resolved.items():
        if addrs and not _is_ip(h):
            items.append((f"{h} is", ", ".join(sa[0] for _, sa in addrs[:3])))
    return Result(items=items, columns=["Host", "Check", "Result", "Details"], rows=rows,
                  note="Many computers and routers block ping while their ports still work, so 'no reply' to ping "
                       "does not always mean the computer is off. Check only computers you are allowed to test.")
