import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

NOW = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)
JOBS = json.dumps([
    {"Name": "HP LaserJet M111w, 7", "Document": "Fee challan.pdf", "Owner": "Ali", "TotalPages": 2,
     "PagesPrinted": 0, "Size": 81234, "StatusMask": 18, "TimeSubmitted": "2026-12-17T11:50:00Z"},   # error+printing
    {"Name": "HP LaserJet M111w, 9", "Document": "Bill.docx", "Owner": "Ali", "TotalPages": 3, "PagesPrinted": 0,
     "Size": 1000, "StatusMask": 0, "TimeSubmitted": "2026-12-17T11:55:00Z"},
    {"Name": "Canon, Office, 7", "Document": "Report", "Owner": "Sana", "TotalPages": 10, "PagesPrinted": 4,
     "Size": 3 * 1024 * 1024, "StatusMask": 4, "TimeSubmitted": "2026-12-17T08:20:00Z"},             # deleting
    {"Name": "garbage without an id", "Document": "x"},
])


class Fake:
    def __init__(self, text=JOBS, admin=True, answers=None, spool=("00012.SPL", "00012.SHD", "notes.txt"),
                 stuck_service=False):
        self.text, self.admin, self.answers, self.spool = text, admin, answers or {}, list(spool)
        self.stuck_service, self.calls, self.state = stuck_service, [], 4

    def jobs_json(self):
        return self.text

    def cancel(self, names):
        self.calls.append(("cancel", list(names)))
        return {n: self.answers.get(n, "") for n in names}

    def spool_files(self):
        return self.spool

    def delete_spool(self, name):
        self.calls.append(("delete", name))
        return "in use" if name == "locked.SPL" else ""

    def sc(self, args):
        self.calls.append(tuple(args[1:]))
        if args[1] == "stop" and not self.stuck_service:
            self.state = 1
        if args[1] == "start":
            self.state = 4
        word = {1: "STOPPED", 3: "STOP_PENDING", 4: "RUNNING"}[self.state if not self.stuck_service else 3]
        return 0, f"SERVICE_NAME: Spooler\n        STATE              : {self.state if not self.stuck_service else 3}  {word}"

    def wait(self, s):
        pass

    def is_admin(self):
        return self.admin


def test_list_marks_stuck_jobs_and_reads_status_bits():
    res = core.run({"action": core.LIST, "minutes": "30"}, Fake(), NOW)
    items = dict(res.items)
    assert items["Jobs waiting"] == "3" and items["Stuck jobs"] == "2"
    assert items["Printers with jobs"] == "Canon, Office, HP LaserJet M111w"
    assert items["Oldest job"] == "3 h 40 min"                       # 08:20 to 12:00
    canon, hp7, hp9 = res.rows
    assert canon[:2] == ["Canon, Office", 7] and canon[4] == "Deleting" and canon[5] == "4/10"
    assert canon[6] == "3.0 MB" and canon[8] == "STUCK"
    assert hp7[4] == "Error, Printing" and hp7[8] == "STUCK"           # 10 minutes old, but marked Error
    assert hp9[4] == "Waiting" and hp9[7] == "5 min" and hp9[8] == ""


def test_cancel_one_needs_the_printer_when_ids_repeat():
    with pytest.raises(InputError, match="exists on 2 printers"):
        core.run({"action": core.CANCEL_ONE, "job": "7"}, Fake(), NOW)
    fake = Fake()
    res = core.run({"action": core.CANCEL_ONE, "job": "7", "printer": "canon"}, fake, NOW)
    assert fake.calls == [("cancel", ["Canon, Office, 7"])]
    assert dict(res.items)["Jobs cancelled"] == "1 of 1" and dict(res.items)["Jobs still waiting"] == "2"
    q = core.describe({"action": core.CANCEL_ONE, "job": "9"}, core.parse_jobs(JOBS), NOW)
    assert q.startswith("Cancel 1 print job(s)?") and 'job 9 "Bill.docx" (Ali)' in q


def test_cancel_stuck_and_printer_report_each_result():
    fake = Fake(answers={"Canon, Office, 7": "Access denied", "HP LaserJet M111w, 7": core.GONE})
    res = core.run({"action": core.CANCEL_STUCK, "minutes": "30"}, fake, NOW)
    assert fake.calls == [("cancel", ["Canon, Office, 7", "HP LaserJet M111w, 7"])]
    assert res.rows[0][3].startswith("NOT cancelled: access denied (another user's job")
    assert res.rows[1][3].startswith("already gone")
    assert dict(res.items)["Jobs cancelled"] == "0 of 2" and dict(res.items)["Jobs still waiting"] == "2"
    dry = Fake()
    out = core.run({"action": core.CANCEL_PRINTER, "printer": "HP LaserJet M111w", "dry_run": True}, dry, NOW)
    assert dry.calls == [] and [r[1] for r in out.rows] == [7, 9]
    # with a 300-minute limit only the jobs Windows marks with a problem bit are stuck: the Error one
    assert [j.job_id for j in core.targets({"action": core.CANCEL_STUCK, "minutes": "300"},
                                          core.parse_jobs(JOBS), NOW)] == [7]
    assert core.parse_jobs(JOBS)[0].printer == "Canon, Office"


def test_reset_spooler_stops_deletes_only_spool_files_and_restarts():
    assert core.spool_plan(["b.SHD", "a.spl", "desktop.ini"]) == (["a.spl", "b.SHD"], ["desktop.ini"])
    dry = Fake()
    plan = core.run({"action": core.RESET, "dry_run": True}, dry, NOW)
    assert dry.calls == [] and ["notes.txt", "leave (not a spool file)"] in plan.rows
    fake = Fake(spool=("00012.SPL", "locked.SPL", "00012.SHD", "notes.txt"))
    res = core.run({"action": core.RESET}, fake, NOW)
    assert fake.calls[0] == ("stop", "Spooler") and fake.calls[-1] == ("start", "Spooler")
    assert ("delete", "notes.txt") not in fake.calls
    items = dict(res.items)
    assert items["Spool files deleted"] == "2 of 3" and items["Print Spooler"] == "started again"
    assert "could not be deleted" in res.note


def test_refusals_are_friendly():
    with pytest.raises(InputError, match="administrator"):
        core.run({"action": core.RESET}, Fake(admin=False), NOW)
    stuck = Fake(stuck_service=True)
    with pytest.raises(InputError, match="did not stop within 30 seconds. Nothing was deleted"):
        core.run({"action": core.RESET}, stuck, NOW)
    assert not any(c[0] == "delete" for c in stuck.calls)
    with pytest.raises(InputError, match="whole number"):
        core.run({"action": core.CANCEL_ONE, "job": "7.5", "printer": "canon"}, Fake(), NOW)
    with pytest.raises(InputError, match="valid number"):
        core.run({"action": core.LIST, "minutes": "half an hour"}, Fake(), NOW)
    with pytest.raises(InputError, match="no job 99"):
        core.run({"action": core.CANCEL_ONE, "job": "99"}, Fake(), NOW)
    with pytest.raises(InputError, match="nothing to cancel"):
        core.run({"action": core.CANCEL_STUCK}, Fake(text="[]"), NOW)
    with pytest.raises(InputError, match="unreadable"):
        core.run({"action": core.LIST}, Fake(text="{oops"), NOW)
