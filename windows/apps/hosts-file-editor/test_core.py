from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
NOW = datetime(2026, 12, 17, 15, 30, 0)
SAMPLE = (b"# Copyright (c) 1993-2009 Microsoft Corp.\r\n#\r\n"
          b"#      102.54.94.97     rhino.acme.com          # source server\r\n\r\n"
          b"127.0.0.1   myshop.local   # dev site\r\n"
          b"192.168.1.20  printer.lan nas.lan\r\n")


def hosts(tmp_path, data=SAMPLE):
    p = tmp_path / "hosts"
    p.write_bytes(data)
    return p


def V(p, **kw):
    v = {"path": str(p), "action": core.SHOW, "names": "", "ip": "127.0.0.1", "comment": "", "preview": False}
    v.update(kw)
    return v


def test_show_lists_entries_and_switched_off_lines(tmp_path):
    res = core.run(V(hosts(tmp_path)), NOW)
    assert res.rows == [[3, "off", "102.54.94.97", "rhino.acme.com", "source server"],
                        [5, "on", "127.0.0.1", "myshop.local", "dev site"],
                        [6, "on", "192.168.1.20", "printer.lan nas.lan", ""]]
    assert dict(res.items)["Entries on"] == "2"


def test_block_a_pasted_address_keeps_other_lines_and_makes_a_backup(tmp_path):
    p = hosts(tmp_path)
    res = core.run(V(p, action=core.BLOCK, names="https://www.Facebook.com/home\nyoutube.com"), NOW)
    # www.facebook.com also blocks facebook.com, and youtube.com also www.youtube.com
    assert res.rows == [["facebook.com", "blocked (0.0.0.0)"], ["www.facebook.com", "blocked (0.0.0.0)"],
                        ["youtube.com", "blocked (0.0.0.0)"], ["www.youtube.com", "blocked (0.0.0.0)"]]
    new = p.read_bytes()
    assert new.startswith(SAMPLE)                    # every old line and the CRLF endings kept
    assert new.endswith(b"0.0.0.0\tfacebook.com www.facebook.com youtube.com www.youtube.com\t# blocked\r\n")
    bak = tmp_path / "hosts.backup-20261217-153000"
    assert bak.read_bytes() == SAMPLE
    # running the same block again changes nothing and writes no second backup
    again = core.run(V(p, action=core.BLOCK, names="youtube.com"), NOW)
    assert dict(again.items)["Result"] == "nothing to change"
    assert len(list(tmp_path.glob("hosts.backup-*"))) == 1


def test_change_turn_off_on_and_remove(tmp_path):
    p = hosts(tmp_path)
    core.run(V(p, action=core.ADD, names="nas.lan", ip="192.168.1.30"), NOW)
    text = p.read_bytes().decode()
    assert "192.168.1.20  printer.lan nas.lan" not in text
    assert "192.168.1.20\tprinter.lan\r\n" in text and "192.168.1.30\tnas.lan\r\n" in text
    core.run(V(p, action=core.OFF, names="myshop.local"), datetime(2026, 12, 17, 15, 31))
    assert "# 127.0.0.1\tmyshop.local\t# dev site" in p.read_bytes().decode()
    assert "\n127.0.0.1" not in p.read_bytes().decode()
    core.run(V(p, action=core.ON, names="myshop.local"), datetime(2026, 12, 17, 15, 32))
    assert "127.0.0.1\tmyshop.local\t# dev site\r\n" in p.read_bytes().decode()
    res = core.run(V(p, action=core.REMOVE, names="printer.lan"), datetime(2026, 12, 17, 15, 33))
    assert res.rows == [["printer.lan", "removed (1 line)"]]
    assert "printer.lan" not in p.read_bytes().decode()
    assert len(list(tmp_path.glob("hosts.backup-*"))) == 4


def test_preview_writes_nothing_and_duplicates_are_reported(tmp_path):
    p = hosts(tmp_path, SAMPLE + b"10.0.0.5 myshop.local\r\n999.1.1.1 bad.lan\r\n")
    res = core.run(V(p, action=core.ADD, names="new.lan", preview=True), NOW)
    assert "127.0.0.1\tnew.lan" in res.text
    assert p.read_bytes() == SAMPLE + b"10.0.0.5 myshop.local\r\n999.1.1.1 bad.lan\r\n"
    assert not list(tmp_path.glob("hosts.backup-*"))
    assert dict(res.items)["Problems"] == "2"
    assert "Windows uses line 5" in res.note and "not an IP address" in res.note


def test_bad_input_is_refused_with_a_message(tmp_path):
    p = hosts(tmp_path)
    with pytest.raises(InputError, match="not an IP address"):
        core.run(V(p, action=core.ADD, names="a.lan", ip="192.168.1.300"), NOW)
    with pytest.raises(InputError, match="not a host name"):
        core.run(V(p, action=core.ADD, names="bad_name!.lan"), NOW)
    with pytest.raises(InputError, match="at least one host name"):
        core.run(V(p, action=core.BLOCK, names="  "), NOW)
    with pytest.raises(InputError, match="localhost is this computer"):
        core.run(V(p, action=core.BLOCK, names="localhost"), NOW)
    with pytest.raises(InputError, match="plain English"):
        core.run(V(p, action=core.ADD, names="a.lan", comment="دکان"), NOW)
    with pytest.raises(InputError, match="no hosts file"):
        core.run(V(tmp_path / "missing"), NOW)
    (tmp_path / "pic").write_bytes(b"\x89PNG\x00\x00")
    with pytest.raises(InputError, match="not a text file"):
        core.run(V(tmp_path / "pic"), NOW)
    assert p.read_bytes() == SAMPLE
