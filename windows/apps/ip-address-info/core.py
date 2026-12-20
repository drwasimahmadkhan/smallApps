"""IP Address Info core: this PC's local IP addresses (with subnet, router and DNS details) and, only when the
user asks, its public IP address from a service address the user types.

Local details come from one PowerShell script (Get-NetAdapter, Get-NetIPAddress, Get-NetRoute,
Get-DnsClientServerAddress) printed as JSON, so they are read the same in every Windows language. The subnet
maths uses Python's ipaddress module. The public-IP lookup sends one HTTP(S) request to the address the user
typed (nothing is contacted otherwise), reads at most 2 KB and needs a plain IP address back.
"""
from __future__ import annotations

import base64
import ipaddress
import json
import re
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from smallapps_win.spec import Result, fail, number

CONNECTED, ALL = "Connected adapters", "All adapters (also disconnected and virtual)"
SHOW = [CONNECTED, ALL]
MAX_REPLY = 2048

SCRIPT = r"""
$ErrorActionPreference = 'SilentlyContinue'
$a = @(Get-NetAdapter -IncludeHidden:$false | Select-Object @{n='Index';e={$_.ifIndex}}, Name, InterfaceDescription,
       @{n='Status';e={[string]$_.Status}}, MacAddress, LinkSpeed, @{n='Virtual';e={[bool]$_.Virtual}})
$ip = @(Get-NetIPAddress | Select-Object InterfaceIndex, InterfaceAlias, IPAddress, PrefixLength,
        @{n='Family';e={[string]$_.AddressFamily}}, @{n='Origin';e={[string]$_.PrefixOrigin}},
        @{n='Suffix';e={[string]$_.SuffixOrigin}})
$r = @(Get-NetRoute -DestinationPrefix '0.0.0.0/0','::/0' | Select-Object InterfaceIndex, NextHop, RouteMetric,
       @{n='IfMetric';e={$_.InterfaceMetric}})
$d = @(Get-DnsClientServerAddress | Select-Object InterfaceIndex, @{n='Family';e={[string]$_.AddressFamily}},
       ServerAddresses)
[ordered]@{ host = $env:COMPUTERNAME; adapters = $a; addresses = $ip; routes = $r; dns = $d } |
  ConvertTo-Json -Depth 4 -Compress
"""

FAMILY = {"2": "IPv4", "23": "IPv6", "ipv4": "IPv4", "ipv6": "IPv6"}
PREFIX_ORIGIN = {"0": "Other", "1": "Manual", "2": "WellKnown", "3": "Dhcp", "4": "RouterAdvertisement"}
SUFFIX_ORIGIN = {"0": "Other", "1": "Manual", "2": "WellKnown", "3": "Dhcp", "4": "Link", "5": "Random"}


def powershell_args(script: str) -> list[str]:
    prefix = "$ProgressPreference='SilentlyContinue';[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding $false;"
    enc = base64.b64encode((prefix + script).encode("utf-16-le")).decode("ascii")
    return ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", enc]


def as_list(x) -> list:
    if x is None:
        return []
    if isinstance(x, dict):
        return [x]
    return [i for i in x if isinstance(i, dict)] if isinstance(x, list) else []


def as_strings(x) -> list[str]:
    """ConvertTo-Json writes a one-item list as a plain string: always a list of strings."""
    if isinstance(x, str):
        return [x] if x.strip() else []
    return [i for i in x if isinstance(i, str) and i.strip()] if isinstance(x, list) else []


def to_int(x) -> int | None:
    if isinstance(x, bool) or x is None:
        return None
    if isinstance(x, int):
        return x
    s = str(x).strip()
    return int(s) if re.fullmatch(r"\d{1,10}", s) else None


def load(text: str) -> dict:
    t = (text or "").strip().lstrip("\ufeff")
    if not t:
        fail("Windows returned no network details. PowerShell may be blocked on this PC.")
    try:
        data = json.loads(t)
    except ValueError:
        fail("Windows returned network details this app could not read: " + " ".join(t.split())[:160])
    if not isinstance(data, dict):
        fail("Windows returned network details this app could not read.")
    return data


