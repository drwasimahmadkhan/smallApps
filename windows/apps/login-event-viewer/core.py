"""Login Event Viewer core: recent sign-ins, failed sign-in attempts and sign-outs on this PC.

Read from Windows' event logs with "wevtutil qe ... /f:xml" (fields are read by name, so any language works):
  Security log (needs administrator rights)
    4624 an account signed in      4625 a sign-in FAILED      4647 an account signed out
    with the logon type (2 at the keyboard, 3 from the network, 7 unlock, 10 Remote Desktop, 11 cached...),
    the source address or computer, and for failures the reason code (0xC000006A wrong password...)
  System log, when the app is not run as administrator (fewer details)
    Winlogon 7001 sign-in, 7002 sign-out, with the account's SID turned into its name by Windows
Windows' own background accounts (SYSTEM, LOCAL SERVICE, DWM-1, UMFD-0, computer accounts ending in $)
are hidden unless "Everything" is chosen. Logon type names and failure codes are from Microsoft's
documentation of events 4624 and 4625. Times are shown in the PC's time zone.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone, tzinfo

from smallapps_win.spec import Result, fail, number

PEOPLE, FAILED, EVERYTHING = "Sign-ins by people", "Failed sign-ins only", "Everything (including Windows accounts)"
SHOWS = [PEOPLE, FAILED, EVERYTHING]
MAX_DAYS, MAX_EVENTS = 90, 5000
ALERT_FAILURES = 5
NS = "{http://schemas.microsoft.com/win/2004/08/events/event}"
LOGON_TYPES = {
    "0": "Windows startup", "2": "At the keyboard", "3": "From the network (shared folder or printer)",
    "4": "Scheduled task", "5": "Service", "7": "Unlocked the screen",
    "8": "From the network (plain-text password)", "9": "Run as with other network credentials",
    "10": "Remote Desktop", "11": "At the keyboard, offline (cached password)",
    "12": "Remote Desktop (cached password)", "13": "Unlock (cached password)",
}
FAILURE_CODES = {
    "0XC000006A": "wrong password", "0XC0000064": "no such user name", "0XC000006D": "wrong user name or password",
    "0XC000006E": "account restriction", "0XC000006F": "outside allowed sign-in hours",
    "0XC0000070": "not allowed from this computer", "0XC0000071": "password expired",
    "0XC0000072": "account disabled", "0XC0000193": "account expired", "0XC0000224": "must change password first",
    "0XC0000234": "account locked out", "0XC000015B": "this kind of sign-in is not allowed for the account",
    "0XC0000133": "the clocks of the two computers differ too much", "0XC000005E": "no sign-in server available",
    "0XC0000413": "blocked by an authentication firewall",
}
SYSTEM_ACCOUNTS = {"system", "local service", "network service", "anonymous logon", "-", ""}


@dataclass
class Logon:
    time: datetime          # UTC
    result: str             # Signed in, FAILED, Signed out
    account: str
    how: str
    source: str
    reason: str
    program: str
    windows_account: bool


def security_query(days: int) -> str:
    ms = int(days) * 86_400_000
    return ("*[System[(EventID=4624 or EventID=4625 or EventID=4647) and "
            f"TimeCreated[timediff(@SystemTime) <= {ms}]]]")


def winlogon_query(days: int) -> str:
    ms = int(days) * 86_400_000
    return ("*[System[Provider[@Name='Microsoft-Windows-Winlogon'] and (EventID=7001 or EventID=7002) and "
            f"TimeCreated[timediff(@SystemTime) <= {ms}]]]")


def parse_time(text: str) -> datetime | None:
    m = re.match(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?Z?$", str(text or "").strip())
    if not m:
        return None
    t = datetime.strptime(m[1], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    return t + timedelta(microseconds=int((m[2] or "0")[:6].ljust(6, "0")))


def _events(xml_text: str):
    t = str(xml_text or "").strip().lstrip("\ufeff")
    if not t:
        return []
    if not t.startswith("<Events"):
        t = "<Events>" + t + "</Events>"
    try:
        root = ET.fromstring(t)
    except ET.ParseError:
        fail("Windows gave an unreadable event list. Try again.")
    out = []
    for ev in root.iter(NS + "Event"):
        sysn = ev.find(NS + "System")
        if sysn is None:
            continue
        eid, tc = sysn.find(NS + "EventID"), sysn.find(NS + "TimeCreated")
        if eid is None or tc is None or not (eid.text or "").strip().isdigit():
            continue
        when = parse_time(tc.get("SystemTime"))
        if when is None:
            continue
        data = {d.get("Name"): (d.text or "").strip() for d in ev.iter(NS + "Data") if d.get("Name")}
        out.append((int(eid.text), when, data))
    return out


def is_windows_account(name: str) -> bool:
    n = name.split("\\")[-1].strip().lower()
    return n in SYSTEM_ACCOUNTS or n.endswith("$") or n.startswith(("dwm-", "umfd-"))


def account_name(domain: str, user: str) -> str:
    d, u = (domain or "").strip(), (user or "").strip()
    return f"{d}\\{u}" if d and d != "-" and u else (u or "?")


def source(data: dict) -> str:
    ip = data.get("IpAddress", "").strip()
    ws = data.get("WorkstationName", "").strip()
    if ip in ("-", "", "::1", "127.0.0.1"):
        ip = "this PC" if ip in ("::1", "127.0.0.1") else ""
    ws = "" if ws == "-" else ws
    return " / ".join(x for x in (ip, ws) if x) or "this PC"


def failure_reason(data: dict) -> str:
    sub = data.get("SubStatus", "").upper()
    st = data.get("Status", "").upper()
    for code in (sub, st):
        if code in FAILURE_CODES:
            return FAILURE_CODES[code]
    code = sub if sub not in ("", "0X0", "0X00000000") else st
    return f"code {code}" if code else "unknown"


def parse_security(xml_text: str) -> list[Logon]:
    out = []
    for eid, when, d in _events(xml_text):
        if eid not in (4624, 4625, 4647):
            continue
        acc = account_name(d.get("TargetDomainName", ""), d.get("TargetUserName", ""))
        lt = d.get("LogonType", "")
        how = LOGON_TYPES.get(lt, f"logon type {lt}" if lt else "")
        prog = d.get("ProcessName", "")
        prog = "" if prog in ("-", "") else prog.split("\\")[-1]
        if eid == 4624:
            out.append(Logon(when, "Signed in", acc, how, source(d), "", prog,
                             is_windows_account(acc) or lt in ("0", "4", "5")))
        elif eid == 4625:
            out.append(Logon(when, "FAILED", acc, how, source(d), failure_reason(d), prog, is_windows_account(acc)))
        else:
            out.append(Logon(when, "Signed out", acc, "", "this PC", "", "", is_windows_account(acc)))
    return out


def parse_winlogon(xml_text: str, names: dict[str, str]) -> list[Logon]:
    out = []
    for eid, when, d in _events(xml_text):
        if eid not in (7001, 7002):
            continue
        sid = d.get("UserSid", "")
        acc = names.get(sid) or sid or "?"
        out.append(Logon(when, "Signed in" if eid == 7001 else "Signed out", acc,
                         "At the keyboard or Remote Desktop" if eid == 7001 else "", "this PC", "", "",
                         is_windows_account(acc)))
    return out


def sids(xml_text: str) -> list[str]:
    """The account SIDs in the Winlogon events, for Windows to turn into names (only S-1-... forms)."""
    found = []
    for _, _, d in _events(xml_text):
        s = d.get("UserSid", "")
        if re.fullmatch(r"S-1(-\d+){1,15}", s) and s not in found:
            found.append(s)
    return found


def collapse(logons: list[Logon]) -> list[Logon]:
    """Windows writes two 'signed in' events (normal and elevated) when an administrator signs in: keep one."""
    out: list[Logon] = []
    for x in sorted(logons, key=lambda x: x.time):
        prev = out[-1] if out else None
        if prev and x.result == prev.result == "Signed in" and (x.account, x.how, x.source) == \
                (prev.account, prev.how, prev.source) and (x.time - prev.time).total_seconds() <= 2:
            continue
        out.append(x)
    return out


def fmt(t: datetime, tz: tzinfo) -> str:
    return t.astimezone(tz).strftime("%a %d %b %Y %H:%M:%S")


def run(v: dict, now: datetime, tz: tzinfo, security_xml: str | None, winlogon_xml: str = "",
        names: dict[str, str] | None = None) -> Result:
    """security_xml is None when the Security log could not be read (not administrator)."""
    days = int(number(v.get("days"), "Days back", integer=True, minimum=1, maximum=MAX_DAYS))
    show = v.get("show")
    if show not in SHOWS:
        fail("Choose which sign-ins to show.")
    who = " ".join(str(v.get("account") or "").split()).lower()
    if len(who) > 100:
        fail("The account name is too long.")
    full = security_xml is not None
    read = len(_events(security_xml if full else winlogon_xml))
    logs = collapse(parse_security(security_xml) if full else parse_winlogon(winlogon_xml, names or {}))
    since = now - timedelta(days=days)
    logs = [x for x in logs if x.time >= since]
    if show != EVERYTHING:
        logs = [x for x in logs if not x.windows_account]
    if who:
        logs = [x for x in logs if who in x.account.lower()]
    if show == FAILED:
        if not full:
            fail("Failed sign-ins are in the Security log, which only an administrator can read. Close the app, "
                 "right-click it and choose 'Run as administrator'.")
        logs = [x for x in logs if x.result == "FAILED"]
    ins = [x for x in logs if x.result == "Signed in"]
    bad = [x for x in logs if x.result == "FAILED"]
    items = [("Sign-ins", str(len(ins))), ("Failed sign-ins", str(len(bad)) if full else "needs administrator"),
             ("Accounts", ", ".join(sorted({x.account for x in ins})) or "none")]
    if ins:
        last = ins[-1]
        items.append(("Last sign-in", f"{last.account}, {fmt(last.time, tz)}" + (f" ({last.how})" if last.how else "")))
    remote = [x for x in ins if x.how in (LOGON_TYPES["10"], LOGON_TYPES["12"]) or x.how.startswith("From the network")]
    if full:
        items.append(("Remote or network sign-ins", str(len(remote))))
    attempts = Counter((x.account, x.source) for x in bad)
    alerts = [f"{n} failed for {a} from {s}" for (a, s), n in attempts.most_common() if n >= ALERT_FAILURES]
    if alerts:
        items.append(("Look into", "; ".join(alerts[:3])))
    rows = [[fmt(x.time, tz), x.result, x.account, x.how, x.source, x.reason, x.program] for x in reversed(logs)]
    note = []
    if not full:
        note.append("Not run as administrator: showing sign-ins and sign-outs from the System log only. Run as "
                    "administrator to see failed attempts, Remote Desktop and network sign-ins with their source.")
    if alerts:
        note.append("Many failed attempts from one place can mean someone is guessing a password; use a strong "
                    "password and turn off Remote Desktop if you do not use it.")
    if read >= MAX_EVENTS:
        note.append(f"Only the newest {MAX_EVENTS:,} events were read; choose fewer days to see all of them.")
    if not rows:
        note.append("No sign-ins match for these days (the log may have been cleared or may only keep recent events).")
    return Result(items=items, columns=["Time", "Result", "Account", "How", "From", "Reason", "Program"], rows=rows,
                  note=" ".join(note))
