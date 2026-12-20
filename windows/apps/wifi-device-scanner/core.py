"""Wi-Fi Device Scanner core: find the devices on your own home or office network.

How a scan works (only private network addresses are ever scanned: 10.x, 172.16-31.x, 192.168.x):
  1. ipconfig /all          this PC's address, subnet mask and router (read by the values, not the words,
                            so it works in any Windows language)
  2. ping -n 1 -w MS IP     one ping to each address in the range; a real reply carries "TTL=" in every
                            language ("Destination host unreachable" comes from this PC and is not a reply)
  3. arp -a                 every device that answered at the network level, even phones that ignore
                            pings, with its hardware (MAC) address
  4. only if you tick it: each device's name, asked from the DNS server this PC uses (usually the router;
     if you set a public DNS such as 1.1.1.1, the question goes there, so it is off by default)
A MAC address whose first byte has the 0x02 bit set is "locally administered": phones and laptops use such
random private addresses for each Wi-Fi network, so the maker cannot be told from it.
An optional known-devices CSV (chosen by you) marks devices you have seen before and lets you name them;
new devices are added at the end of it, old rows are never changed.
"""
from __future__ import annotations

import csv
import io
import ipaddress
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from smallapps_win.files import csv_safe_cell
from smallapps_win.spec import Result, fail, number

MAX_HOSTS = 1024
MAX_FILE = 5 * 1024 * 1024
COLUMNS = ["MAC", "Name", "First seen", "Last IP"]
_IPV4 = r"(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3}"
_MAC = r"[0-9A-Fa-f]{2}(?:[-:][0-9A-Fa-f]{2}){5}"


@dataclass
class Adapter:
    name: str
    ip: str
    mask: str
    gateway: str
    mac: str


def is_mask(s: str) -> bool:
    try:
        n = int(ipaddress.IPv4Address(s))
    except ValueError:
        return False
    inv = (~n) & 0xFFFFFFFF
    return s.startswith("255.") and (inv & (inv + 1)) == 0


def parse_ipconfig(text: str) -> list[Adapter]:
    """IPv4 adapters from 'ipconfig /all' in any language: in each adapter block the address is the IPv4 value
    just before the subnet mask, and the router is the next IPv4 value after the mask in the same subnet."""
    blocks: list[tuple[str, list[str]]] = []
    for line in str(text or "").splitlines():
        if line.strip() and not line[:1].isspace():
            blocks.append((line.strip().rstrip(":").strip(), []))
        elif blocks:
            blocks[-1][1].append(line)
    out = []
    for name, lines in blocks:
        values, mac = [], ""
        for ln in lines:
            value = ln.split(" : ", 1)[1] if " : " in ln else ln
            m = re.search(rf"(?<![\d.]){_IPV4}(?![\d.])", value)
            if m:
                values.append(m[0])
            elif not mac and re.fullmatch(_MAC, value.strip()):
                mac = normal_mac(value.strip())
        for i, val in enumerate(values):
            if is_mask(val) and i > 0 and not is_mask(values[i - 1]):
                ip, mask = values[i - 1], val
                net = ipaddress.ip_network(f"{ip}/{mask}", strict=False)
                gw = next((x for x in values[i + 1:] if ipaddress.ip_address(x) in net and x != ip), "")
                out.append(Adapter(name, ip, mask, gw, mac))
                break
    return out


def normal_mac(s: str) -> str:
    return s.strip().upper().replace(":", "-")


def is_random_mac(mac: str) -> bool:
    """Locally administered (random / private) address: bit 0x02 of the first byte."""
    return bool(int(mac[:2], 16) & 0x02)


def is_scannable(ip: ipaddress.IPv4Address) -> bool:
    return ip.is_private and not (ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved
                                  or ip.is_unspecified) and not ipaddress.ip_network("100.64.0.0/10").supernet_of(
        ipaddress.ip_network(f"{ip}/32"))


def own_network(adapters: list[Adapter]) -> tuple[Adapter, ipaddress.IPv4Network, str]:
    """(adapter, network to scan, note) for the connected adapter (the first one with a router)."""
    usable = [a for a in adapters if not a.ip.startswith("169.254.") and is_scannable(ipaddress.ip_address(a.ip))]
    if not usable:
        fail("This PC has no private network address. Connect to Wi-Fi or a network cable, or type the range.")
    a = next((x for x in usable if x.gateway), usable[0])
    net = ipaddress.ip_network(f"{a.ip}/{a.mask}", strict=False)
    note = ""
    if net.num_addresses > MAX_HOSTS:
        net = ipaddress.ip_network(f"{a.ip}/24", strict=False)
        note = f"Your network is large; only the {net} part around this PC was scanned. Type a range to scan more."
    return a, net, note