def kind(addr: str) -> str:
    """What sort of address this is, in plain words."""
    try:
        ip = ipaddress.ip_address(addr.split("%")[0])
    except ValueError:
        return "not an IP address"
    if ip.is_loopback:
        return "loopback (this PC only)"
    if ip.version == 4:
        if ip in ipaddress.ip_network("169.254.0.0/16"):
            return "automatic (APIPA): the router gave no address - check the cable or Wi-Fi, or restart the router"
        if ip in ipaddress.ip_network("100.64.0.0/10"):
            return "shared ISP address (carrier-grade NAT)"
        if ip.is_private:
            return "private (your home or office network)"
        return "public (reachable on the internet)"
    if ip.is_link_local:
        return "link-local (this network segment only)"
    if ip in ipaddress.ip_network("fc00::/7"):
        return "unique local (private)"
    if ip in ipaddress.ip_network("2000::/3"):
        return "global (public IPv6)"
    return "other"


def subnet(addr: str, prefix: int) -> dict:
    """Mask, network, broadcast and usable host range of an IPv4 address with its prefix length."""
    if not 0 <= prefix <= 32:
        fail(f"Windows reported an impossible prefix length /{prefix} for {addr}.")
    iface = ipaddress.ip_interface(f"{addr}/{prefix}")
    net = iface.network
    if prefix == 32:
        first = last = net.network_address
        hosts = 1
    elif prefix == 31:                               # point-to-point link: both addresses usable (RFC 3021)
        first, last, hosts = net.network_address, net.broadcast_address, 2
    else:
        first, last, hosts = net.network_address + 1, net.broadcast_address - 1, net.num_addresses - 2
    return {"mask": str(net.netmask), "network": f"{net.network_address}/{prefix}",
            "broadcast": str(net.broadcast_address), "range": f"{first} - {last}", "hosts": hosts}


def local_details(data: dict, v: dict) -> tuple[list[tuple[str, str]], list[list[str]], dict]:
    show = v.get("show") or CONNECTED
    if show not in SHOW:
        fail("Choose which adapters to show.")
    want_v6 = bool(v.get("ipv6"))
    adapters = {to_int(a.get("Index")): a for a in as_list(data.get("adapters")) if to_int(a.get("Index")) is not None}
    addrs = as_list(data.get("addresses"))
    routes = [r for r in as_list(data.get("routes")) if str(r.get("NextHop") or "") not in ("", "0.0.0.0", "::")]
    dns = as_list(data.get("dns"))
    if not adapters and not addrs:
        fail("Windows did not list any network adapters.")
    best = min(routes, key=lambda r: (":" in str(r.get("NextHop")), (to_int(r.get("RouteMetric")) or 0) +
                                      (to_int(r.get("IfMetric")) or 0)), default=None)
    main_if = to_int(best.get("InterfaceIndex")) if best else None
    rows: list[list[str]] = []
    mine: dict[str, str] = {}
    main_ip = ""
    order = sorted(adapters, key=lambda i: (i != main_if, str(adapters[i].get("Name") or "").lower()))
    for idx in order:
        a = adapters[idx]
        up = str(a.get("Status") or "").lower() == "up"
        if show == CONNECTED and not up:
            continue
        name = str(a.get("Name") or f"Adapter {idx}") + (" (main)" if idx == main_if else "")
        rows.append([name, "Status", str(a.get("Status") or "unknown")])
        rows.append([name, "Device", str(a.get("InterfaceDescription") or "—")])
        if a.get("MacAddress"):
            rows.append([name, "MAC (hardware) address", str(a["MacAddress"])])
        if up and a.get("LinkSpeed"):
            rows.append([name, "Link speed", str(a["LinkSpeed"])])
        for ad in addrs:
            if to_int(ad.get("InterfaceIndex")) != idx:
                continue
            ip = str(ad.get("IPAddress") or "").split("%")[0]
            try:
                ipaddress.ip_address(ip)
            except ValueError:
                continue                               # not an address Windows could mean: leave it out
            fam = FAMILY.get(str(ad.get("Family") or "").strip().lower(), "IPv6" if ":" in ip else "IPv4")
            origin = PREFIX_ORIGIN.get(str(ad.get("Origin")), str(ad.get("Origin") or ""))
            how = {"Dhcp": "given by the router (DHCP)", "Manual": "set by hand (static)",
                   "RouterAdvertisement": "from the router (IPv6 auto-config)"}.get(origin, "")
            if fam == "IPv4":
                mine[ip] = name
                prefix = to_int(ad.get("PrefixLength"))
                rows.append([name, "IPv4 address", f"{ip} - {kind(ip)}" + (f", {how}" if how else "")])
                if prefix is not None and 0 <= prefix <= 32:
                    s = subnet(ip, prefix)
                    rows += [[name, "Subnet mask", f"{s['mask']} (/{prefix})"], [name, "Network", s["network"]],
                             [name, "Usable addresses", f"{s['range']} ({s['hosts']:,} devices)"]]
                if idx == main_if and not main_ip:
                    main_ip = ip
            elif want_v6:
                mine[ip] = name
                temp = SUFFIX_ORIGIN.get(str(ad.get("Suffix")), str(ad.get("Suffix") or "")) == "Random"
                rows.append([name, "IPv6 address", f"{ip} - {kind(ip)}" + (", temporary (privacy)" if temp else "")])
        gws = [str(r.get("NextHop")) for r in routes if to_int(r.get("InterfaceIndex")) == idx
               and (want_v6 or ":" not in str(r.get("NextHop")))]
        if gws:
            rows.append([name, "Router (default gateway)", ", ".join(dict.fromkeys(gws))])
        servers = [s for d in dns if to_int(d.get("InterfaceIndex")) == idx
                   and (want_v6 or FAMILY.get(str(d.get("Family") or "").lower()) != "IPv6")
                   for s in as_strings(d.get("ServerAddresses"))]
        if servers:
            rows.append([name, "DNS servers", ", ".join(dict.fromkeys(servers))])
    gw = str(best.get("NextHop")) if best else ""
    items = [("Computer name", str(data.get("host") or "—")),
             ("Local IP address", main_ip or "none (not connected)"),
             ("Router", gw or "none")]
    if not rows:
        fail("No adapter is connected. Choose 'All adapters' to see the disconnected ones.")
    return items, rows, mine


