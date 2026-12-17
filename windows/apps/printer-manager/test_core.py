import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

NOW = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)
LIST = json.dumps({
    "printers": [
        {"Name": "Microsoft Print to PDF", "Default": True, "WorkOffline": False, "PrinterStatus": 3,
         "DetectedErrorState": 0, "PortName": "PORTPROMPT:", "DriverName": "Microsoft Print To PDF",
         "Shared": False, "Network": False},
        {"Name": "HP LaserJet M111w", "Default": False, "WorkOffline": False, "PrinterStatus": 3,
         "DetectedErrorState": 4, "PortName": "WSD-1a2b", "DriverName": "HP LaserJet M110 PCL-3", "Shared": False,
         "Network": True},
        {"Name": "Canon, Office 2nd floor", "Default": False, "WorkOffline": True, "PrinterStatus": 3,
         "DetectedErrorState": 2, "PortName": "192.168.1.40", "DriverName": "Canon Generic Plus UFR II",
         "Shared": True, "Network": True},
        {"Name": "Fax", "Default": False, "WorkOffline": False, "PrinterStatus": 3, "DetectedErrorState": 0,
         "PortName": "SHRFAX:", "DriverName": "Microsoft Shared Fax Driver", "Shared": False, "Network": False},
    ],
    "jobs": [
        {"Name": "HP LaserJet M111w, 7", "Document": "Fee challan.pdf", "TotalPages": 2, "Size": 81234,
         "TimeSubmitted": "2026-12-17T11:15:00Z"},
        {"Name": "HP LaserJet M111w, 9", "Document": "Bill.docx", "TotalPages": 3, "Size": 10000,
         "TimeSubmitted": "2026-12-17T09:30:00Z"},
        {"Name": "Canon, Office 2nd floor, 41", "Document": "Report", "TotalPages": 10, "Size": 5,
         "TimeSubmitted": "2026-12-17T11:50:00Z"},
        {"Name": "Printer that was removed, 3", "Document": "x", "TotalPages": 1, "Size": 1, "TimeSubmitted": ""},
    ],
})


class Fake:
    def __init__(self, manages=True, code=0, text=LIST):
        self.manages, self.code, self.text, self.calls = manages, code, text, []

    def list_json(self):
        return self.text

    def windows_manages(self):
        return self.manages

    def set_default(self, name):
        self.calls.append(("default", name))
        return self.code

    def stop_windows_managing(self):
        self.calls.append(("legacy",))
        self.manages = False

    def test_page(self, name):
        self.calls.append(("test", name))
        return self.code

    def open_queue(self, name):
        self.calls.append(("queue", name))


def test_job_names_with_commas_and_states():
    assert core.split_job_name("Canon, Office 2nd floor, 41") == ("Canon, Office 2nd floor", 41)
    assert core.split_job_name("no id here") is None
    ps = {p.name: p for p in core.parse(LIST)}
    assert ps["HP LaserJet M111w"].state == "Out of paper"
    assert ps["Canon, Office 2nd floor"].state.startswith("Offline ('Use printer offline'")
    assert ps["Microsoft Print to PDF"].virtual and core.kind(ps["Fax"]) == "Fax"
    assert len(ps["Canon, Office 2nd floor"].jobs) == 1 and len(ps["HP LaserJet M111w"].jobs) == 2


def test_list_puts_default_first_and_counts_queues():
    res = core.run({"action": core.LIST}, Fake(), NOW)
    items = dict(res.items)
    assert items["Default printer"] == "Microsoft Print to PDF"
    assert items["Jobs waiting in queues"] == "3"          # the job of the removed printer is not counted
    assert items["Printers with a problem"] == ("HP LaserJet M111w: Out of paper, "
                                                "Canon, Office 2nd floor: Offline ('Use printer offline' is on)")
    assert [r[1] for r in res.rows] == ["Microsoft Print to PDF (default)", "Canon, Office 2nd floor", "Fax",
                                        "HP LaserJet M111w"]
    hp = res.rows[3]
    assert hp[3] == 2 and hp[4] == 5 and hp[5] == "2 h 30 min"   # 09:30 to 12:00; 2 + 3 pages
    assert "only saves files" in res.note and "over 30 minutes on: HP LaserJet M111w" in res.note


def test_make_default_by_number_turns_off_windows_managing():
    fake = Fake(manages=True)
    res = core.run({"action": core.DEFAULT, "printer": "4", "stop_auto": True}, fake, NOW)
    assert fake.calls == [("legacy",), ("default", "HP LaserJet M111w")]
    items = dict(res.items)
    assert items["Default printer now"] == "HP LaserJet M111w" and items["Before"] == "Microsoft Print to PDF"
    assert items["Let Windows manage my default printer"] == "Turned off"
    keep = Fake(manages=True)
    res2 = core.run({"action": core.DEFAULT, "printer": "laserjet", "stop_auto": False}, keep, NOW)
    assert keep.calls == [("default", "HP LaserJet M111w")] and "may switch the default back" in res2.note


def test_test_page_queue_and_failures():
    fake = Fake()
    core.run({"action": core.TEST, "printer": "canon, office 2nd floor"}, fake, NOW)
    core.run({"action": core.QUEUE, "printer": "Fax"}, fake, NOW)
    assert fake.calls == [("test", "Canon, Office 2nd floor"), ("queue", "Fax")]
    with pytest.raises(InputError, match="Access denied"):
        core.run({"action": core.TEST, "printer": "1"}, Fake(code=5), NOW)
    ps = core.parse(LIST)
    q = core.describe(core.DEFAULT, ps[1], True, True)
    assert q.startswith('Make "HP LaserJet M111w" the default printer?') and "turns off" in q


def test_bad_choices_are_refused_with_a_message():
    with pytest.raises(InputError, match="only 4 printers"):
        core.run({"action": core.DEFAULT, "printer": "9"}, Fake(), NOW)
    with pytest.raises(InputError, match="matches 2 printers"):
        core.run({"action": core.DEFAULT, "printer": "o"}, Fake(), NOW)   # "Office", "Microsoft Print to PDF"...
    with pytest.raises(InputError, match="Type the printer"):
        core.run({"action": core.TEST, "printer": "  "}, Fake(), NOW)
    with pytest.raises(InputError, match="no printer called"):
        core.run({"action": core.TEST, "printer": "Epson"}, Fake(), NOW)
    with pytest.raises(InputError, match="unreadable"):
        core.run({"action": core.LIST}, Fake(text="<html>"), NOW)
    with pytest.raises(InputError, match="lists no printers"):
        core.run({"action": core.LIST}, Fake(text=json.dumps({"printers": [], "jobs": []})), NOW)
