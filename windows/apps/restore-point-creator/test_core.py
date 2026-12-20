import base64
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

PKT = timedelta(hours=5)                                   # Pakistan, UTC+5, no daylight saving
NOW = datetime(2026, 12, 18, 20, 30, tzinfo=timezone(PKT))  # 18 Dec 2026, 8:30 PM on the PC

# What `Get-ComputerRestorePoint | Select-Object ... | ConvertTo-Json` writes (WMI time stamps are UTC, "-000").
POINTS = json.dumps([
    {"SequenceNumber": 41, "Description": "Windows Update", "CreationTime": "20261201031500.402817-000",
     "RestorePointType": 18, "EventType": 100},
    {"SequenceNumber": 42, "Description": "Installed Adobe Reader", "CreationTime": "20261210050000.000000-000",
     "RestorePointType": 0, "EventType": 100},
    {"SequenceNumber": 43, "Description": "Scheduled", "CreationTime": "20261218093005.123456-000",
     "RestorePointType": 7, "EventType": 100},
])
CREATE = {"action": core.CREATE, "description": "Before HP printer driver", "point_type": core.TYPE_LABELS[0]}


class FakeWindows:
    def __init__(self, points=POINTS, admin=True, session=1, freq=None, policy=None, makes=True, code=0, out=""):
        self.points = json.loads(points)
        self.st = core.make_status(admin, session, freq, policy)
        self.makes, self.code, self.out, self.ran = makes, code, out, []

    def status(self):
        return self.st

    def list_json(self):
        return 0, json.dumps(self.points)

    def powershell(self, args):
        self.ran.append(args)
        if self.code:
            return self.code, self.out
        if self.makes:
            self.points.append({"SequenceNumber": 44, "Description": "Before HP printer driver",
                                "CreationTime": "20261218152000.000000-000", "RestorePointType": 12})
        return 0, self.out


def test_times_in_every_form_windows_writes():
    # WMI time 09:30:05 UTC is 14:30 in Pakistan (UTC+5)
    t, unclear = core.parse_time("20261218093005.123456-000")
    assert core.local(t, PKT) == datetime(2026, 12, 18, 14, 30, 5, 123456) and not unclear
    assert core.local(core.parse_time("20261218143005.000000+300")[0], PKT) == datetime(2026, 12, 18, 14, 30, 5)
    # 18 Dec 2026 09:30:05 UTC: 20,805 days after 1 Jan 1970 -> 1,797,586,205 s
    assert core.parse_time(r"\/Date(1797586205000)\/")[0] == datetime(2026, 12, 18, 9, 30, 5, tzinfo=timezone.utc)
    assert core.local(core.parse_time("2026-12-18T14:30:05.1234567+05:00")[0], PKT) == datetime(2026, 12, 18, 14, 30, 5, 123456)
    # localised forms: German dots, US month-first, Urdu digits, and an unclear day/month
    assert core.parse_time("18.12.2026 14:30:05") == (datetime(2026, 12, 18, 14, 30, 5), False)
    assert core.parse_time("12/18/2026 2:30 PM") == (datetime(2026, 12, 18, 14, 30), False)
    assert core.parse_time("۱۸/۱۲/۲۰۲۶ ۱۴:۳۰") == (datetime(2026, 12, 18, 14, 30), False)
    assert core.parse_time("04/03/2026 9:15 PM") == (datetime(2026, 3, 4, 21, 15), True)
    assert core.parse_time("12:00 AM 31/02/2026") == (None, False)
    assert core.parse_time("31/02/2026 10:00") == (None, False)          # no 31 February
    assert core.parse_time("") == (None, False)


def test_list_single_object_empty_list_and_newest_first():
    single = json.dumps({"SequenceNumber": 7, "Description": "  Before   Office ", "CreationTime": "18.12.2026 10:00:00",
                         "RestorePointType": 12})
    pts = core.parse_points(single)
    assert [(p.seq, p.description, p.kind) for p in pts] == [(7, "Before Office", "Settings change (MODIFY_SETTINGS)")]
    assert core.parse_points("") == [] and core.parse_points("[]") == [] and core.parse_points("null") == []
    wrapped = json.dumps({"value": json.loads(POINTS), "Count": 3})
    assert [p.seq for p in core.parse_points(wrapped)] == [41, 42, 43]

    res = core.run({"action": core.LIST}, FakeWindows(), NOW, PKT)
    items = dict(res.items)
    assert items["Restore points"] == "3"
    assert items["Newest"] == "2026-12-18 14:30 (6 hours ago)"
    assert items["Oldest"] == "2026-12-01 08:15"
    assert items["New point allowed"] == "after 2026-12-19 14:30"       # 24 hours after the newest
    assert res.rows[0] == [43, "2026-12-18 14:30", "6 hours ago", "Automatic / scheduled (CHECKPOINT)", "Scheduled"]
    assert res.rows[1][2] == "8 days ago" and res.rows[2][3] == "Other (type 18)"

    empty = core.run({"action": core.LIST}, FakeWindows(points="[]", session=0), NOW, PKT)
    assert dict(empty.items)["Restore points"] == "0" and "System Protection is turned off" in empty.note


