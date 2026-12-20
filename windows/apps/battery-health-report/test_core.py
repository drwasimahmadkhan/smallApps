from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

XML = """<?xml version="1.0" encoding="utf-8"?>
<BatteryReport xmlns="http://schemas.microsoft.com/battery/2012">
  <ReportInformation><ReportVersion>1</ReportVersion><LocalScanTime>2026-12-17T10:00:00</LocalScanTime></ReportInformation>
  <Batteries>
    <Battery>
      <Id>DELL 1VX1H05</Id>
      <Manufacturer>SMP</Manufacturer>
      <SerialNumber>2093</SerialNumber>
      <ManufactureDate />
      <Chemistry>LiP</Chemistry>
      <LongTerm>1</LongTerm>
      <RelativeCapacity>0</RelativeCapacity>
      <DesignCapacity>57000</DesignCapacity>
      <FullChargeCapacity>48450</FullChargeCapacity>
      <CycleCount>312</CycleCount>
    </Battery>
  </Batteries>
  <History>
    <HistoryEntry LocalStartDate="2024-01-01T00:00:00" LocalEndDate="2024-01-07T00:00:00" FullChargeCapacity="56000" DesignCapacity="57000" CycleCount="20" />
    <HistoryEntry LocalStartDate="2026-12-08T00:00:00" LocalEndDate="2026-12-14T00:00:00" FullChargeCapacity="48450" DesignCapacity="57000" CycleCount="312" />
  </History>
</BatteryReport>
"""

# The usual battery-report.html, with German number grouping (57.000) as Windows writes it on a German PC.
HTML = """<!DOCTYPE html><html><body><h2>Installed batteries</h2><table>
<tr><td><span class="label">NAME</span></td><td>5B10W13930</td></tr>
<tr><td><span class="label">MANUFACTURER</span></td><td>SMP</td></tr>
<tr><td><span class="label">CHEMISTRY</span></td><td>LiP</td></tr>
<tr><td><span class="label">DESIGN CAPACITY</span></td><td>50.000 mWh</td></tr>
<tr><td><span class="label">FULL CHARGE CAPACITY</span></td><td>32.000 mWh</td></tr>
<tr><td><span class="label">CYCLE COUNT</span></td><td>-</td></tr></table>
<h2>Battery capacity history</h2><table><tr><td>PERIOD</td><td>FULL CHARGE CAPACITY</td><td>DESIGN CAPACITY</td></tr>
<tr><td>2026-12-01</td><td>32.000 mWh</td><td>50.000 mWh</td></tr></table></body></html>"""


def test_xml_report_health_wear_and_history_by_hand():
    res = core.evaluate(XML, {"limit": "80", "hours": "6", "history": True})
    items = dict(res.items)
    # 48,450 / 57,000 = 0.85 exactly
    assert items["Battery health"] == "85%"
    assert items["Wear"] == "15%"
    assert items["Verdict"] == "Good"
    assert items["Expected battery life now"] == "about 5.1 hours (was 6 when new)"     # 6 h x 0.85
    # 56,000 / 57,000 = 98.2% in January 2024
    assert items["Change in the report's history"] == "98% on 2024-01-07 to 85% on 2026-12-14"
    rows = {(r[0], r[1]): r[2] for r in res.rows}
    assert rows[("SMP DELL 1VX1H05", "Design capacity (when new)")] == "57,000 mWh"
    assert rows[("SMP DELL 1VX1H05", "Charge cycles")] == "312"
    assert rows[("History", "2024-01-07")] == "56,000 of 57,000 mWh (98%)"


def test_saved_html_report_from_a_seller(tmp_path):
    f = tmp_path / "battery-report.html"
    f.write_bytes(HTML.encode("utf-16"))                       # some tools save it as UTF-16
    res = core.evaluate(core.read_report_file(str(f)), {"limit": "80", "history": True})
    items = dict(res.items)
    assert items["Battery health"] == "64%"                    # 32,000 / 50,000
    assert items["Wear"] == "36%"
    assert items["Verdict"] == "Worn: lasts noticeably less than new"     # between 60% and 80%
    rows = {r[1]: r[2] for r in res.rows}
    assert rows["Charge cycles"] == "not reported"
    assert "Change in the report's history" not in items       # the HTML history table is not read
    weak = core.evaluate(HTML, {"limit": "90"})
    assert dict(weak.items)["Verdict"] == "Weak: consider replacing the battery"   # 64% < 90 - 20


