import json
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

MIB = 1024 ** 2
# 4 logical processors, sampled 2.0 s apart: 8 CPU-seconds were available in total.
SAMPLE = {
    "cores": 4, "seconds": 2.0, "ram": 16 * 1024 ** 3,
    "before": {"0": None, "1200": 100.0, "1300": 50.0, "2000": 10.0, "88": None},
    "after": [
        {"Id": 0, "ProcessName": "Idle", "CPU": None, "WorkingSet64": 8192},
        {"Id": 1200, "ProcessName": "chrome", "CPU": 101.6, "WorkingSet64": 500 * MIB, "Title": "WhatsApp - Google Chrome",
         "Path": r"C:\Program Files\Google\Chrome\Application\chrome.exe"},
        {"Id": 1300, "ProcessName": "chrome", "CPU": 50.8, "WorkingSet64": 300 * MIB, "Title": ""},
        {"Id": 2000, "ProcessName": "Code", "CPU": 12.0, "WorkingSet64": 800 * MIB, "Title": "core.py - VS Code"},
        {"Id": 88, "ProcessName": "svchost", "CPU": None, "WorkingSet64": 20 * MIB},
        {"Id": 3000, "ProcessName": "notepad", "CPU": 0.08, "WorkingSet64": 15 * MIB},   # started during the sample
    ],
}
TASKS = {1200: "chrome.exe", 2000: "Code.exe", 640: "csrss.exe", 4: "System"}


class FakeWindows:
    def __init__(self, ps_text=json.dumps(SAMPLE), kill_code=0, closes=True):
        self.ps_text, self.kill_code, self.closes, self.calls = ps_text, kill_code, closes, []
        self.running = dict(TASKS)

    def __call__(self, args):
        self.calls.append(args)
        if args[0] == "powershell.exe":
            return 0, self.ps_text, ""
        if args[0] == "tasklist":
            pid = int(args[-1].split()[-1])
            if pid in self.running:
                return 0, f'"{self.running[pid]}","{pid}","Console","1","512,000 K"\r\n', ""
            return 0, "INFO: Es werden keine Aufgaben mit den angegebenen Kriterien ausgeführt.\r\n", ""
        if args[0] == "taskkill":
            if self.kill_code:
                return self.kill_code, "", "ERROR: The process with PID 2000 could not be terminated.\r\nReason: Access is denied."
            if self.closes:
                self.running.pop(int(args[2]), None)
            return 0, f"SUCCESS: Sent termination signal to the process with PID {args[2]}.", ""
        raise AssertionError(args)


def test_top_processes_cpu_and_memory_by_hand():
    w = FakeWindows()
    res = core.run({"action": core.SHOW, "sort": core.BY_CPU, "top": "15", "seconds": "2"}, w)
    # chrome 1200: (101.6 - 100.0) / (2 s x 4) = 20%; chrome 1300: 0.8 / 8 = 10%; Code: 2 / 8 = 25%;
    # notepad started during the sample: 0.08 / 8 = 1%; svchost could not be read; Idle is left out
    assert [(r[0], r[1], r[2]) for r in res.rows] == [("2000", "Code", "25.0%"), ("1200", "chrome", "20.0%"),
                                                      ("1300", "chrome", "10.0%"), ("3000", "notepad", "1.0%"),
                                                      ("88", "svchost", "n/a (needs admin)")]
    assert res.rows[1][3] == "500.0 MB (3.1% of RAM)"                  # 500 MiB of 16 GiB = 3.05%
    assert res.rows[1][4] == "WhatsApp - Google Chrome"
    items = dict(res.items)
    assert items["CPU in use"] == "56%"
    assert items["Memory held by processes"] == "1.6 GB of 16.0 GB"     # 1635 MiB
    assert items["Busiest"] == "Code (25.0% CPU)" and items["Processes"] == "5"
    script = core.powershell_args(core.script(2000))[-1]
    assert w.calls[0][-1] == script                                    # 2 seconds = 2000 ms in the script


def test_grouped_and_sorted_by_memory():
    grouped = core.run({"group": True}, FakeWindows())
    assert [(r[0], r[1], r[2]) for r in grouped.rows[:2]] == [("2", "chrome", "30.0%"), ("1", "Code", "25.0%")]
    assert grouped.rows[0][3] == "800.0 MB (4.9% of RAM)"
    assert grouped.columns[0] == "Count"
    mem = core.run({"sort": core.BY_MEM, "top": "2"}, FakeWindows())
    assert [r[1] for r in mem.rows] == ["Code", "chrome"]
    assert core.parse_tasklist('"chrome.exe","1200","Console","1","512.000 K"\r\nINFO: none\r\n') == [("chrome.exe", 1200)]


def test_ending_a_process_dry_run_then_for_real():
    w = FakeWindows()
    dry = core.run({"action": core.END, "pid": "2000", "dry_run": True}, w, self_pid=99)
    assert dict(dry.items)["Command"] == "taskkill /PID 2000"
    assert not any(c[0] == "taskkill" for c in w.calls)                # nothing was ended
    assert core.confirm_text({"action": core.END, "pid": "2000", "dry_run": True}, w, 99) is None
    q = core.confirm_text({"action": core.END, "pid": "2000", "force": True, "tree": True}, w, 99)
    assert q == ("End Code.exe (PID 2000) forcefully (unsaved work in it is lost) together with the programs it "
                 "started?\n\nCommand: taskkill /PID 2000 /T /F")
    done = core.run({"action": core.END, "pid": "2000", "force": True}, w, self_pid=99)
    assert dict(done.items)["Result"] == "ended"
    assert ["taskkill", "/PID", "2000", "/F"] in w.calls
    stays = FakeWindows(closes=False)
    r = core.run({"action": core.END, "pid": "1200"}, stays, self_pid=99)
    assert dict(r.items)["Result"].startswith("still running")


def test_refusals_are_friendly():
    w = FakeWindows()
    with pytest.raises(InputError, match="part of Windows"):
        core.run({"action": core.END, "pid": "640"}, w, self_pid=99)
    with pytest.raises(InputError, match="Windows itself"):
        core.run({"action": core.END, "pid": "4"}, w, self_pid=99)
    with pytest.raises(InputError, match="this app itself"):
        core.run({"action": core.END, "pid": "99"}, w, self_pid=99)
    with pytest.raises(InputError, match="No running process has PID 5555"):
        core.run({"action": core.END, "pid": "5555"}, w, self_pid=99)
    with pytest.raises(InputError, match="whole number"):
        core.run({"action": core.END, "pid": "12.5"}, w, self_pid=99)
    with pytest.raises(InputError, match="Type the PID"):
        core.run({"action": core.END, "pid": ""}, w, self_pid=99)
    with pytest.raises(InputError, match="administrator"):
        core.run({"action": core.END, "pid": "2000"}, FakeWindows(kill_code=1), self_pid=99)
    with pytest.raises(InputError, match="at most 10"):
        core.run({"seconds": "60"}, w)
    with pytest.raises(InputError, match="at least 1"):
        core.run({"top": "0"}, w)
    assert not any(c[0] in ("taskkill", "powershell.exe") for c in w.calls)
    with pytest.raises(InputError, match="could not read"):
        core.run({}, FakeWindows(ps_text="Get-Process : not recognized"))
