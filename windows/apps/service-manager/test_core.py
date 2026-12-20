import json
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

LIST = json.dumps([
    {"Name": "Spooler", "DisplayName": "Print Spooler", "State": "Running", "StartMode": "Auto",
     "DelayedAutoStart": False, "ProcessId": 2840},
    {"Name": "wuauserv", "DisplayName": "Windows Update", "State": "Stopped", "StartMode": "Manual",
     "DelayedAutoStart": False, "ProcessId": 0},
    {"Name": "MSSQL$SQLEXPRESS", "DisplayName": "SQL Server (SQLEXPRESS)", "State": "Stopped", "StartMode": "Auto",
     "DelayedAutoStart": True, "ProcessId": 0},
    {"Name": "Fax", "DisplayName": "Fax", "State": "Stopped", "StartMode": "Disabled", "DelayedAutoStart": None,
     "ProcessId": 0},
])

QUERY = """
SERVICE_NAME: {name}
        TYPE               : 110  WIN32_OWN_PROCESS  (interactive)
        STATE              : {state}
                                (STOPPABLE, NOT_PAUSABLE, ACCEPTS_SHUTDOWN)
        WIN32_EXIT_CODE    : 0  (0x0)
"""
QC = """[SC] QueryServiceConfig SUCCESS

SERVICE_NAME: {name}
        TYPE               : 110  WIN32_OWN_PROCESS
        START_TYPE         : {start}
        BINARY_PATH_NAME   : C:\\Windows\\System32\\spoolsv.exe
"""


class FakeSCM:
    """Behaves like sc.exe for one Spooler service."""

    def __init__(self, state=4, start="2   AUTO_START", fail_code=0):
        self.state, self.start, self.fail_code = state, start, fail_code
        self.calls = []

    def list_json(self):
        return LIST

    def sc(self, args):
        self.calls.append(args)
        verb, name = args[1], args[2]
        if verb == "GetDisplayName":
            return (0, "[SC] GetServiceDisplayName SUCCESS  Name = Print Spooler") if name.lower() == "spooler" \
                else (1060, "[SC] GetServiceDisplayName FAILED 1060:")
        if verb == "GetKeyName":
            return (0, "[SC] GetServiceKeyName SUCCESS  Name = Spooler") if name.lower() == "print spooler" \
                else (1060, "[SC] GetServiceKeyName FAILED 1060:")
        if verb == "query":
            word = {1: "STOPPED", 4: "RUNNING"}[self.state]
            return 0, QUERY.format(name=name, state=f"{self.state}  {word}")
        if verb == "qc":
            return 0, QC.format(name=name, start=self.start)
        if self.fail_code:
            return self.fail_code, "[SC] OpenService FAILED 5:\n\nAccess is denied."
        if verb == "stop":
            self.state = 1
        elif verb == "start":
            self.state = 4
        elif verb == "config":
            self.start = {"auto": "2   AUTO_START", "delayed-auto": "2   AUTO_START  (DELAYED)",
                          "demand": "3   DEMAND_START", "disabled": "4   DISABLED"}[args[4]]
        return 0, ""

    def wait(self, seconds):
        pass

    def changes(self):
        return [c for c in self.calls if c[1] in ("start", "stop", "config")]


def test_list_reads_powershell_json_and_counts():
    res = core.run({"action": core.LIST, "show": core.SHOW_ALL, "search": ""}, FakeSCM())
    items = dict(res.items)
    assert items["Services shown"] == "4 of 4"
    assert items["Running"] == "1"
    assert items["Automatic but not running"] == "1"     # only the SQL Server one
    sql = next(r for r in res.rows if r[1] == "MSSQL$SQLEXPRESS")
    assert sql[3] == "Automatic (delayed start)"
    one = core.parse_list(json.dumps(json.loads(LIST)[0]))   # PowerShell writes a lone object without [ ]
    assert [(s.name, s.pid) for s in one] == [("Spooler", 2840)]
    only = core.run({"action": core.LIST, "show": core.SHOW_AUTO_STOPPED, "search": "sql"}, FakeSCM())
    assert [r[1] for r in only.rows] == ["MSSQL$SQLEXPRESS"]


def test_state_and_start_type_codes_are_read_in_any_language():
    german = "SERVICE_NAME: Spooler\n        TYP : 110 WIN32_OWN_PROCESS\n        STATUS : 4  RUNNING\n"
    assert core.parse_state(german) == 4
    assert core.parse_state("        STATE  : 1  STOPPED ") == 1
    assert core.parse_start_type("START_TYPE : 2   AUTO_START  (DELAYED)") == "Automatic (delayed start)"
    assert core.parse_start_type("START_TYPE : 3   DEMAND_START") == "Manual"


def test_restart_by_display_name_stops_then_starts():
    fake = FakeSCM(state=4)
    res = core.run({"action": core.RESTART, "service": "print spooler"}, fake)
    assert fake.changes() == [["sc.exe", "stop", "Spooler"], ["sc.exe", "start", "Spooler"]]
    items = dict(res.items)
    assert items["Service"] == "Print Spooler (Spooler)"
    assert items["Done"] == "stopped, started"
    assert items["Now"] == "Running, starts: Automatic"


def test_set_start_type_uses_sc_config_syntax_and_reads_it_back():
    fake = FakeSCM()
    res = core.run({"action": core.SET, "service": "Spooler", "start_type": "Automatic (delayed start)"}, fake)
    assert fake.changes() == [["sc.exe", "config", "Spooler", "start=", "delayed-auto"]]
    assert dict(res.items)["Now"] == "Running, starts: Automatic (delayed start)"
    res = core.run({"action": core.SET, "service": "Spooler", "start_type": "Disabled"}, FakeSCM())
    assert "still running now" in res.note


def test_dry_run_and_already_running_change_nothing():
    fake = FakeSCM()
    res = core.run({"action": core.STOP, "service": "Spooler", "dry_run": True}, fake)
    assert fake.changes() == []
    assert dict(res.items)["Would run"] == "sc.exe stop Spooler"
    fake = FakeSCM(state=4)
    res = core.run({"action": core.START, "service": "Spooler"}, fake)
    assert fake.changes() == [] and dict(res.items)["Done"] == "it was already running"


def test_refusals_and_admin_message():
    with pytest.raises(InputError, match="no service called"):
        core.run({"action": core.START, "service": "Spoolr"}, FakeSCM())
    with pytest.raises(InputError, match="Run as administrator"):
        core.run({"action": core.STOP, "service": "Spooler"}, FakeSCM(fail_code=5))
    with pytest.raises(InputError, match="core Windows service"):
        core.check_allowed(core.STOP, "RpcSs", None)
    core.check_allowed(core.START, "RpcSs", None)        # starting a core service is harmless
    with pytest.raises(InputError):
        core.clean_name("Spooler\x07")
    with pytest.raises(InputError):
        core.clean_name("   ")
    assert core.clean_name("  TCP/IP   NetBIOS Helper ") == "TCP/IP NetBIOS Helper"
    assert "Warning" in core.describe(core.SET, "WinDefend", "Microsoft Defender Antivirus Service", "Disabled")
    assert core.friendly_error(1058).startswith("It is disabled")
