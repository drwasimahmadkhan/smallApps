"""Printer Manager core: the printers on this PC, which one is the default, their state and their queues;
set the default printer, print a test page or open a printer's queue window.

Windows' own records are read through PowerShell (Get-CimInstance, returned as JSON):
  Win32_Printer    Name, Default, WorkOffline, PrinterStatus, DetectedErrorState, PortName, DriverName,
                   Shared, Network
  Win32_PrintJob   Name ("<printer name>, <job id>"), Document, TotalPages, Size, TimeSubmitted
Codes, from Microsoft's Win32_Printer documentation:
  PrinterStatus        1 other, 2 unknown, 3 idle, 4 printing, 5 warming up, 6 stopped printing, 7 offline
  DetectedErrorState   0 unknown, 1 other, 2 no error, 3 low paper, 4 no paper, 5 low toner, 6 no toner,
                       7 door open, 8 jammed, 9 offline, 10 service requested, 11 output bin full
Since Windows 10 version 1511, "Let Windows manage my default printer" makes Windows pick the default (the last
one used at the current location). It is off when HKCU\\Software\\Microsoft\\Windows NT\\CurrentVersion\\Windows
has LegacyDefaultPrinterMode = 1. A default set while it is on can be changed back by Windows, so the app offers
to turn it off (a setting of this user; no administrator rights needed).
Changing the default and printing a test page are done with Win32_Printer's SetDefaultPrinter and
PrintTestPage methods; "Open queue window" runs Windows' own printui.dll queue window.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

from smallapps_win.spec import Result, fail, number

LIST, DEFAULT, TEST, QUEUE = ("List printers", "Make it the default printer", "Print a test page",
                              "Open its queue window")
ACTIONS = [LIST, DEFAULT, TEST, QUEUE]
STATUS = {1: "Other", 2: "Unknown", 3: "Ready", 4: "Printing", 5: "Warming up", 6: "Stopped printing",
          7: "Offline"}
ERROR_STATE = {3: "Low paper", 4: "Out of paper", 5: "Low toner or ink", 6: "Out of toner or ink",
               7: "Door open", 8: "Paper jam", 9: "Offline", 10: "Needs service", 11: "Output tray full"}
METHOD_CODES = {5: "Access denied. Try running the app as administrator.",
                1801: "Windows no longer has a printer by that name. List the printers again.",
                1930: "The printer's driver does not allow this. Reinstall the printer's driver."}
VIRTUAL_PORTS = {"portprompt:", "nul:", "file:"}
VIRTUAL_DRIVERS = ("microsoft print to pdf", "microsoft xps document writer", "onenote", "adobe pdf",
                   "pdfcreator", "pdf24", "cutepdf")
MAX_NAME = 260
STUCK_MINUTES = 30


@dataclass
class Job:
    printer: str
    job_id: int
    document: str
    pages: int
    size: int
    submitted: datetime | None


@dataclass
class Printer:
    name: str
    default: bool
    offline_setting: bool
    status: int
    error: int
    port: str
    driver: str
    shared: bool
    network: bool
    jobs: list[Job] = field(default_factory=list)

    @property
    def virtual(self) -> bool:
        d = self.driver.lower()
        return self.port.lower() in VIRTUAL_PORTS or any(v in d for v in VIRTUAL_DRIVERS)

    @property
    def state(self) -> str:
        if self.offline_setting:
            return "Offline ('Use printer offline' is on)"
        if self.status == 7 or self.error == 9:
            return "Offline"
        if self.error in ERROR_STATE:
            return ERROR_STATE[self.error]
        return STATUS.get(self.status, "Unknown")

    @property
    def problem(self) -> bool:
        return self.offline_setting or self.status in (6, 7) or self.error in ERROR_STATE


def _int(v, default=0) -> int:
    return v if isinstance(v, int) and not isinstance(v, bool) else default


def _list(x):
    if isinstance(x, dict) and "value" in x and "Count" in x:   # Windows PowerShell 5.1 array wrapper
        x = x["value"]
    if isinstance(x, dict):
        return [x]
    return [d for d in x if isinstance(d, dict)] if isinstance(x, list) else []


def parse_time(text) -> datetime | None:
    s = str(text or "").strip()
    m = re.fullmatch(r"/Date\((-?\d+)\)/", s)
    if m:
        try:
            return datetime.fromtimestamp(int(m[1]) / 1000, timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?Z", s)
    if not m:
        return None
    try:
        return datetime(*(int(g) for g in m.groups()), tzinfo=timezone.utc)
    except ValueError:
        return None


def split_job_name(name: str) -> tuple[str, int] | None:
    """'HP LaserJet, 12' -> ('HP LaserJet', 12). The printer name itself may contain commas."""
    m = re.fullmatch(r"(.*), (\d+)", str(name or "").strip())
    return (m[1], int(m[2])) if m else None


def parse(text: str) -> list[Printer]:
    t = str(text or "").strip().lstrip("\ufeff")
    if not t:
        return []
    try:
        data = json.loads(t)
    except json.JSONDecodeError:
        fail("Windows gave an unreadable printer list. Try again.")
    if not isinstance(data, dict):
        fail("Windows gave an unreadable printer list. Try again.")
    printers = []
    for d in _list(data.get("printers")):
        name = str(d.get("Name") or "").strip()
        if not name:
            continue
        printers.append(Printer(name, d.get("Default") is True, d.get("WorkOffline") is True,
                                _int(d.get("PrinterStatus"), 2), _int(d.get("DetectedErrorState")),
                                str(d.get("PortName") or ""), str(d.get("DriverName") or ""),
                                d.get("Shared") is True, d.get("Network") is True))
    by_name = {p.name.lower(): p for p in printers}
    for d in _list(data.get("jobs")):
        parts = split_job_name(d.get("Name"))
        if not parts or parts[0].lower() not in by_name:
            continue
        p = by_name[parts[0].lower()]
        p.jobs.append(Job(p.name, parts[1], " ".join(str(d.get("Document") or "").split()) or "(no name)",
                          max(0, _int(d.get("TotalPages"))), max(0, _int(d.get("Size"))),
                          parse_time(d.get("TimeSubmitted"))))
    return printers


def age_text(minutes: float) -> str:
    m = int(max(0, minutes))
    if m < 60:
        return f"{m} min"
    if m < 48 * 60:
        return f"{m // 60} h {m % 60} min"
    return f"{m // 1440} days"


def pick(printers: list[Printer], typed) -> Printer:
    t = " ".join(str(typed or "").split())
    if not t:
        fail("Type the printer: its number in the list or its name. Use 'List printers' to see them.")
    if len(t) > MAX_NAME:
        fail(f"A printer name has at most {MAX_NAME} characters.")
    if re.fullmatch(r"\d+", t):
        n = number(t, "Printer number", minimum=1, integer=True)
        if n > len(printers):
            fail(f"There are only {len(printers)} printers. Use 'List printers' to see their numbers.")
        return ordered(printers)[n - 1]
    exact = [p for p in printers if p.name.lower() == t.lower()]
    if exact:
        return exact[0]
    part = [p for p in printers if t.lower() in p.name.lower()]
    if len(part) == 1:
        return part[0]
    if part:
        fail(f"\"{t}\" matches {len(part)} printers ({', '.join(p.name for p in part[:4])}). Type more of the name "
             "or its number.")
    fail(f"There is no printer called \"{t}\". Use 'List printers' to see them.")


def ordered(printers: list[Printer]) -> list[Printer]:
    """The list order: the default printer first, then by name (numbers in the list follow this order)."""
    return sorted(printers, key=lambda p: (not p.default, p.name.lower()))


def kind(p: Printer) -> str:
    if p.virtual:
        return "Saves a file (no paper)"
    if p.port.lower() == "shrfax:" or "fax" in p.driver.lower():
        return "Fax"
    if p.network:
        return "Network" + (", shared" if p.shared else "")
    return "This PC" + (", shared" if p.shared else "")


def describe(action: str, p: Printer, manage_off: bool, windows_manages: bool) -> str | None:
    if action == DEFAULT:
        q = f"Make \"{p.name}\" the default printer?"
        if manage_off and windows_manages:
            q += ("\n\nThis also turns off 'Let Windows manage my default printer' for your account, so Windows "
                  "keeps your choice.")
        return q
    if action == TEST:
        return f"Print a Windows test page on \"{p.name}\"? It uses one sheet of paper."
    return None


def list_result(printers: list[Printer], now: datetime, windows_manages: bool | None) -> Result:
    rows = []
    for i, p in enumerate(ordered(printers), 1):
        jobs = len(p.jobs)
        oldest = min((j.submitted for j in p.jobs if j.submitted), default=None)
        wait = age_text((now - oldest).total_seconds() / 60) if oldest else ""
        rows.append([i, p.name + (" (default)" if p.default else ""), p.state, jobs,
                     sum(j.pages for j in p.jobs), wait, kind(p), p.port, p.driver])
    default = next((p for p in printers if p.default), None)
    jobs = sum(len(p.jobs) for p in printers)
    stuck = [p for p in printers if any(j.submitted and (now - j.submitted).total_seconds() > STUCK_MINUTES * 60
                                        for j in p.jobs)]
    manage = {True: "On (Windows picks the last printer you used)", False: "Off (your choice stays)",
              None: "Not known"}[windows_manages]
    items = [("Default printer", default.name if default else "none set"),
             ("Let Windows manage my default printer", manage),
             ("Printers", str(len(printers))),
             ("Jobs waiting in queues", str(jobs)),
             ("Printers with a problem", ", ".join(f"{p.name}: {p.state}" for p in printers if p.problem) or "none")]
    note = []
    if default and default.virtual:
        note.append(f"The default printer \"{default.name}\" only saves files; documents will not come out on "
                    "paper unless you pick another printer.")
    if stuck:
        note.append(f"Jobs have waited over {STUCK_MINUTES} minutes on: {', '.join(p.name for p in stuck)}. "
                    "Print Queue Manager can clear them.")
    note.append("The state is what the printer's driver tells Windows; many printers say Ready even when "
                "switched off. To act on a printer, choose an action and type its number or name.")
    return Result(items=items, columns=["#", "Printer", "State", "Jobs", "Pages", "Oldest job waiting", "Kind",
                                        "Port", "Driver"], rows=rows, note=" ".join(note))


def run(v: dict, tools, now: datetime) -> Result:
    """tools: list_json() -> text; windows_manages() -> bool | None; set_default(name) -> code;
    stop_windows_managing(); test_page(name) -> code; open_queue(name)."""
    action = v.get("action") or LIST
    if action not in ACTIONS:
        fail("Choose what to do.")
    printers = parse(tools.list_json())
    if not printers:
        fail("Windows lists no printers. Add one in Settings > Bluetooth & devices > Printers & scanners.")
    manages = tools.windows_manages()
    if action == LIST:
        return list_result(printers, now, manages)
    p = pick(printers, v.get("printer"))
    if action == QUEUE:
        if '"' in p.name:
            fail("This printer's name has a quotation mark, so its queue window cannot be opened from here. "
                 "Open it from Settings > Printers & scanners.")
        tools.open_queue(p.name)
        return Result(items=[("Opened the queue window of", p.name), ("Jobs waiting", str(len(p.jobs))),
                             ("State", p.state)],
                      note="Windows' own queue window is open: right-click a job there to pause or cancel it.")
    if action == TEST:
        code = tools.test_page(p.name)
        if code:
            fail(f"Windows could not print a test page on {p.name}: " + METHOD_CODES.get(code, f"error {code}."))
        return Result(items=[("Test page sent to", p.name), ("State", p.state),
                             ("Jobs now waiting", str(len(p.jobs) + 1))],
                      note="If nothing comes out, check that the printer is on, has paper and is connected.")
    turned_off = False
    if v.get("stop_auto") and manages:
        tools.stop_windows_managing()
        turned_off = True
    code = tools.set_default(p.name)
    if code:
        fail(f"Windows could not make {p.name} the default printer: " + METHOD_CODES.get(code, f"error {code}."))
    old = next((x.name for x in printers if x.default), "none")
    items = [("Default printer now", p.name), ("Before", old),
             ("Let Windows manage my default printer", "Turned off" if turned_off else
              ("Still on" if manages else "Off"))]
    note = ""
    if manages and not turned_off:
        note = ("'Let Windows manage my default printer' is still on, so Windows may switch the default back to "
                "the last printer you use. Tick the option to turn it off.")
    if p.virtual:
        note = (note + " " if note else "") + f"{p.name} only saves files; nothing will print on paper by default."
    return Result(items=items, note=note)