def hosts(net: ipaddress.IPv4Network) -> list[ipaddress.IPv4Address]:
    return list(net.hosts()) if net.prefixlen < 31 else list(net)


def parse_range(text: str) -> list[str]:
    """'192.168.1.0/24', '192.168.1.1-254', '192.168.1.10-192.168.1.50' or one address -> addresses to scan."""
    t = "".join(str(text or "").split())
    if not t:
        fail("Type the range to scan, e.g. 192.168.1.0/24, or leave it empty to scan your own network.")
    try:
        if "/" in t:
            net = ipaddress.ip_network(t, strict=False)
            if net.version != 4:
                fail("Only IPv4 ranges can be scanned (like 192.168.1.0/24).")
            if net.num_addresses > MAX_HOSTS + 2:
                fail(f"That range has {net.num_addresses:,} addresses; scan at most {MAX_HOSTS} (a /22) at a time.")
            ips = hosts(net)
        elif "-" in t:
            a, b = t.split("-", 1)
            first = ipaddress.IPv4Address(a)
            last = ipaddress.IPv4Address(b) if "." in b else ipaddress.IPv4Address(
                a.rsplit(".", 1)[0] + "." + str(int(number(b, "End of the range", integer=True, minimum=0, maximum=255))))
            if last < first:
                fail("The range runs backwards; type the smaller address first.")
            count = int(last) - int(first) + 1
            if count > MAX_HOSTS:
                fail(f"That range has {count:,} addresses; scan at most {MAX_HOSTS} at a time.")
            ips = [ipaddress.IPv4Address(int(first) + i) for i in range(count)]
        else:
            ips = [ipaddress.IPv4Address(t)]
    except ValueError:
        fail(f"\"{text}\" is not a range. Type it like 192.168.1.0/24 or 192.168.1.1-254.")
    bad = [ip for ip in ips if not is_scannable(ip)]
    if bad:
        fail(f"{bad[0]} is not a private home or office address. This app scans only your own local network "
             "(10.x.x.x, 172.16-31.x.x or 192.168.x.x).")
    return [str(ip) for ip in ips]


def ping_command(ip: str, wait_ms: int) -> list[str]:
    ipaddress.IPv4Address(ip)
    return ["ping", "-n", "1", "-w", str(int(wait_ms)), ip]


def ping_ok(output: str) -> bool:
    return "TTL=" in str(output or "").upper()


def parse_arp(text: str) -> dict[str, tuple[str, str]]:
    """IP -> (MAC, type) from 'arp -a' in any language; broadcast and multicast entries are left out."""
    out = {}
    for line in str(text or "").splitlines():
        m = re.match(rf"\s*({_IPV4})\s+({_MAC})\s+(\S+)", line)
        if not m:
            continue
        ip, mac = m[1], normal_mac(m[2])
        addr = ipaddress.ip_address(ip)
        first = int(mac[:2], 16)
        if addr.is_multicast or first & 0x01 or mac == "00-00-00-00-00-00":   # FF-FF-.. and 01-00-5E-.. too
            continue
        out[ip] = (mac, m[3])
    return out


# ---------- known devices (a CSV the user chooses) ----------

def known_path(value) -> Path | None:
    t = str(value or "").strip().strip('"')
    if not t:
        return None
    p = Path(t)
    if p.suffix.lower() != ".csv":
        fail("The known-devices file must be a .csv file (type a new name, e.g. my-devices.csv, to start one).")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a file.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return p


def read_known(path: Path | None) -> dict[str, dict]:
    """MAC -> row from the known-devices CSV (empty if the file does not exist yet)."""
    if path is None or not path.exists():
        return {}
    try:
        if path.stat().st_size > MAX_FILE:
            fail(f"{path.name} is too large to be a device list.")
        raw = path.read_bytes()
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    text = raw.decode("utf-8-sig", errors="replace")
    rows = [r for r in csv.reader(io.StringIO(text)) if any(c.strip() for c in r)]
    if not rows:
        return {}
    head = [c.strip().lower() for c in rows[0]]
    if "mac" not in head:
        fail(f"{path.name} is not a device list: its first row should be {', '.join(COLUMNS)}.")
    out = {}
    for n, r in enumerate(rows[1:], 2):
        cell = dict(zip(head, (c.strip() for c in r)))
        mac = cell.get("mac", "")
        if not re.fullmatch(_MAC, mac):
            fail(f"Row {n} of {path.name}: \"{mac}\" is not a MAC address like A4-2B-B0-11-22-33.")
        name = cell.get("name", "")
        if name[:2] in ("'=", "'+", "'-", "'@"):      # the guard this app adds so Excel never runs a name
            name = name[1:]
        out[normal_mac(mac)] = {"name": name, "first": cell.get("first seen", ""),
                                "ip": cell.get("last ip", "")}
    return out