def test_quoting_keeps_quotes_dollars_and_backticks_literal():
    assert core.ps_quote("It's $HOME `n \"x\" \u2019q") == "'It''s $HOME `n \"x\" \u2019\u2019q'"
    script = core.create_script("Rs 5,000 app's $env:PATH `whoami`", "APPLICATION_INSTALL")
    assert script.endswith("Checkpoint-Computer -Description 'Rs 5,000 app''s $env:PATH `whoami`' "
                           "-RestorePointType 'APPLICATION_INSTALL' 3>&1")
    args = core.powershell_args(script)
    assert args[:6] == ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                        "-EncodedCommand"]
    assert base64.b64decode(args[6]).decode("utf-16-le") == script
    assert "پرنٹر" in core.create_script("نیا پرنٹر", "MODIFY_SETTINGS")       # Urdu text goes through unchanged


def test_bad_input_is_refused_with_a_friendly_message():
    with pytest.raises(InputError, match="Type a description"):
        core.run(dict(CREATE, description="   "), FakeWindows(), NOW, PKT)
    with pytest.raises(InputError, match="200 characters"):
        core.check_description("x" * 201)
    with pytest.raises(InputError, match="what kind of change"):
        core.run(dict(CREATE, point_type="DELETE_ALL"), FakeWindows(), NOW, PKT)
    with pytest.raises(InputError, match="Choose what to do"):
        core.run({"action": "Delete points"}, FakeWindows(), NOW, PKT)
    with pytest.raises(InputError, match="unreadable"):
        core.parse_points("{not json")


def test_create_reads_back_the_new_point():
    win = FakeWindows(points=json.dumps(json.loads(POINTS)[:2]))          # newest is 8 days old: allowed
    res = core.run(CREATE, win, NOW, PKT)
    items = dict(res.items)
    assert items["Restore point created"] == "yes" and items["Number"] == "44"
    assert items["Created"] == "2026-12-18 20:20"                         # 15:20 UTC
    assert len(win.ran) == 1 and "-EncodedCommand" in win.ran[0]


def test_skipped_point_is_detected_and_explained():
    win = FakeWindows(makes=False, out="WARNING: A new system restore point cannot be created because one has "
                                       "already been created within the past 1440 minutes.")
    res = core.run(CREATE, win, NOW, PKT)
    assert dict(res.items)["Restore point created"] == "no"
    assert "6 hours ago" in res.note and "2026-12-19 14:30" in res.note
    # a frequency of 0 (no limit) means no warning beforehand, but a missing point is still reported
    res0 = core.run(CREATE, FakeWindows(makes=False, freq=0), NOW, PKT)
    assert dict(res0.items)["Restore point created"] == "no" and "no new restore point appeared" in res0.note
    assert core.skip_reason(core.parse_points(POINTS), core.make_status(True, 1, 60), NOW, PKT) is None


def test_no_admin_or_protection_off_explains_and_runs_nothing():
    win = FakeWindows(admin=False)
    res = core.run(CREATE, win, NOW, PKT)
    assert win.ran == [] and dict(res.items)["Restore point created"] == "no"
    assert "Run as administrator" in res.note and "Checkpoint-Computer" in res.text
    off = FakeWindows(session=0)
    res = core.run(CREATE, off, NOW, PKT)
    assert off.ran == [] and "Turn on system protection" in res.note
    pol = FakeWindows(policy=1)
    assert "group policy" in core.run(CREATE, pol, NOW, PKT).note and pol.ran == []
    dry = FakeWindows()
    res = core.run(dict(CREATE, dry_run=True), dry, NOW, PKT)
    assert dry.ran == [] and dict(res.items)["Changed"] == "nothing (dry run)" and "probably skip" in res.note
    assert "administrator" in core.friendly_error("Checkpoint-Computer : Access is denied. 0x80070005")


def test_confirmation_shows_the_exact_command_and_warning():
    text = core.describe("Before HP printer driver", "MODIFY_SETTINGS",
                         core.create_script("Before HP printer driver", "MODIFY_SETTINGS"), "skip warning")
    assert "Checkpoint-Computer -Description 'Before HP printer driver' -RestorePointType 'MODIFY_SETTINGS'" in text
    assert text.endswith("Note: skip warning") and "Nothing is deleted" in text


def test_list_without_admin_and_list_errors_are_explained():
    class Denied(FakeWindows):
        def list_json(self):
            return 1, "Get-ComputerRestorePoint : Access denied"
    with pytest.raises(InputError, match="administrator rights"):
        core.run({"action": core.LIST}, Denied(admin=False), NOW, PKT)
    res = core.run({"action": core.LIST}, FakeWindows(points="[]", admin=False), NOW, PKT)
    assert "Run as administrator" in res.note and dict(res.items)["New point allowed"] == "now"
    # a new point made 25 minutes after NOW (a slow run) is shown as just made, not "in the future"
    class Slow(FakeWindows):
        def powershell(self, args):
            self.points.append({"SequenceNumber": 44, "Description": "Slow", "RestorePointType": 12,
                                "CreationTime": "20261218155500.000000-000"})       # 20:55 PKT, 25 min after NOW
            return 0, ""
    res = core.run(CREATE, Slow(points=json.dumps(json.loads(POINTS)[:2])), NOW, PKT)
    assert res.rows[0][:3] == [44, "2026-12-18 20:55", "0 min ago"]
