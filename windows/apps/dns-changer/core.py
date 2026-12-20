"""DNS Changer core: see each network adapter's DNS servers and switch them to a well-known service, your own
servers, or back to automatic (from the router).

Windows PowerShell's own network commands do the work (the commands are built here from checked values only:
an adapter number and IP addresses, so nothing typed can run as a command):
  Get-NetAdapter, Get-DnsClientServerAddress        the list (and the registry's NameServer: set by you)
  Set-DnsClientServerAddress -InterfaceIndex N -ServerAddresses (...)     switch
  Set-DnsClientServerAddress -InterfaceIndex N -ResetServerAddresses      back to automatic
  Clear-DnsClientCache                              forget old answers so the change shows at once
Changing DNS needs administrator rights. The preset addresses are the public resolvers' published addresses
(as listed on each provider's own setup page); "Automatic" uses whatever your router or office network gives.
"""
from __future__ import annotations

import ipaddress
import json
import re
from dataclasses import dataclass, field

from smallapps_win.spec import Result, fail, number

SHOW, SWITCH = "Show adapters and DNS", "Switch DNS"
ACTIONS = [SHOW, SWITCH]
AUTO, CUSTOM = "Automatic (from the router)", "Custom (type below)"
PRESETS = {
    "Cloudflare": (["1.1.1.1", "1.0.0.1"], ["2606:4700:4700::1111", "2606:4700:4700::1001"]),
    "Cloudflare for Families (blocks malware and adult sites)": (
        ["1.1.1.3", "1.0.0.3"], ["2606:4700:4700::1113", "2606:4700:4700::1003"]),
    "Google Public DNS": (["8.8.8.8", "8.8.4.4"], ["2001:4860:4860::8888", "2001:4860:4860::8844"]),
    "Quad9 (blocks malware)": (["9.9.9.9", "149.112.112.112"], ["2620:fe::fe", "2620:fe::9"]),
    "OpenDNS": (["208.67.222.222", "208.67.220.220"], ["2620:119:35::35", "2620:119:53::53"]),
    "AdGuard DNS (blocks ads)": (["94.140.14.14", "94.140.15.15"], ["2a10:50c0::ad1:ff", "2a10:50c0::ad2:ff"]),
}
CHOICES = [AUTO] + list(PRESETS) + [CUSTOM]
MAX_SERVERS = 6


@dataclass
class Adapter:
    index: int
    name: str
    status: str
    description: str
    ipv4: list[str] = field(default_factory=list)
    ipv6: list[str] = field(default_factory=list)
    static: bool = False


def unwrap(x):
    """Windows PowerShell 5.1 sometimes writes an array as {"value": [...], "Count": n}; take the list out."""
    return x["value"] if isinstance(x, dict) and "value" in x and "Count" in x else x


def _list(value) -> list[str]:
    value = unwrap(value)
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value else []
    return [str(x) for x in value if x]


def parse_adapters(text: str) -> list[Adapter]:
    """Adapters from the PowerShell list (ConvertTo-Json: a lone object or an array)."""
    t = str(text or "").strip().lstrip("\ufeff")
    if not t:
        return []
    try:
        data = json.loads(t)
    except json.JSONDecodeError:
        fail("Windows gave an unreadable adapter list. Try again.")
    data = unwrap(data)
    data = [data] if isinstance(data, dict) else data if isinstance(data, list) else []
    out = []
    for d in data:
        if not isinstance(d, dict) or not isinstance(d.get("Index"), int) or not d.get("Name"):
            continue
        out.append(Adapter(d["Index"], str(d["Name"]), str(d.get("Status") or "?"), str(d.get("Description") or ""),
                           _list(d.get("IPv4")), [a for a in _list(d.get("IPv6")) if not a.lower().startswith("fec0:")],
                           bool(str(d.get("Static") or "").strip(" ,"))))
    # connected adapters first, then by name, so the numbers stay put between runs
    return sorted(out, key=lambda a: (a.status.lower() != "up", a.name.lower()))


def servers(text: str) -> tuple[list[str], list[str]]:
    """Typed servers ('1.1.1.1, 1.0.0.1 2606:4700:4700::1111') -> (IPv4 list, IPv6 list), checked."""
    parts = [p for p in re.split(r"[\s,;]+", str(text or "").strip()) if p]
    if not parts:
        fail("Type the DNS servers to use, e.g. 1.1.1.1, 1.0.0.1 (or choose a service from the list).")
    if len(parts) > MAX_SERVERS:
        fail(f"Type at most {MAX_SERVERS} DNS servers.")
    v4, v6 = [], []
    for p in parts:
        try:
            ip = ipaddress.ip_address(p)
        except ValueError:
            fail(f"\"{p}\" is not an IP address. DNS servers are typed as numbers like 1.1.1.1 or 2606:4700:4700::1111.")
        if ip.is_unspecified or ip.is_multicast or (ip.version == 4 and ip == ipaddress.ip_address("255.255.255.255")):
            fail(f"{p} cannot be a DNS server.")
        if ip.is_link_local:
            fail(f"{p} is a link-local address; type the server's normal address instead.")
        s = str(ip)
        if s in v4 or s in v6:
            fail(f"{s} is typed twice.")
        (v4 if ip.version == 4 else v6).append(s)
    return v4, v6


