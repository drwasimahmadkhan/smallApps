from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
NOW = datetime(2026, 12, 17, 20, 15)

IPCONFIG = """
Windows IP Configuration

   Host Name . . . . . . . . . . . . : DESKTOP-PK

Ethernet adapter Ethernet:

   Media State . . . . . . . . . . . : Media disconnected
   Physical Address. . . . . . . . . : 3C-52-82-11-22-33

Wireless LAN adapter Wi-Fi:

   Connection-specific DNS Suffix  . : ptcl.net
   Physical Address. . . . . . . . . : 70-1A-B8-44-55-66
   IPv4 Address. . . . . . . . . . . : 192.168.1.5(Preferred)
   Subnet Mask . . . . . . . . . . . : 255.255.255.0
   Lease Obtained. . . . . . . . . . : Thursday, 17 December 2026 9:00:01 AM
   Default Gateway . . . . . . . . . : fe80::1%12
                                       192.168.1.1
   DHCP Server . . . . . . . . . . . : 192.168.1.1
   DNS Servers . . . . . . . . . . . : 192.168.1.1
"""
# German Windows: other words, same values
GERMAN = """
Drahtlos-LAN-Adapter WLAN:

   Physische Adresse . . . . . . . . : 70-1A-B8-44-55-66
   IPv4-Adresse  . . . . . . . . . . : 10.0.0.23(Bevorzugt)
   Subnetzmaske  . . . . . . . . . . : 255.255.252.0
   Standardgateway . . . . . . . . . : 10.0.0.1
"""
ARP = """
Interface: 192.168.1.5 --- 0xc
  Internet Address      Physical Address      Type
  192.168.1.1           a4-2b-b0-11-22-33     dynamic
  192.168.1.20          da-a1-19-77-88-99     dynamic
  192.168.1.33          00-1e-c2-aa-bb-cc     dynamic
  192.168.1.255         ff-ff-ff-ff-ff-ff     static
  224.0.0.22            01-00-5e-00-00-16     static
  239.255.255.250       01-00-5e-7f-ff-fa     statisch
"""


class FakeNet:
    def __init__(self, ipconfig=IPCONFIG, arp=ARP, replied=("192.168.1.1", "192.168.1.33")):
        self.text, self.arp_text, self.replied = ipconfig, arp, set(replied)
        self.pinged = []

    def ipconfig(self):
        return self.text

    def ping(self, ips, wait_ms):
        self.pinged = list(ips)
        return {ip for ip in ips if ip in self.replied}

    def arp(self):
        return self.arp_text

    def names(self, ips):
        return {"192.168.1.1": "router.ptcl.net", "192.168.1.33": "=HYPERLINK(evil)"}


def test_ipconfig_read_by_values_in_any_language():
    a = core.parse_ipconfig(IPCONFIG)
    assert [(x.name, x.ip, x.mask, x.gateway, x.mac) for x in a] == [
        ("Wireless LAN adapter Wi-Fi", "192.168.1.5", "255.255.255.0", "192.168.1.1", "70-1A-B8-44-55-66")]
    de = core.parse_ipconfig(GERMAN)
    assert (de[0].ip, de[0].mask, de[0].gateway) == ("10.0.0.23", "255.255.252.0", "10.0.0.1")
    assert core.is_mask("255.255.252.0") and not core.is_mask("255.0.255.0")


def test_arp_ping_and_random_mac_rules():
    arp = core.parse_arp(ARP)
    assert sorted(arp) == ["192.168.1.1", "192.168.1.20", "192.168.1.33"]     # broadcast and multicast dropped
    assert arp["192.168.1.20"] == ("DA-A1-19-77-88-99", "dynamic")
    assert core.is_random_mac("DA-A1-19-77-88-99")        # 0xDA has the 0x02 bit: private address
    assert not core.is_random_mac("A4-2B-B0-11-22-33")
    assert core.ping_ok("Antwort von 192.168.1.1: Bytes=32 Zeit=3ms TTL=64")
    assert not core.ping_ok("Reply from 192.168.1.5: Destination host unreachable.")
    assert core.ping_command("192.168.1.9", 700) == ["ping", "-n", "1", "-w", "700", "192.168.1.9"]


