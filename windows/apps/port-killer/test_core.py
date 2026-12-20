from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

NETSTAT = """
Active Connections

  Proto  Local Address          Foreign Address        State           PID
  TCP    0.0.0.0:135            0.0.0.0:0              LISTENING       1012
  TCP    0.0.0.0:445            0.0.0.0:0              LISTENING       4
  TCP    127.0.0.1:3000         0.0.0.0:0              LISTENING       8120
  TCP    192.168.1.5:3000       52.84.10.7:443         ESTABLISHED     9001
  TCP    192.168.1.5:52344      142.250.181.78:3000    ESTABLISHED     8848
  TCP    [::]:135               [::]:0                 LISTENING       1012
  TCP    [::1]:3000             [::]:0                 LISTENING       8120
  UDP    0.0.0.0:5353           *:*                                    2210
  UDP    [fe80::1c2b:3d4e:5f60:7182%12]:1900  *:*                      3300
"""
# German Windows: other headings and state words, same columns
GERMAN = """
Aktive Verbindungen

  Proto  Lokale Adresse         Remoteadresse          Status           PID
  TCP    0.0.0.0:8080           0.0.0.0:0              ABHÖREN          5150
  TCP    10.0.0.4:8080          10.0.0.9:51000         HERGESTELLT      5150
"""
TASKLIST = '''"System Idle Process","0","Nicht zutreffend"
"System","4","Nicht zutreffend"
"svchost.exe","1012","RpcEptMapper,RpcSs"
"node.exe","8120","Nicht zutreffend"
"chrome.exe","8848","N/A"
"Teams.exe","9001","N/A"
"java.exe","5150","N/A"
"mDNSResponder.exe","2210","Bonjour Service"
'''


class Fake:
    own_pid = 777

    def __init__(self, netstat_after=None):
        self.netstat_texts = [NETSTAT, netstat_after if netstat_after is not None else NETSTAT]
        self.kills = []

    def netstat(self):
        return self.netstat_texts.pop(0) if len(self.netstat_texts) > 1 else self.netstat_texts[0]

    def tasklist(self):
        return TASKLIST

    def kill(self, args):
        self.kills.append(args)
        return 0, 'SUCCESS: The process with PID 8120 has been terminated.'

    def wait(self, seconds):
        pass


def test_netstat_is_read_by_position_in_any_language():
    socks = core.parse_netstat(NETSTAT)
    assert len(socks) == 9
    first = socks[0]
    assert (first.proto, first.host, first.port, first.pid, first.listening) == ("TCP", "0.0.0.0", 135, 1012, True)
    v6 = socks[6]
    assert (v6.host, v6.port, v6.listening) == ("::1", 3000, True)
    link = socks[8]
    assert (link.proto, link.host, link.port, link.listening) == ("UDP", "fe80::1c2b:3d4e:5f60:7182%12", 1900, True)
    de = core.parse_netstat(GERMAN)
    assert [(s.port, s.listening, s.state) for s in de] == [(8080, True, "ABHÖREN"), (8080, False, "HERGESTELLT")]


def test_only_listeners_on_the_port_are_found_not_clients_talking_to_it():
    # 9001 uses local port 3000 for an outgoing connection and 8848 talks TO a remote port 3000: neither counts
    assert core.read_port("http://localhost:5173/app") == 5173
    p = core.plan({"port": "localhost:3000", "protocol": "TCP"}, NETSTAT, TASKLIST, own_pid=777)
    assert p.port == 3000
    assert p.stop == [8120]
    assert p.refused == {}
    assert core.describe(p, True) == "Stop node.exe (PID 8120)? It holds TCP port 3000. Unsaved work in it is lost."


def test_stop_runs_taskkill_with_force_and_checks_the_port_again():
    after = NETSTAT.replace("8120", "0000").replace("127.0.0.1:3000", "127.0.0.1:3999").replace("[::1]:3000", "[::1]:3999")
    fake = Fake(netstat_after=after)
    res = core.run({"port": "3000", "protocol": "TCP", "action": core.STOP, "force": True}, fake)
    assert fake.kills == [["taskkill", "/PID", "8120", "/F"]]
    items = dict(res.items)
    assert items["Stopped"] == "node.exe (PID 8120)"
    assert items["Port now"] == "free"


def test_windows_processes_are_never_stopped():
    fake = Fake()
    with pytest.raises(InputError, match="held only by Windows"):
        core.run({"port": "135", "protocol": "TCP", "action": core.STOP, "force": True}, fake)
    assert fake.kills == []
    p = core.plan({"port": "445", "protocol": "TCP and UDP"}, NETSTAT, TASKLIST, own_pid=777)
    assert p.refused == {4: "it is Windows itself (System)"}
    p = core.plan({"port": "135", "protocol": "TCP"}, NETSTAT, TASKLIST, own_pid=777)
    assert "RpcEptMapper, RpcSs" in p.refused[1012]


def test_dry_run_and_find_change_nothing_and_free_port_is_reported():
    fake = Fake()
    res = core.run({"port": "3000", "protocol": "TCP", "action": core.STOP, "dry_run": True, "force": False}, fake)
    assert fake.kills == []
    assert dict(res.items)["Would run"] == "taskkill /PID 8120"
    free = core.run({"port": "5000", "protocol": "TCP and UDP", "action": core.FIND}, fake)
    assert dict(free.items)["Port"] == "TCP and UDP 5000 is free"
    udp = core.run({"port": "5353", "protocol": "UDP", "action": core.FIND}, fake)
    assert udp.rows[0][4] == "mDNSResponder.exe"
    assert udp.rows[0][5] == "Bonjour Service"   # one service with a space in its name


@pytest.mark.parametrize("bad", ["", "0", "65536", "abc", "30 00", "3.5", "-80"])
def test_bad_ports_are_refused_with_a_message(bad):
    with pytest.raises(InputError):
        core.read_port(bad)


def test_kill_errors_are_explained():
    assert "administrator" in core.friendly_kill_error(1, "ERROR: Reason: Access is denied.", True)
    assert "Force" in core.friendly_kill_error(1, "This process can only be terminated forcefully (with /F option).", False)
    assert core.decode(b"caf\xc3\xa9") == "café"
    assert core.decode(b"caf\x82") == "café"     # cp437 / OEM console output
    procs = core.parse_tasklist(TASKLIST)
    assert procs[8120].services == []            # German "Nicht zutreffend" = no services
    assert procs[1012].services == ["RpcEptMapper", "RpcSs"]