def target(v: dict) -> tuple[str, list[str], list[str]]:
    """(label, IPv4 servers, IPv6 servers); both lists empty means 'automatic'."""
    choice = v.get("preset")
    if choice not in CHOICES:
        fail("Choose which DNS to use.")
    if choice == AUTO:
        return AUTO, [], []
    if choice == CUSTOM:
        v4, v6 = servers(v.get("custom"))
        return "your servers", v4, v6
    v4, v6 = PRESETS[choice]
    return choice, list(v4), list(v6) if v.get("ipv6") else []


def pick(adapters: list[Adapter], typed) -> Adapter:
    t = " ".join(str(typed or "").split())
    if not adapters:
        fail("Windows lists no network adapters.")
    names = "; ".join(f"{i}. {a.name}" for i, a in enumerate(adapters, 1))
    if not t:
        fail(f"Type the adapter's number or name. Adapters: {names}.")
    if t.isdigit():
        return adapters[int(number(t, "Adapter number", integer=True, minimum=1, maximum=len(adapters))) - 1]
    exact = [a for a in adapters if a.name.lower() == t.lower()]
    if exact:
        return exact[0]
    fail(f"There is no adapter called \"{t}\". Adapters: {names}.")


def ps_quote(s: str) -> str:
    return "'" + str(s).replace("'", "''") + "'"


def set_script(index: int, v4: list[str], v6: list[str]) -> str:
    """The PowerShell to run. Only an integer and checked IP addresses go into it."""
    idx = int(index)
    for s in v4 + v6:
        ipaddress.ip_address(s)          # never anything but an address
    head = "$ErrorActionPreference = 'Stop'; "
    if not v4 and not v6:
        body = f"Set-DnsClientServerAddress -InterfaceIndex {idx} -ResetServerAddresses"
    else:
        body = (f"Set-DnsClientServerAddress -InterfaceIndex {idx} -ServerAddresses @("
                + ",".join(ps_quote(s) for s in v4 + v6) + ")")
    return head + body + "; Clear-DnsClientCache"


def friendly_error(text: str) -> str:
    low = str(text or "").lower()
    if "permissiondenied" in low or "access denied" in low or "access is denied" in low or "0x80041003" in low:
        return ("Windows refused: changing DNS needs administrator rights. Close the app, right-click it, choose "
                "'Run as administrator' and try again.")
    msg = " ".join(str(text or "").split())[:200]
    return f"Windows could not change the DNS. {msg}".strip()


def show_servers(a: Adapter) -> str:
    return ", ".join(a.ipv4) or "none"


COLUMNS = ["No.", "Adapter", "Status", "DNS (IPv4)", "DNS (IPv6)", "Set by", "Description"]


def table(adapters: list[Adapter]) -> list[list]:
    return [[i, a.name, a.status, show_servers(a), ", ".join(a.ipv6) or "none",
             "you (fixed)" if a.static else "automatic", a.description] for i, a in enumerate(adapters, 1)]


def describe(a: Adapter, label: str, v4: list[str], v6: list[str]) -> str:
    if not v4 and not v6:
        return f"Set the DNS of \"{a.name}\" back to automatic (from the router)?\n\nThis needs administrator rights."
    return (f"Set the DNS of \"{a.name}\" to {label}: {', '.join(v4 + v6)}?\n\n"
            "Websites may not open until you switch back if these servers cannot be reached. "
            "This needs administrator rights.")


def run(v: dict, tools) -> Result:
    """tools: adapters_json() -> text, powershell(script) -> (code, text)."""
    action = v.get("action")
    if action not in ACTIONS:
        fail("Choose what to do.")
    if action == SWITCH:
        label, v4, v6 = target(v)       # check what was typed before asking Windows anything
    adapters = parse_adapters(tools.adapters_json())
    if action == SHOW:
        if not adapters:
            fail("Windows lists no network adapters.")
        up = [a for a in adapters if a.status.lower() == "up"]
        items = [("Adapters", str(len(adapters))), ("Connected", ", ".join(a.name for a in up) or "none"),
                 ("DNS in use", "; ".join(f"{a.name}: {show_servers(a)}" for a in up) or "none")]
        return Result(items=items, columns=COLUMNS, rows=table(adapters),
                      note="'automatic' means the router or network gives the DNS servers. To switch, choose "
                           "'Switch DNS', the adapter's number or name and a DNS service.")
    a = pick(adapters, v.get("adapter"))
    script = set_script(a.index, v4, v6)
    before = show_servers(a)
    if v.get("dry_run"):
        return Result(items=[("Adapter", a.name), ("Now", before), ("Would use", ", ".join(v4 + v6) or AUTO),
                             ("Changed", "nothing (dry run)")],
                      text="PowerShell that would run:\n" + script)
    code, out = tools.powershell(script)
    if code != 0:
        fail(friendly_error(out))
    after = next((x for x in parse_adapters(tools.adapters_json()) if x.index == a.index), a)
    items = [("Adapter", a.name), ("Before", before), ("Now (IPv4)", show_servers(after)),
             ("Now (IPv6)", ", ".join(after.ipv6) or "none"), ("Using", label)]
    note = "Done; the DNS cache was cleared. "
    if v4 and not v6:
        how = "type its IPv6 servers too" if v.get("preset") == CUSTOM else "tick 'Also set IPv6 DNS'"
        note += f"IPv6 DNS was left as it was; if your network has IPv6, {how} so all lookups use it. "
    note += "Browsers keep their own cache for a minute; restart the browser if a site still shows the old answer."
    return Result(items=items, columns=COLUMNS, rows=table([after]), note=note)