def test_scan_own_network_finds_devices_that_ignore_ping():
    net = FakeNet()
    res = core.run({"wait": "700", "range": "", "names": True}, net, NOW)
    assert len(net.pinged) == 254 and net.pinged[0] == "192.168.1.1" and net.pinged[-1] == "192.168.1.254"
    items = dict(res.items)
    assert items["Devices found"] == "4"          # router, phone (no ping reply), printer, this PC
    assert items["Network scanned"] == "192.168.1.0/24 (254 addresses)"
    assert items["Answered ping"] == "2"
    assert items["Router"] == "192.168.1.1"
    rows = {r[0]: r for r in res.rows}
    assert rows["192.168.1.1"][2:5] == ["router.ptcl.net", "router", "yes"]
    assert rows["192.168.1.20"][4:] == ["no", "private random address (phone, tablet or laptop)"]
    assert rows["192.168.1.5"][3] == "this PC"


def test_known_devices_list_marks_new_ones_and_only_appends(tmp_path):
    book = tmp_path / "my devices.csv"
    book.write_text("MAC,Name,First seen,Last IP\r\nA4-2B-B0-11-22-33,PTCL router,2026-12-01 10:00,192.168.1.1\r\n",
                    encoding="utf-8")
    before = book.read_bytes()
    res = core.run({"wait": "700", "range": "", "known": str(book), "remember": True, "names": True}, FakeNet(), NOW)
    rows = {r[0]: r for r in res.rows}
    assert rows["192.168.1.1"][2:4] == ["PTCL router", "router, known"]
    assert rows["192.168.1.20"][3] == "NEW" and rows["192.168.1.33"][3] == "NEW"
    assert dict(res.items)["New devices"] == "2"
    after = book.read_bytes()
    assert after.startswith(before)                  # old rows untouched
    added = after[len(before):].decode("utf-8")
    assert added == ("DA-A1-19-77-88-99,,2026-12-17 20:15,192.168.1.20\r\n"
                     "00-1E-C2-AA-BB-CC,'=HYPERLINK(evil),2026-12-17 20:15,192.168.1.33\r\n")
    again = core.run({"wait": "700", "range": "", "known": str(book)}, FakeNet(), NOW)
    assert dict(again.items)["New devices"] == "0"
    names = {r[0]: r[2] for r in again.rows}
    assert names["192.168.1.20"] == ""                       # names are not looked up unless ticked
    assert names["192.168.1.33"] == "=HYPERLINK(evil)"       # saved guarded, shown as it was


@pytest.mark.parametrize("bad", ["8.8.8.8", "8.8.8.0/24", "10.0.0.0/8", "192.168.1.50-10", "192.168.1.1-300",
                                 "127.0.0.1", "169.254.1.0/24", "hello", "fd00::/120"])
def test_bad_ranges_are_refused(bad):
    with pytest.raises(InputError):
        core.parse_range(bad)


def test_ranges_wait_and_known_file_checks(tmp_path):
    assert core.parse_range("192.168.1.10-12") == ["192.168.1.10", "192.168.1.11", "192.168.1.12"]
    assert len(core.parse_range("172.16.4.0/22")) == 1022
    with pytest.raises(InputError):
        core.run({"wait": "50", "range": ""}, FakeNet(), NOW)
    with pytest.raises(InputError, match=".csv"):
        core.known_path(str(tmp_path / "list.xlsx"))
    broken = tmp_path / "broken.csv"
    broken.write_text("MAC,Name\nnot-a-mac,x\n", encoding="utf-8")
    with pytest.raises(InputError, match="Row 2"):
        core.read_known(broken)
    with pytest.raises(InputError, match="no private network address"):
        core.run({"wait": "700", "range": ""}, FakeNet(ipconfig="Windows IP Configuration\n"), NOW)
