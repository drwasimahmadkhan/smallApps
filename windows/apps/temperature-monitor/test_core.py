import json
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def sample(thm0, tz01_kelvin=301, crit=3732, err=""):
    return {"Acpi": [{"InstanceName": "ACPI\\ThermalZone\\THM0_0", "CurrentTemperature": thm0,
                      "CriticalTripPoint": crit, "PassiveTripPoint": 3632}],
            "Perf": [{"Name": "\\_TZ.THM0", "Temperature": round(thm0 / 10), "HighPrecisionTemperature": thm0},
                     {"Name": "\\_TZ.TZ01", "Temperature": tz01_kelvin, "HighPrecisionTemperature": 0}],
            "AcpiError": err}


def run(samples, **kw):
    v = {"readings": str(len(samples) if isinstance(samples, list) else 1), "every": "2", "unit": "°C", "warn": "85"}
    v.update(kw)
    text = samples if isinstance(samples, str) else json.dumps(samples)
    return app.compute(v, reader=lambda n, every: text)


def test_conversions_by_hand():
    assert core.kelvin_tenths_to_c(3010) == 27.85           # the classic fixed firmware value
    assert core.kelvin_tenths_to_c(3732) == 100.05
    assert core.kelvin_tenths_to_c(0) is None and core.kelvin_tenths_to_c("n/a") is None
    assert core.to_unit(100, "°F") == 212 and core.fmt(55.05, "°F") == "131.1 °F"
    assert core.zone_key("ACPI\\ThermalZone\\THM0_0") == core.zone_key("\\_TZ.THM0") == "THM0"


def test_laptop_readings_over_time():
    # THM0: 3282, 3332, 3232 tenths of a kelvin = 55.05, 60.05, 50.05 °C -> lowest 50.05, average 55.05, highest 60.05
    r = run([sample(3282), sample(3332), sample(3232)])
    rows = {row[0]: row for row in r.rows}
    assert rows["THM0"][1:7] == ["ACPI thermal zone", "50.0 °C", "50.0 °C", "55.0 °C", "60.0 °C", "100.0 °C"]
    assert rows["THM0"][7] == "normal"
    # TZ01 reads 301 K = 27.85 °C every time: said to be possibly a fixed value
    assert rows["TZ01"][2] == "27.9 °C" and rows["TZ01"][7].startswith("same value every time")
    items = dict(r.items)
    assert items["Hottest zone now"] == "50.0 °C (THM0)" and items["Highest during the readings"] == "60.0 °C"
    assert items["Status"] == "Normal" and items["Readings taken"] == "3 (2 s apart)"
    r = run([sample(3282)], unit="°F")
    assert dict(r.items)["Hottest zone now"] == "131.1 °F (THM0)"


def test_hot_and_critical_and_odd_values():
    r = run([sample(3602)], warn="85")                  # 87.05 °C
    assert dict(r.items)["Status"] == "HOT" and r.rows[0][7].startswith("HOT: reached 87.0")
    r = run([sample(3702)])                              # 97.05 °C, shutdown at 100.05 °C
    assert dict(r.items)["Status"] == "CRITICAL"
    r = run([sample(65535, tz01_kelvin=0)])              # 6,280 °C and 0 K are not temperatures
    assert dict(r.items)["Temperature"] == "not reported by this PC" and "not a real temperature" in r.note
    wrapped = json.dumps({"value": [sample(3282)], "Count": 1})  # Windows PowerShell 5.1's array form
    assert dict(run(wrapped).items)["Hottest zone now"] == "55.0 °C (THM0)"


def test_pcs_that_report_nothing_are_told_plainly():
    none = [{"Acpi": [], "Perf": [], "AcpiError": "Not supported"}]
    r = run(none)
    assert dict(r.items)["Temperature"] == "not reported by this PC"
    assert "does not" in r.note and "driver" in r.note and "administrator" not in r.note
    denied = [{"Acpi": [], "Perf": [], "AcpiError": "Access denied"}]
    assert "Run as administrator" in run(denied).note
    perf_only = [{"Acpi": [], "Perf": {"Name": "\\_TZ.CPUZ", "Temperature": 318, "HighPrecisionTemperature": 3182},
                  "AcpiError": "Access denied"}]
    r = run(perf_only)
    assert dict(r.items)["Hottest zone now"] == "45.0 °C (CPUZ)" and "run as administrator" in r.note
    assert run("").items[0] == ("Temperature", "not reported by this PC")


def test_bad_settings_are_refused():
    for kw, msg in [({"readings": "0"}, "at least 1"), ({"readings": "61"}, "at most 60"),
                    ({"readings": "five"}, "valid number"), ({"readings": "2.5"}, "whole number"),
                    ({"readings": "60", "every": "60"}, "under 600"), ({"unit": "K"}, "°C or °F"),
                    ({"warn": "200"}, "at most 120")]:
        with pytest.raises(InputError, match=msg):
            run([sample(3282)], **kw)
    with pytest.raises(InputError, match="unreadable"):
        run("<xml/>")
    if app.os.name != "nt":
        with pytest.raises(InputError, match="Windows only"):
            app.compute({"readings": "1", "every": "1", "unit": "°C", "warn": "85"})


def test_two_counter_zones_that_differ_only_in_their_number_stay_apart():
    # Only the ACPI list adds "_0" to a name; in the counters "TZ_0" and "TZ_1" are two zones. 301.0 K = 27.85 °C.
    assert core.zone_key("ACPI\\ThermalZone\\TZ_1_0") == core.zone_key("\\_TZ.TZ_1") == "TZ_1"
    zones = core.collect([{"Perf": [{"Name": "\\_TZ.TZ_0", "HighPrecisionTemperature": 3010},
                                    {"Name": "\\_TZ.TZ_1", "HighPrecisionTemperature": 3610}]}])
    assert [(z.key, z.readings) for z in zones] == [("TZ_0", [27.85]), ("TZ_1", [87.85])]