def check_service(url: str) -> str:
    u = " ".join(str(url or "").split())
    if not u:
        fail("Type the address of a public-IP service, for example https://api.ipify.org")
    if len(u) > 300 or " " in u:
        fail("The service address is not a valid web address.")
    parts = urlsplit(u)
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        fail("The service address must start with https:// (or http://) and name a server, like https://api.ipify.org")
    return u


def read_ip(body: str) -> str:
    """A plain-text IP ('203.0.113.7\\n') or JSON {"ip": "..."} from a public-IP service."""
    t = (body or "").strip()
    if t.startswith("{"):
        try:
            t = str(json.loads(t).get("ip") or "")
        except (ValueError, AttributeError):
            t = ""
    try:
        return str(ipaddress.ip_address(t.strip()))
    except ValueError:
        fail("The service did not answer with an IP address. Check the address (it should return just the IP, "
             "like https://api.ipify.org does).")


def fetch_public_ip(url: str, timeout: float, opener=urllib.request.urlopen) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "smallApps-IP-Address-Info", "Accept": "text/plain"})
    try:
        with opener(req, timeout=timeout) as resp:
            body = resp.read(MAX_REPLY + 1)
    except urllib.error.HTTPError as e:
        fail(f"The service answered with an error (HTTP {e.code}).")
    except (urllib.error.URLError, OSError, ValueError) as e:
        reason = getattr(e, "reason", e)
        fail(f"Could not reach the service within {timeout:g} seconds ({reason}). Check the internet connection "
             "and the address.")
    if len(body) > MAX_REPLY:
        fail("The service sent a whole page, not just an IP address. Use an address that returns only the IP.")
    return read_ip(body.decode("utf-8", errors="replace"))


def options(v: dict) -> tuple[bool, str, float]:
    public = bool(v.get("public"))
    timeout = number(str(v.get("timeout") or "").strip() or "5", "Time limit", minimum=1, maximum=30)
    url = check_service(v.get("service")) if public else ""
    return public, url, timeout


def run(v: dict, runner, fetch=fetch_public_ip) -> Result:
    public, url, timeout = options(v)          # refuse bad options before anything runs or is sent
    code, out, err = runner(powershell_args(SCRIPT))
    if code != 0 and not (out or "").strip():
        fail("PowerShell could not read the network settings. " + " ".join(str(err or "").split())[:200])
    items, rows, mine = local_details(load(out), v)
    note = "Private addresses (192.168.x.x, 10.x.x.x, 172.16-31.x.x) work only inside your own network."
    if public:
        pub = fetch(url, timeout)
        items.append(("Public IP address", f"{pub} - {kind(pub)}"))
        host = urlsplit(url).hostname
        if pub in mine:
            note += " The public address is on this PC itself, so it is directly on the internet."
        else:
            note += (" Websites see the public address; your router shares it with every device at home"
                     " (NAT). If your router's WAN address differs from it, your ISP shares one address among "
                     "many customers (carrier-grade NAT) and port forwarding will not work.")
        note += f" Asked {host}."
    else:
        items.append(("Public IP address", "not checked (tick the option and type a service address)"))
    return Result(items=items, columns=["Adapter", "Detail", "Value"], rows=rows, note=note)
