import json
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

ADAPTERS = json.dumps([
    {"Name": "Ethernet", "Index": 7, "Status": "Disconnected", "Description": "Realtek PCIe GbE",
     "IPv4": [], "IPv6": [], "Static": ""},
    {"Name": "Wi-Fi", "Index": 12, "Status": "Up", "Description": "Intel(R) Wi-Fi 6 AX201",
     "IPv4": ["192.168.1.1"], "IPv6": ["fec0:0:0:ffff::1", "fec0:0:0:ffff::2"], "Static": ""},
    {"Name": "vEthernet (WSL)", "Index": 30, "Status": "Up", "Description": "Hyper-V Virtual Ethernet",
     "IPv4": "172.20.0.1", "IPv6": None, "Static": "172.20.0.1"},
])


class FakeWindows:
    def __init__(self, code=0, err=""):
        self.data = json.loads(ADAPTERS)
        self.scripts = []
        self.code, self.err = code, err

    def adapters_json(self):
        return json.dumps(self.data)

    def powershell(self, script):
        self.scripts.append(script)
        if self.code:
            return self.code, self.err
        for a in self.data:
            if f"-InterfaceIndex {a['Index']} " in script:
                if "-ResetServerAddresses" in script:
                    a["IPv4"], a["Static"] = ["192.168.1.1"], ""
                else:
                    ips = script.split("@(")[1].split(")")[0].replace("'", "").split(",")
                    a["IPv4"] = [i for i in ips if ":" not in i]
                    a["IPv6"] = [i for i in ips if ":" in i]
                    a["Static"] = ",".join(a["IPv4"])
        return 0, ""


def test_adapters_are_read_and_connected_ones_listed_first():
    ads = core.parse_adapters(ADAPTERS)
    assert [a.name for a in ads] == ["vEthernet (WSL)", "Wi-Fi", "Ethernet"]
    assert ads[0].ipv4 == ["172.20.0.1"] and ads[0].static is True     # lone string from PowerShell
    assert ads[1].ipv6 == []          # the old fec0 site-local placeholders Windows shows are hidden
    wrapped = json.dumps({"value": [{"Name": "Wi-Fi", "Index": 12, "Status": "Up",
                                     "IPv4": {"value": ["1.1.1.1"], "Count": 1}}], "Count": 1})
    assert [(a.name, a.ipv4) for a in core.parse_adapters(wrapped)] == [("Wi-Fi", ["1.1.1.1"])]
    res = core.run({"action": core.SHOW}, FakeWindows())
    assert dict(res.items)["DNS in use"] == "vEthernet (WSL): 172.20.0.1; Wi-Fi: 192.168.1.1"
    assert res.rows[1][5] == "automatic" and res.rows[0][5] == "you (fixed)"


def test_switch_to_cloudflare_with_ipv6_builds_safe_script_and_reads_back():
    win = FakeWindows()
    res = core.run({"action": core.SWITCH, "adapter": "wi-fi", "preset": "Cloudflare", "ipv6": True}, win)
    assert win.scripts == ["$ErrorActionPreference = 'Stop'; Set-DnsClientServerAddress -InterfaceIndex 12 "
                           "-ServerAddresses @('1.1.1.1','1.0.0.1','2606:4700:4700::1111','2606:4700:4700::1001'); "
                           "Clear-DnsClientCache"]
    items = dict(res.items)
    assert items["Before"] == "192.168.1.1"
    assert items["Now (IPv4)"] == "1.1.1.1, 1.0.0.1"
    assert items["Now (IPv6)"] == "2606:4700:4700::1111, 2606:4700:4700::1001"


def test_custom_servers_automatic_and_dry_run():
    win = FakeWindows()
    res = core.run({"action": core.SWITCH, "adapter": "1", "preset": core.CUSTOM, "custom": "192.168.1.2;  8.8.8.8"}, win)
    assert dict(res.items)["Now (IPv4)"] == "192.168.1.2, 8.8.8.8"
    assert "type its IPv6 servers too" in res.note
    core.run({"action": core.SWITCH, "adapter": "vEthernet (WSL)", "preset": core.AUTO}, win)
    assert win.scripts[-1].endswith("Set-DnsClientServerAddress -InterfaceIndex 30 -ResetServerAddresses; "
                                    "Clear-DnsClientCache")
    dry = FakeWindows()
    res = core.run({"action": core.SWITCH, "adapter": "Wi-Fi", "preset": "Quad9 (blocks malware)", "ipv6": False,
                    "dry_run": True}, dry)
    assert dry.scripts == [] and dict(res.items)["Would use"] == "9.9.9.9, 149.112.112.112"


@pytest.mark.parametrize("bad", ["1.1.1", "1.1.1.1; rm -rf", "0.0.0.0", "224.0.0.1", "fe80::1", "1.1.1.1 1.1.1.1",
                                 "1.1.1.1,2.2.2.2,3.3.3.3,4.4.4.4,5.5.5.5,6.6.6.6,7.7.7.7", "", "8.8.8.8'); Stop-Computer"])
def test_bad_servers_are_refused(bad):
    with pytest.raises(InputError):
        core.servers(bad)


def test_bad_adapter_and_admin_error_are_explained():
    with pytest.raises(InputError, match="no adapter called"):
        core.run({"action": core.SWITCH, "adapter": "Wi", "preset": "Cloudflare"}, FakeWindows())
    with pytest.raises(InputError):
        core.run({"action": core.SWITCH, "adapter": "4", "preset": "Cloudflare"}, FakeWindows())
    denied = FakeWindows(code=1, err="Set-DnsClientServerAddress : Access denied\n + CategoryInfo : PermissionDenied: "
                                     "(MSFT_DNSClientServerAddress...) [Set-DnsClientServerAddress], CimException")
    with pytest.raises(InputError, match="administrator"):
        core.run({"action": core.SWITCH, "adapter": "Wi-Fi", "preset": "Cloudflare"}, denied)
    assert core.ps_quote("it's") == "'it''s'"
