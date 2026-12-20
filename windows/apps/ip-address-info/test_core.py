import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

SAMPLE = {
    "host": "AYESHA-PC",
    "adapters": [
        {"Index": 7, "Name": "Ethernet", "InterfaceDescription": "Realtek PCIe GbE Family Controller",
         "Status": "Disconnected", "MacAddress": "00-E0-4C-68-01-02", "LinkSpeed": "0 bps"},
        {"Index": 12, "Name": "Wi-Fi", "InterfaceDescription": "Intel(R) Wi-Fi 6 AX201 160MHz", "Status": "Up",
         "MacAddress": "A4-C3-F0-11-22-33", "LinkSpeed": "866.7 Mbps"},
    ],
    "addresses": [
        {"InterfaceIndex": 12, "IPAddress": "192.168.1.105", "PrefixLength": 24, "Family": "IPv4", "Origin": "Dhcp"},
        {"InterfaceIndex": 12, "IPAddress": "fe80::1c2b:3d4e:5f60:7182%12", "PrefixLength": 64, "Family": "IPv6",
         "Origin": "WellKnown", "Suffix": "Link"},
        {"InterfaceIndex": 12, "IPAddress": "2400:adc1:178:4f00:9d2a:11:22:33", "PrefixLength": 128,
         "Family": "23", "Origin": "4", "Suffix": "5"},                      # codes as numbers
        {"InterfaceIndex": 7, "IPAddress": "169.254.12.34", "PrefixLength": 16, "Family": "2", "Origin": "2"},
        {"InterfaceIndex": 1, "IPAddress": "127.0.0.1", "PrefixLength": 8, "Family": "IPv4", "Origin": "WellKnown"},
    ],
    "routes": [
        {"InterfaceIndex": 12, "NextHop": "192.168.1.1", "RouteMetric": 0, "IfMetric": 45},
        {"InterfaceIndex": 12, "NextHop": "fe80::1", "RouteMetric": 256, "IfMetric": 45},
    ],
    "dns": [
        {"InterfaceIndex": 12, "Family": "IPv4", "ServerAddresses": ["192.168.1.1", "8.8.8.8"]},
        {"InterfaceIndex": 12, "Family": "IPv6", "ServerAddresses": ["fe80::1"]},
        {"InterfaceIndex": 7, "Family": "IPv4", "ServerAddresses": []},
    ],
}


def fake(text, code=0):
    calls = []

    def runner(args):
        calls.append(args)
        return code, text, ""
    runner.calls = calls
    return runner


def table(res):
    return {(r[0], r[1]): r[2] for r in res.rows}


def test_wifi_laptop_local_details_by_hand():
    res = core.run({"show": core.CONNECTED}, fake(json.dumps(SAMPLE)))
    items = dict(res.items)
    assert items["Computer name"] == "AYESHA-PC"
    assert items["Local IP address"] == "192.168.1.105"
    assert items["Router"] == "192.168.1.1"
    assert items["Public IP address"].startswith("not checked")
    t = table(res)
    w = "Wi-Fi (main)"
    assert t[(w, "IPv4 address")] == "192.168.1.105 - private (your home or office network), given by the router (DHCP)"
    assert t[(w, "Subnet mask")] == "255.255.255.0 (/24)"
    assert t[(w, "Network")] == "192.168.1.0/24"
    assert t[(w, "Usable addresses")] == "192.168.1.1 - 192.168.1.254 (254 devices)"
    assert t[(w, "DNS servers")] == "192.168.1.1, 8.8.8.8"
    assert t[(w, "Router (default gateway)")] == "192.168.1.1"            # IPv6 router hidden without IPv6
    assert not any(k[0] == "Ethernet" for k in t)                        # disconnected adapter hidden
    assert not any("IPv6" in k[1] for k in t)


def test_all_adapters_ipv6_and_apipa():
    res = core.run({"show": core.ALL, "ipv6": True}, fake(json.dumps(SAMPLE)))
    t = table(res)
    assert t[("Ethernet", "Status")] == "Disconnected"
    assert t[("Ethernet", "IPv4 address")].startswith("169.254.12.34 - automatic (APIPA)")
    assert t[("Ethernet", "Usable addresses")] == "169.254.0.1 - 169.254.255.254 (65,534 devices)"
    assert ("Ethernet", "Link speed") not in t
    v6 = [r[2] for r in res.rows if r[1] == "IPv6 address"]
    assert v6 == ["fe80::1c2b:3d4e:5f60:7182 - link-local (this network segment only)",
                  "2400:adc1:178:4f00:9d2a:11:22:33 - global (public IPv6), temporary (privacy)"]
    assert t[("Wi-Fi (main)", "Router (default gateway)")] == "192.168.1.1, fe80::1"
    assert res.rows[0][0] == "Wi-Fi (main)"                              # the main adapter comes first


def test_subnet_maths_and_address_kinds():
    s = core.subnet("172.16.5.4", 20)
    assert (s["mask"], s["network"], s["range"], s["hosts"]) == \
        ("255.255.240.0", "172.16.0.0/20", "172.16.0.1 - 172.16.15.254", 4094)
    assert core.subnet("10.0.0.5", 30)["range"] == "10.0.0.5 - 10.0.0.6"
    assert core.subnet("10.0.0.4", 31)["hosts"] == 2 and core.subnet("10.0.0.4", 32)["hosts"] == 1
    assert core.kind("100.72.3.4") == "shared ISP address (carrier-grade NAT)"
    assert core.kind("39.32.10.5") == "public (reachable on the internet)"
    assert core.kind("fd12:3456::1") == "unique local (private)"
    assert core.kind("banana") == "not an IP address"


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = {"/plain": b"39.32.10.5\n", "/json": b'{"ip":"39.32.10.5"}', "/page": b"<html>" + b"x" * 5000,
                "/word": b"hello"}.get(self.path)
        if body is None:
            self.send_response(500)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def server():
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def test_public_ip_from_a_local_test_server(server):
    res = core.run({"public": True, "service": server + "/plain", "timeout": "3"}, fake(json.dumps(SAMPLE)))
    assert dict(res.items)["Public IP address"] == "39.32.10.5 - public (reachable on the internet)"
    assert "Asked 127.0.0.1." in res.note and "carrier-grade NAT" in res.note
    assert core.fetch_public_ip(server + "/json", 3) == "39.32.10.5"
    with pytest.raises(InputError, match="whole page"):
        core.fetch_public_ip(server + "/page", 3)
    with pytest.raises(InputError, match="did not answer with an IP"):
        core.fetch_public_ip(server + "/word", 3)
    with pytest.raises(InputError, match="HTTP 500"):
        core.fetch_public_ip(server + "/missing", 3)


def test_bad_options_are_refused_before_anything_runs():
    r = fake(json.dumps(SAMPLE))
    with pytest.raises(InputError, match="Type the address"):
        core.run({"public": True, "service": "  "}, r)
    with pytest.raises(InputError, match="must start with https"):
        core.run({"public": True, "service": "file:///C:/Windows/win.ini"}, r)
    with pytest.raises(InputError, match="at most 30"):
        core.run({"timeout": "999"}, r)
    with pytest.raises(InputError, match="valid number"):
        core.run({"timeout": "soon"}, r)
    assert r.calls == []
    with pytest.raises(InputError, match="could not read"):
        core.run({}, fake("<Objs Version=1.1>"))
    with pytest.raises(InputError, match="No adapter is connected"):
        down = dict(SAMPLE, adapters=[SAMPLE["adapters"][0]])
        core.run({}, fake(json.dumps(down)))