def test_new_battery_relative_units_and_missing_numbers():
    new = XML.replace("<FullChargeCapacity>48450", "<FullChargeCapacity>58710")    # 103% of design
    res = core.evaluate(new, {"history": False})
    assert dict(res.items)["Battery health"] == "103%" and dict(res.items)["Wear"] == "0%"
    assert "normal for a new battery" in res.note
    assert not any(r[0] == "History" for r in res.rows)
    rel = XML.replace("<RelativeCapacity>0", "<RelativeCapacity>1").replace("57000</Design", "100</Design") \
             .replace("48450</Full", "70</Full")
    r2 = core.evaluate(rel, {})
    assert dict(r2.items)["Battery health"] == "70%"
    assert r2.rows[0][2] == "100 (relative units)"
    blank = XML.replace("<DesignCapacity>57000</DesignCapacity>", "<DesignCapacity />")
    r3 = core.evaluate(blank, {})
    assert dict(r3.items)["Verdict"].startswith("Unknown")


def test_bad_options_and_files_are_refused_kindly(tmp_path):
    with pytest.raises(InputError, match="valid number"):
        core.evaluate(XML, {"limit": "eighty"})
    with pytest.raises(InputError, match="greater than 0"):
        core.evaluate(XML, {"hours": "0"})
    with pytest.raises(InputError, match="at most 48"):
        core.evaluate_options({"hours": "100"})
    with pytest.raises(InputError, match="desktop PC"):
        core.evaluate('<BatteryReport xmlns="http://schemas.microsoft.com/battery/2012"><Batteries/></BatteryReport>', {})
    with pytest.raises(InputError, match="not a complete XML"):
        core.evaluate(XML[:300], {})
    with pytest.raises(InputError, match="not a Windows battery report"):
        core.evaluate("hello", {})
    with pytest.raises(InputError, match="File not found"):
        core.read_report_file(str(tmp_path / "nope.xml"))
    with pytest.raises(InputError, match="Choose the saved"):
        core.read_report_file("  ")
    assert core.report_args("C:\\t\\r.xml") == ["powercfg", "/batteryreport", "/xml", "/output", "C:\\t\\r.xml"]


# A ThinkPad with two batteries: the HTML report has one column per battery.
TWO = """<html><body><h2>Installed batteries</h2><table>
<tr><td>NAME</td><td>01AV489</td><td>01AV490</td></tr>
<tr><td>MANUFACTURER</td><td>SMP</td><td>LGC</td></tr>
<tr><td>SERIAL NUMBER</td><td>123</td><td>456</td></tr>
<tr><td>CHEMISTRY</td><td>LiP</td><td>LION</td></tr>
<tr><td>DESIGN CAPACITY</td><td>23,480 mWh</td><td>23,200 mWh</td></tr>
<tr><td>FULL CHARGE CAPACITY</td><td>17,610 mWh</td><td>11,600 mWh</td></tr>
<tr><td>CYCLE COUNT</td><td>412</td><td>0</td></tr></table>
<h2>Recent usage</h2><table><tr><td>START TIME</td><td>CAPACITY REMAINING</td></tr>
<tr><td>2026-12-01 09:00:00</td><td>9,000 mWh</td></tr></table></body></html>"""


def test_html_report_with_two_batteries_reads_both():
    res = core.evaluate(TWO, {"limit": "80"})
    items = dict(res.items)
    # 17,610 / 23,480 = 0.75 exactly; 11,600 / 23,200 = 0.50 exactly
    assert items["Battery health 1"] == "75%" and items["Battery health 2"] == "50%"
    assert items["Verdict 1"] == "Worn: lasts noticeably less than new"     # 60 <= 75 < 80
    assert items["Verdict 2"] == "Weak: consider replacing the battery"     # 50 < 60
    rows = {(r[0], r[1]): r[2] for r in res.rows}
    assert rows[("LGC Battery 2", "Full charge capacity (now)")] == "11,600 mWh"
    assert rows[("SMP Battery 1", "Charge cycles")] == "412" and rows[("LGC Battery 2", "Chemistry")] == "LION"
    assert rows[("LGC Battery 2", "Charge cycles")] == "0 (many batteries do not report cycles)"
