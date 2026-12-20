from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

ENGLISH = """
Existing Power Schemes (* Active)
-----------------------------------
Power Scheme GUID: 381b4222-f694-41f0-9685-ff5bb260df2e  (Balanced) *
Power Scheme GUID: 8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c  (High performance)
Power Scheme GUID: a1841308-3541-4fab-bc81-f71556f20b4a  (Power saver)
"""
GERMAN = """Vorhandene Energieschemas (* Aktiv)
-----------------------------------
GUID des Energieschemas: 381b4222-f694-41f0-9685-ff5bb260df2e  (Ausbalanciert)
GUID des Energieschemas: 8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c  (Höchstleistung) *
"""


class FakePowercfg:
    """Behaves like powercfg for the commands the app uses, so the whole flow is tested without Windows."""

    def __init__(self, plans):
        self.plans = [list(p) for p in plans]   # [guid, name, active]
        self.calls = []

    def __call__(self, args):
        self.calls.append(args)
        if args == ["/list"]:
            return 0, "Existing Power Schemes (* Active)\n" + "\n".join(
                f"Power Scheme GUID: {g}  ({n}){' *' if a else ''}" for g, n, a in self.plans)
        if args[0] == "/setactive":
            for p in self.plans:
                p[2] = p[0] == args[1]
            return 0, ""
        if args[0] == "/change":
            return 0, ""
        if args[0] == "-duplicatescheme":
            name = next(k for k, g in core.STANDARD.items() if g == args[1])
            self.plans.append(["11111111-2222-3333-4444-555555555555", name, False])
            return 0, "Power Scheme GUID: 11111111-2222-3333-4444-555555555555  (" + name + ")"
        return 1, "Invalid Parameters"


def test_list_is_read_in_any_language():
    plans = core.parse_list(ENGLISH)
    assert [(p.name, p.active) for p in plans] == [("Balanced", True), ("High performance", False),
                                                   ("Power saver", False)]
    de = core.parse_list(GERMAN)
    assert [(p.name, p.active) for p in de] == [("Ausbalanciert", False), ("Höchstleistung", True)]
    assert de[1].guid == "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"


def test_switch_by_number_or_part_of_the_name():
    fake = FakePowercfg([[p.guid, p.name, p.active] for p in core.parse_list(ENGLISH)])
    res = core.run({"action": core.SWITCH, "plan": "saver"}, fake)
    assert ["/setactive", "a1841308-3541-4fab-bc81-f71556f20b4a"] in fake.calls
    assert dict(res.items)["Active plan"] == "Power saver"        # read back from Windows afterwards
    res = core.run({"action": core.SWITCH, "plan": "2"}, fake)
    assert dict(res.items)["Active plan"] == "High performance"
    again = core.run({"action": core.SWITCH, "plan": "high performance"}, fake)
    assert again.rows == [["High performance", "is already the active plan"]]


def test_screen_and_sleep_times():
    fake = FakePowercfg([[p.guid, p.name, p.active] for p in core.parse_list(ENGLISH)])
    res = core.run({"action": core.TIMES, "screen_ac": "10", "screen_dc": "5", "sleep_ac": "never",
                    "sleep_dc": ""}, fake)
    assert ["/change", "monitor-timeout-ac", "10"] in fake.calls
    assert ["/change", "standby-timeout-ac", "0"] in fake.calls
    assert not any("standby-timeout-dc" in c for c in fake.calls)    # empty = left as it is
    assert res.rows == [["Screen off when plugged in", "after 10 min"], ["Screen off on battery", "after 5 min"],
                        ["Sleep when plugged in", "never"]]


def test_add_a_hidden_standard_plan_once():
    fake = FakePowercfg([["381b4222-f694-41f0-9685-ff5bb260df2e", "Balanced", True]])
    res = core.run({"action": core.ADD, "standard": "Ultimate Performance"}, fake)
    assert ["-duplicatescheme", "e9a42b02-d5df-448d-aa00-03f14749eb61"] in fake.calls
    assert dict(res.items)["Plans"] == "2"
    again = core.run({"action": core.ADD, "standard": "Ultimate Performance"}, fake)
    assert again.rows == [["Ultimate Performance", "is already in the list; nothing added"]]


def test_bad_input_is_refused_with_a_message():
    fake = FakePowercfg([[p.guid, p.name, p.active] for p in core.parse_list(ENGLISH)])
    with pytest.raises(InputError, match="no power plan called"):
        core.run({"action": core.SWITCH, "plan": "turbo"}, fake)
    with pytest.raises(InputError, match="at most 3"):
        core.run({"action": core.SWITCH, "plan": "7"}, fake)
    with pytest.raises(InputError, match="more than one plan"):
        core.run({"action": core.SWITCH, "plan": "power"}, FakePowercfg(
            [["8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c", "High power", False],
             ["a1841308-3541-4fab-bc81-f71556f20b4a", "Power saver", True]]))
    with pytest.raises(InputError, match="at most 1440"):
        core.run({"action": core.TIMES, "screen_ac": "5000"}, fake)
    with pytest.raises(InputError, match="whole number"):
        core.run({"action": core.TIMES, "screen_ac": "2.5"}, fake)
    with pytest.raises(InputError, match="at least one time"):
        core.run({"action": core.TIMES}, fake)
    assert not any(c[0] == "/change" for c in fake.calls)            # nothing was changed by bad input
    with pytest.raises(InputError, match="Windows only"):
        core.run({"action": core.SHOW}, lambda args: (1, ""))
