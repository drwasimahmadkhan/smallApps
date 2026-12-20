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
  TCP    0.0.0.0:3389           0.0.0.0:0              LISTENING       1300
  TCP    127.0.0.1:5939         0.0.0.0:0              LISTENING       4400
  TCP    192.168.1.5:139        0.0.0.0:0              LISTENING       4
  TCP    192.168.1.5:52344      142.250.181.78:443     ESTABLISHED     8848
  TCP    192.168.1.5:52345      142.250.181.78:443     TIME_WAIT       0
  TCP    [::]:135               [::]:0                 LISTENING       1012
  TCP    [::1]:49669            [::]:0                 LISTENING       3500
  UDP    0.0.0.0:5353           *:*                                    8848
  UDP    [fe80::1c2b:3d4e:5f60:7182%12]:1900  *:*                      3300
"""
FRENCH = """
Connexions actives

  Proto  Adresse locale         Adresse distante       État            PID
  TCP    0.0.0.0:8080           0.0.0.0:0              LISTENING       5150
  TCP    10.0.0.4:8080          10.0.0.9:51000         ÉTABLIE         5150
"""
TASKLIST = '''"System Idle Process","0","N/A"
"System","4","N/A"
"svchost.exe","1012","RpcEptMapper,RpcSs"
"svchost.exe","1300","TermService"
"TeamViewer_Service.exe","4400","TeamViewer"
"chrome.exe","8848","N/A"
"svchost.exe","3300","SSDPSRV"
"java.exe","5150","N/A"
'''


def run(**v):
    base = {"show": core.SHOW_LISTEN, "protocol": "TCP and UDP", "search": "", "hide_local": False}
    base.update(v)
    return core.run(base, NETSTAT, TASKLIST)


def test_listening_ports_counted_and_reach_explained():
    res = run()
    items = dict(res.items)
    # TCP 135 (v4+v6 count once), 445, 3389, 5939, 139, 49669 and UDP 5353, 1900 -> 8 (proto, port) pairs
    assert items["Listening ports"] == "8"
    # not reachable from others: 5939 (127.0.0.1) and 49669 (::1) -> 6 left
    assert items["Open to other devices"].startswith("6 ")
    assert items["Worth checking"] == "135 Windows RPC, 445 SMB file and printer sharing, 3389 Remote Desktop"
    rdp = next(r for r in res.rows if r[1] == 3389)
    assert rdp[4:] == ["all networks", 1300, "svchost.exe", "TermService", "Remote Desktop"]
    assert all(r[2] == "listening" for r in res.rows)       # no connections unless asked


def test_reach_rules():
    assert core.reach("127.0.0.1") == "this PC only"
    assert core.reach("::1") == "this PC only"
    assert core.reach("::") == "all networks"
    assert core.reach("192.168.1.5") == "network of 192.168.1.5"
    assert core.reach("fe80::1%12") == "local link only"
    assert core.port_name(50000).startswith("dynamic")


def test_filters_by_port_program_protocol_and_hides_local():
    assert [r[1] for r in run(search="chrome").rows] == [5353]
    assert [r[6] for r in run(search="3389").rows] == ["svchost.exe"]
    assert {r[1] for r in run(protocol="UDP").rows} == {5353, 1900}
    local = run(hide_local=True)
    assert 5939 not in [r[1] for r in local.rows] and 49669 not in [r[1] for r in local.rows]
    allc = run(show=core.SHOW_ALL)
    assert dict(allc.items)["Active connections"] == "2"
    assert ["TCP", 52344, "ESTABLISHED", "142.250.181.78:443"] in [r[:4] for r in allc.rows]


def test_other_languages_read_by_position():
    res = core.run({"show": core.SHOW_ALL, "protocol": "TCP", "search": "java"}, FRENCH, TASKLIST)
    assert [r[:3] for r in res.rows] == [["TCP", 8080, "listening"], ["TCP", 8080, "ÉTABLIE"]]


@pytest.mark.parametrize("bad", ["70000", "-1", "x" * 101])
def test_bad_search_and_choices_are_refused(bad):
    with pytest.raises(InputError):
        run(search=bad)


def test_bad_choice_and_empty_output_refused():
    with pytest.raises(InputError, match="Choose what to show"):
        run(show="Everything")
    with pytest.raises(InputError, match="netstat gave no sockets"):
        core.run({"show": core.SHOW_LISTEN, "protocol": "TCP"}, "", "")
