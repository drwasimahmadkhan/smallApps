import socket
from pathlib import Path
from types import SimpleNamespace

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

WINDOWS_OK = b"""
Pinging 192.168.1.1 with 32 bytes of data:
Reply from 192.168.1.1: bytes=32 time=3ms TTL=64
Reply from 192.168.1.1: bytes=32 time<1ms TTL=64
Reply from 192.168.1.1: bytes=32 time=5ms TTL=64
Request timed out.

Ping statistics for 192.168.1.1:
    Packets: Sent = 4, Received = 3, Lost = 1 (25% loss),
"""
WINDOWS_UNREACHABLE = b"""
Pinging 10.0.0.9 with 32 bytes of data:
Reply from 10.0.0.2: Destination host unreachable.
Reply from 10.0.0.2: Destination host unreachable.

Ping statistics for 10.0.0.9:
    Packets: Sent = 2, Received = 2, Lost = 0 (0% loss),
"""
LINUX_OK = """PING 127.0.0.1 (127.0.0.1) 56(84) bytes of data.
64 bytes from 127.0.0.1: icmp_seq=1 ttl=64 time=0.045 ms
64 bytes from 127.0.0.1: icmp_seq=2 ttl=64 time=0.055 ms

--- 127.0.0.1 ping statistics ---
2 packets transmitted, 2 received, 0% packet loss, time 1001ms
"""


def test_ping_output_is_read_correctly():
    r = core.parse_ping(WINDOWS_OK.decode(), 4)
    # 3 real replies of 4; times 3, <1 (read as 1) and 5 ms -> min 1, avg 3, max 5
    assert (r["received"], r["lost"], r["min"], r["avg"], r["max"]) == (3, 1, 1, 3, 5)
    # "Destination host unreachable" comes from a router: Windows counts it as received, we do not
    assert core.parse_ping(WINDOWS_UNREACHABLE.decode(), 2)["received"] == 0
    lin = core.parse_ping(LINUX_OK, 2)
    assert lin["received"] == 2 and lin["avg"] == pytest.approx(0.05)
    assert core.ping_command("10.0.0.1", 3, 1.5, windows=True) == ["ping", "-n", "3", "-w", "1500", "10.0.0.1"]
    assert core.ping_command("10.0.0.1", 3, 1.5, windows=False) == ["ping", "-c", "3", "-W", "2", "10.0.0.1"]


def test_ports_and_hosts_are_read():
    assert core.ports_list("80, 443 8000-8002, rdp, http") == [80, 443, 8000, 8001, 8002, 3389]
    t = core.targets("192.168.1.1\nexample.com:8080\nhttps://myserver/page", [80])
    assert [(x.host, x.ports) for x in t] == [("192.168.1.1", [80]), ("example.com", [8080, 80]),
                                            ("myserver", [80])]


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def test_open_and_closed_ports_on_this_computer():
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen()
    open_port, closed_port = server.getsockname()[1], _free_port()
    fake_ping = lambda cmd, **kw: SimpleNamespace(stdout=LINUX_OK.encode(), returncode=0)
    try:
        res = core.run({"hosts": "127.0.0.1", "ports": f"{open_port}, {closed_port}", "mode": core.MODES[0],
                        "timeout": "2", "count": "2"}, runner=fake_ping)
    finally:
        server.close()
    by = {r[1]: r for r in res.rows}
    assert by[f"port {open_port}"][2] == "open"
    assert by[f"port {closed_port}"][2] == "closed"
    assert by["ping"][2:] == ["replies", "2 of 2 replies, 0.045/0.05/0.055 ms (min/avg/max)"]
    items = dict(res.items)
    assert items["Open ports"] == "1 of 2" and items["Closed ports"] == "1"
    assert items["Answered ping"] == "1 of 1"


def test_missing_ping_program_is_reported_not_crashed():
    def no_ping(cmd, **kw):
        raise FileNotFoundError("ping")
    res = core.run({"hosts": "127.0.0.1", "ports": "", "mode": core.MODES[1], "timeout": "1", "count": "1"},
                   runner=no_ping)
    assert res.rows == [["127.0.0.1", "ping", "error", "the ping program was not found on this computer"]]


def test_bad_input_is_refused_with_a_message():
    with pytest.raises(InputError, match="1 to 65535"):
        core.ports_list("70000-70001")
    with pytest.raises(InputError, match="backwards"):
        core.ports_list("90-80")
    with pytest.raises(InputError, match="not a port"):
        core.ports_list("eighty")
    with pytest.raises(InputError, match="at most 200"):
        core.ports_list("1-1000")
    with pytest.raises(InputError, match="not a computer name"):
        core.targets("-n 100 evil", [])
    with pytest.raises(InputError, match="Type a computer"):
        core.targets("  ", [])
    with pytest.raises(InputError, match="at most 10"):
        core.run({"hosts": "127.0.0.1", "ports": "80", "mode": core.MODES[0], "timeout": "60", "count": "1"})
    with pytest.raises(InputError, match="Type the ports"):
        core.run({"hosts": "127.0.0.1", "ports": "", "mode": core.MODES[2], "timeout": "1", "count": "1"})


def test_port_wait_allows_for_windows_refusal_delay():
    assert core.port_wait(1, windows=True) == 3.5   # Windows takes about 2 s to report a closed port
    assert core.port_wait(6, windows=True) == 6
    assert core.port_wait(1, windows=False) == 1
