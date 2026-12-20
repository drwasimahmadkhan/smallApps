from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
PKT = timezone(timedelta(hours=5))
NOW = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)
NS = 'xmlns="http://schemas.microsoft.com/win/2004/08/events/event"'


def ev(eid, utc, **data):
    d = "".join(f"<Data Name='{k}'>{v}</Data>" for k, v in data.items())
    return (f"<Event {NS}><System><Provider Name='Microsoft-Windows-Security-Auditing'/><EventID>{eid}</EventID>"
            f"<TimeCreated SystemTime='{utc}'/></System><EventData>{d}</EventData></Event>")


def ok(utc, user, lt, ip="-", ws="-", domain="DESKTOP-PK", proc="C:\\Windows\\System32\\svchost.exe"):
    return ev(4624, utc, TargetUserName=user, TargetDomainName=domain, LogonType=lt, IpAddress=ip,
              WorkstationName=ws, ProcessName=proc)


def bad(utc, user, ip, sub="0xc000006a"):
    return ev(4625, utc, TargetUserName=user, TargetDomainName="", LogonType="10", IpAddress=ip,
              WorkstationName="-", Status="0xc000006d", SubStatus=sub, ProcessName="-")


SECURITY = "<Events>" + "".join([
    ok("2026-12-17T03:00:00.1000000Z", "Ayesha", "2", proc="C:\\Windows\\System32\\svchost.exe"),
    ok("2026-12-17T03:00:01.0000000Z", "Ayesha", "2"),                          # the elevated twin: shown once
    ok("2026-12-17T03:00:02.0000000Z", "SYSTEM", "5", domain="NT AUTHORITY"),   # Windows' own: hidden
    ok("2026-12-17T03:00:03.0000000Z", "DWM-1", "2", domain="Window Manager"),
    ok("2026-12-17T05:30:00.0000000Z", "Ayesha", "7"),
    ok("2026-12-17T06:00:00.0000000Z", "bilal", "10", ip="192.168.1.20", ws="BILAL-LAPTOP"),
    ok("2026-12-17T06:10:00.0000000Z", "DESKTOP-PK$", "3", ip="::1"),
    *[bad(f"2026-12-17T07:0{i}:00.0000000Z", "administrator", "203.0.113.9") for i in range(6)],
    bad("2026-12-17T07:30:00.0000000Z", "ayesha", "192.168.1.20", sub="0xc0000234"),
    ev(4647, "2026-12-17T08:00:00.0000000Z", TargetUserName="Ayesha", TargetDomainName="DESKTOP-PK"),
    ok("2026-12-01T03:00:00.0000000Z", "oldvisit", "2"),                       # older than 7 days
]) + "</Events>"

WINLOGON = "<Events>" + "".join(
    f"<Event {NS}><System><Provider Name='Microsoft-Windows-Winlogon'/><EventID>{eid}</EventID>"
    f"<TimeCreated SystemTime='{t}'/></System><EventData><Data Name='TSId'>1</Data>"
    f"<Data Name='UserSid'>{sid}</Data></EventData></Event>"
    for eid, t, sid in [(7001, "2026-12-17T03:00:05.0000000Z", "S-1-5-21-1111-2222-3333-1001"),
                        (7002, "2026-12-17T08:00:00.0000000Z", "S-1-5-21-1111-2222-3333-1001"),
                        (7001, "2026-12-17T09:00:00.0000000Z", "S-1-5-21-1111-2222-3333-1002")]) + "</Events>"


def run(**v):
    base = {"days": "7", "show": core.PEOPLE, "account": ""}
    base.update(v)
    return core.run(base, NOW, PKT, SECURITY)


def test_people_sign_ins_counted_without_windows_accounts_or_twins():
    res = run()
    items = dict(res.items)
    # Ayesha at the keyboard, Ayesha unlock, bilal by Remote Desktop
    assert items["Sign-ins"] == "3"
    assert items["Failed sign-ins"] == "7"
    assert items["Accounts"] == "DESKTOP-PK\\Ayesha, DESKTOP-PK\\bilal"
    assert items["Last sign-in"] == "DESKTOP-PK\\bilal, Thu 17 Dec 2026 11:00:00 (Remote Desktop)"
    assert items["Remote or network sign-ins"] == "1"
    rdp = next(r for r in res.rows if r[2] == "DESKTOP-PK\\bilal")
    assert rdp[4] == "192.168.1.20 / BILAL-LAPTOP"


def test_failed_sign_ins_reasons_and_guessing_alert():
    res = run(show=core.FAILED)
    assert len(res.rows) == 7
    assert res.rows[0][5] == "account locked out"
    assert res.rows[-1][5] == "wrong password"
    assert dict(res.items)["Look into"] == "6 failed for administrator from 203.0.113.9"
    assert "guessing a password" in res.note


def test_everything_and_account_filter():
    every = run(show=core.EVERYTHING)
    assert any(r[2] == "NT AUTHORITY\\SYSTEM" for r in every.rows)
    assert not any(r[2] == "DESKTOP-PK\\oldvisit" for r in every.rows)   # outside 7 days
    only = run(account="ayesha")
    assert {r[1] for r in only.rows} == {"Signed in", "FAILED", "Signed out"}
    assert core.failure_reason({"Status": "0xc000006d", "SubStatus": "0x0"}) == "wrong user name or password"


def test_without_admin_the_system_log_is_used_with_names_from_windows():
    assert core.sids(WINLOGON) == ["S-1-5-21-1111-2222-3333-1001", "S-1-5-21-1111-2222-3333-1002"]
    names = {"S-1-5-21-1111-2222-3333-1001": "DESKTOP-PK\\Ayesha"}
    res = core.run({"days": "1", "show": core.PEOPLE}, NOW, PKT, None, WINLOGON, names)
    assert [r[1:3] for r in res.rows] == [["Signed in", "S-1-5-21-1111-2222-3333-1002"],
                                          ["Signed out", "DESKTOP-PK\\Ayesha"], ["Signed in", "DESKTOP-PK\\Ayesha"]]
    assert dict(res.items)["Failed sign-ins"] == "needs administrator"
    assert "Run as administrator" in res.note
    with pytest.raises(InputError, match="administrator"):
        core.run({"days": "1", "show": core.FAILED}, NOW, PKT, None, WINLOGON, names)


@pytest.mark.parametrize("v", [{"days": "0"}, {"days": "91"}, {"days": "seven"}, {"show": "All of it"},
                               {"account": "x" * 101}])
def test_bad_input_is_refused(v):
    with pytest.raises(InputError):
        run(**v)


def test_unreadable_log_and_empty_result():
    with pytest.raises(InputError, match="unreadable"):
        core.run({"days": "7", "show": core.PEOPLE}, NOW, PKT, "<Events><Event")
    res = core.run({"days": "7", "show": core.PEOPLE}, NOW, PKT, "")
    assert res.rows == [] and "No sign-ins match" in res.note