def add_known(path: Path, new: list[list[str]]) -> int:
    """Append new devices (MAC, name, first seen, IP) at the end; a new file gets a header. If the file cannot
    be read back afterwards, it is put back exactly as it was."""
    if not new:
        return 0
    existed = path.exists()
    size = path.stat().st_size if existed else 0
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    if not existed or size == 0:
        w.writerow(COLUMNS)
    for row in new:
        w.writerow([csv_safe_cell(c) for c in row])
    data = buf.getvalue()
    try:
        if existed and size and not path.read_bytes().endswith((b"\n", b"\r")):
            data = "\r\n" + data
        with open(path, "ab") as f:
            f.write(data.encode("utf-8-sig" if not existed or size == 0 else "utf-8"))
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except OSError as e:
        fail(f"Could not write to {path.name} ({e.strerror or e}).")
    try:
        back = read_known(path)
        if any(normal_mac(r[0]) not in back for r in new):
            raise ValueError("rows missing")
    except Exception:
        with open(path, "r+b") as f:
            f.truncate(size)
        if not existed:
            path.unlink(missing_ok=True)
        fail(f"{path.name} could not be updated cleanly, so it was left as it was.")
    return len(new)


# ---------- the scan result ----------

def run(v: dict, tools, now: datetime) -> Result:
    """tools: ipconfig() -> text, ping(ips, wait_ms) -> set of IPs that replied, arp() -> text,
    names(ips) -> {ip: host name}."""
    wait_ms = int(number(v.get("wait"), "Wait for each reply (ms)", integer=True, minimum=100, maximum=5000))
    known_file = known_path(v.get("known"))
    known = read_known(known_file)
    adapters = parse_ipconfig(tools.ipconfig())
    me = None
    note = ""
    typed = str(v.get("range") or "").strip()
    if typed:
        ips = parse_range(typed)
        me = next((a for a in adapters if a.ip in ips), None)
        where = typed
    else:
        me, net, note = own_network(adapters)
        ips, where = [str(h) for h in hosts(net)], str(net)
    replied = tools.ping(ips, wait_ms)
    arp = parse_arp(tools.arp())
    wanted = set(ips)
    found = {ip: arp.get(ip, ("", "")) for ip in wanted if ip in arp or ip in replied}
    if me and me.ip in wanted:
        found[me.ip] = (me.mac, "this PC")
    names = tools.names(sorted(found, key=ipaddress.ip_address)) if found and v.get("names") else {}
    rows, new = [], []
    gateway = me.gateway if me else ""
    for ip in sorted(found, key=ipaddress.ip_address):
        mac, _ = found[ip]
        rec = known.get(mac) if mac else None
        parts = []
        if me and ip == me.ip:
            parts.append("this PC")
        elif ip == gateway:
            parts.append("router")
        if rec:
            parts.append("known")
        elif known_file is not None and mac and not (me and ip == me.ip):
            parts.append("NEW")
        status = ", ".join(parts)
        name = names.get(ip, "")
        extra = "private random address (phone, tablet or laptop)" if mac and is_random_mac(mac) else ""
        rows.append([ip, mac or "?", (rec or {}).get("name") or name, status, "yes" if ip in replied else "no", extra])
        if known_file is not None and mac and not rec and not (me and ip == me.ip) and mac not in [n[0] for n in new]:
            new.append([mac, name, now.strftime("%Y-%m-%d %H:%M"), ip])
    added = 0
    if known_file is not None and v.get("remember"):
        added = add_known(known_file, new)
    items = [("Devices found", str(len(rows))), ("Network scanned", f"{where} ({len(ips)} addresses)"),
             ("Answered ping", str(sum(1 for r in rows if r[4] == "yes"))),
             ("Router", gateway or "not found")]
    if known_file is not None:
        items.insert(1, ("New devices", str(len(new))))
        if v.get("remember"):
            items.append(("Added to your list", f"{added} (name them in {known_file.name})"))
    note = " ".join(x for x in (note,
        "Phones that are asleep may not show; scan again in a minute. Devices are found by their answer on "
        "the local network; only the optional name lookup asks this PC's DNS server.") if x)
    if known_file is not None and new and not v.get("remember"):
        note += " Tick 'Add new devices to my list' to remember them."
    return Result(items=items, columns=["IP address", "MAC address", "Name", "Status", "Answers ping", "Note"],
                  rows=rows, note=note)
