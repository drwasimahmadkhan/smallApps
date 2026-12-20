"""Print Queue Manager core: list the print jobs waiting on every printer, spot stuck ones, cancel them, and
reset the print spooler when a job will not go away.

Jobs come from Win32_PrintJob (PowerShell Get-CimInstance, as JSON): Name "<printer>, <job id>", Document,
Owner, TotalPages, PagesPrinted, Size, TimeSubmitted, StatusMask. StatusMask is Windows' JOB_STATUS bit set,
the same in every language:
  1 paused, 2 error, 4 deleting, 8 spooling, 16 printing, 32 printer offline, 64 out of paper, 128 printed,
  256 deleted, 512 blocked, 1024 needs attention, 2048 restarting
A job counts as stuck when it has waited longer than the minutes you set, or Windows marks it with an error,
offline, out of paper, blocked or needs-attention bit.
Jobs are cancelled with Remove-CimInstance (your own jobs need no special rights; other people's jobs need an
administrator). When a job is stuck in "Deleting", the usual fix is resetting the spooler: stop the Print Spooler
service, delete the spool files (*.SPL and *.SHD) in %SystemRoot%\\System32\\spool\\PRINTERS, start the service.
That cancels every job on every printer and needs administrator rights; the app asks first and can show the
plan without doing it.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone

from smallapps_win.spec import Result, fail, number

LIST, CANCEL_ONE, CANCEL_PRINTER, CANCEL_STUCK, RESET = (
    "List print jobs", "Cancel one job", "Cancel all jobs on a printer", "Cancel stuck jobs (all printers)",
    "Reset the print spooler (clears every job)")
ACTIONS = [LIST, CANCEL_ONE, CANCEL_PRINTER, CANCEL_STUCK, RESET]
BITS = [(1, "Paused"), (2, "Error"), (4, "Deleting"), (8, "Spooling"), (16, "Printing"), (32, "Printer offline"),
        (64, "Out of paper"), (128, "Printed"), (256, "Deleted"), (512, "Blocked"), (1024, "Needs attention"),
        (2048, "Restarting")]
TROUBLE = 2 | 32 | 64 | 512 | 1024
SPOOL_SUFFIXES = (".spl", ".shd")
MAX_MINUTES = 7 * 24 * 60
MAX_TEXT = 260
WAIT_SECONDS = 30
GONE = "already gone"      # what tools.cancel reports for a job that printed or was cancelled meanwhile


@dataclass
class Job:
    printer: str
    job_id: int
    document: str
    owner: str
    pages: int
    printed: int
    size: int
    submitted: datetime | None
    mask: int

    @property
    def wmi_name(self) -> str:
        return f"{self.printer}, {self.job_id}"

    @property
    def status(self) -> str:
        words = [w for b, w in BITS if self.mask & b]
        return ", ".join(words) if words else "Waiting"

    def minutes(self, now: datetime) -> float | None:
        return (now - self.submitted).total_seconds() / 60 if self.submitted else None

    def stuck(self, now: datetime, limit: float) -> bool:
        m = self.minutes(now)
        return bool(self.mask & TROUBLE) or (m is not None and m > limit)


def _int(v) -> int:
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else 0


def parse_time(text) -> datetime | None:
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?Z", str(text or "").strip())
    if not m:
        return None
    try:
        return datetime(*(int(g) for g in m.groups()), tzinfo=timezone.utc)
    except ValueError:
        return None


def parse_jobs(text: str) -> list[Job]:
    t = str(text or "").strip().lstrip("\ufeff")
    if not t:
        return []
    try:
        data = json.loads(t)
    except json.JSONDecodeError:
        fail("Windows gave an unreadable job list. Try again.")
    if isinstance(data, dict) and "value" in data and "Count" in data:
        data = data["value"]
    if isinstance(data, dict):
        data = [data]
    out = []
    for d in data if isinstance(data, list) else []:
        if not isinstance(d, dict):
            continue
        m = re.fullmatch(r"(.*), (\d+)", str(d.get("Name") or "").strip())
        if not m:
            continue
        out.append(Job(m[1], int(m[2]), " ".join(str(d.get("Document") or "").split()) or "(no name)",
                       str(d.get("Owner") or ""), _int(d.get("TotalPages")), _int(d.get("PagesPrinted")),
                       _int(d.get("Size")), parse_time(d.get("TimeSubmitted")), _int(d.get("StatusMask"))))
    return sorted(out, key=lambda j: (j.printer.lower(), j.submitted or datetime.max.replace(tzinfo=timezone.utc),
                                      j.job_id))


def size_text(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n / 1024 / 1024:.1f} MB"


def wait_text(minutes: float | None) -> str:
    if minutes is None:
        return "?"
    m = int(max(0, minutes))
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60} min" if m < 2880 else f"{m // 1440} days"


def stuck_minutes(v: dict) -> float:
    return number(str(v.get("minutes") or "").strip() or "30", "Call a job stuck after (minutes)", minimum=1,
                  maximum=MAX_MINUTES)


def printer_name(jobs: list[Job], typed) -> str:
    t = " ".join(str(typed or "").split())
    if not t:
        fail("Type the printer's name (as in the Printer column).")
    if len(t) > MAX_TEXT:
        fail(f"A printer name has at most {MAX_TEXT} characters.")
    names = sorted({j.printer for j in jobs}, key=str.lower)
    exact = [n for n in names if n.lower() == t.lower()]
    if exact:
        return exact[0]
    part = [n for n in names if t.lower() in n.lower()]
    if len(part) == 1:
        return part[0]
    if part:
        fail(f"\"{t}\" matches {len(part)} printers ({', '.join(part[:4])}). Type more of the name.")
    fail(f"No jobs are waiting on a printer called \"{t}\".")


def targets(v: dict, jobs: list[Job], now: datetime) -> list[Job]:
    """The jobs an action would cancel (an empty list for list and reset)."""
    action = v.get("action") or LIST
    if action not in ACTIONS:
        fail("Choose what to do.")
    if action == CANCEL_ONE:
        raw = str(v.get("job") or "").strip()
        if not raw:
            fail("Type the job's ID (the Job ID column of the list).")
        job_id = number(raw, "Job ID", minimum=1, maximum=2 ** 31 - 1, integer=True)
        hits = [j for j in jobs if j.job_id == job_id]
        if str(v.get("printer") or "").strip():
            p = printer_name(jobs, v.get("printer"))
            hits = [j for j in hits if j.printer == p]
        if not hits:
            fail(f"There is no job {job_id} waiting now (it may have printed already). List the jobs again.")
        if len(hits) > 1:
            fail(f"Job {job_id} exists on {len(hits)} printers. Also type the printer's name.")
        return hits
    if action == CANCEL_PRINTER:
        p = printer_name(jobs, v.get("printer"))
        return [j for j in jobs if j.printer == p]
    if action == CANCEL_STUCK:
        limit = stuck_minutes(v)
        return [j for j in jobs if j.stuck(now, limit)]
    return []


def describe(v: dict, jobs: list[Job], now: datetime) -> str | None:
    action = v.get("action") or LIST
    if action == RESET:
        return ("Reset the print spooler?\n\nThis stops the Print Spooler service, deletes the waiting spool "
                f"files of ALL {len(jobs)} job(s) on every printer, and starts the service again. Documents being "
                "printed now will have to be printed again. It needs administrator rights.")
    picked = targets(v, jobs, now)
    if not picked:
        return None
    lines = [f"- {j.printer}: job {j.job_id} \"{j.document}\" ({j.owner or 'unknown owner'})" for j in picked[:12]]
    more = f"\n...and {len(picked) - 12} more" if len(picked) > 12 else ""
    return f"Cancel {len(picked)} print job(s)?\n\n" + "\n".join(lines) + more + "\n\nCancelled jobs cannot be " \
        "brought back; the documents would have to be printed again."


def list_result(jobs: list[Job], now: datetime, limit: float) -> Result:
    rows = [[j.printer, j.job_id, j.document, j.owner, j.status, f"{j.printed}/{j.pages}" if j.pages else "?",
             size_text(j.size), wait_text(j.minutes(now)), "STUCK" if j.stuck(now, limit) else ""] for j in jobs]
    stuck = [j for j in jobs if j.stuck(now, limit)]
    printers = sorted({j.printer for j in jobs}, key=str.lower)
    items = [("Jobs waiting", str(len(jobs))),
             ("Printers with jobs", ", ".join(printers) or "none"),
             ("Stuck jobs", str(len(stuck))),
             ("Oldest job", wait_text(max((j.minutes(now) for j in jobs if j.submitted), default=None))
              if any(j.submitted for j in jobs) else "-")]
    note = ("No print jobs are waiting." if not jobs else
            f"A job is called stuck after {limit:g} minutes, or when Windows marks it with an error, offline, out "
            "of paper or needs attention. Cancel it, or if it stays in 'Deleting', reset the print spooler.")
    return Result(items=items, columns=["Printer", "Job ID", "Document", "Owner", "Status", "Pages printed",
                                        "Size", "Waiting", "Stuck?"], rows=rows, note=note)


def spool_plan(names: list[str]) -> tuple[list[str], list[str]]:
    """(spool files to delete, other files left alone) in the PRINTERS folder."""
    delete = sorted((n for n in names if n.lower().endswith(SPOOL_SUFFIXES)), key=str.lower)
    keep = sorted((n for n in names if not n.lower().endswith(SPOOL_SUFFIXES)), key=str.lower)
    return delete, keep


def parse_state(text: str) -> int | None:
    """State code from 'sc query' (any language: the fixed number and word, e.g. '4  RUNNING')."""
    m = re.search(r"\b([1-7])\s+(STOPPED|START_PENDING|STOP_PENDING|RUNNING|CONTINUE_PENDING|PAUSE_PENDING|PAUSED)\b",
                  str(text or ""))
    return int(m[1]) if m else None


def reset(tools, dry_run: bool, jobs: list[Job]) -> Result:
    names = tools.spool_files()
    delete, keep = spool_plan(names)
    plan = [("Jobs that will be cleared", str(len(jobs))), ("Spool files to delete", str(len(delete))),
            ("Steps", "sc.exe stop Spooler; delete *.SPL and *.SHD in spool\\PRINTERS; sc.exe start Spooler")]
    if dry_run:
        return Result(items=plan + [("Changed", "nothing (dry run)")], columns=["Spool file", "Plan"],
                      rows=[[n, "delete"] for n in delete] + [[n, "leave (not a spool file)"] for n in keep],
                      note="Dry run: nothing was stopped or deleted.")
    if not tools.is_admin():
        fail("Resetting the spooler needs administrator rights. Close the app, right-click it, choose "
             "'Run as administrator' and try again.")
    code, out = tools.sc(["sc.exe", "stop", "Spooler"])
    if code not in (0, 1062):          # 1062: it was not running
        fail(f"The Print Spooler service did not stop (sc.exe code {code}). Nothing was deleted.")
    state = None
    for _ in range(WAIT_SECONDS):
        state = parse_state(tools.sc(["sc.exe", "query", "Spooler"])[1])
        if state == 1:
            break
        tools.wait(1)
    if state != 1:
        fail(f"The Print Spooler service did not stop within {WAIT_SECONDS} seconds. Nothing was deleted; "
             "try again or restart the PC.")
    rows, failed = [], 0
    for n in delete:
        err = tools.delete_spool(n)
        rows.append([n, "deleted" if not err else f"NOT deleted: {err}"])
        failed += bool(err)
    rows += [[n, "left alone (not a spool file)"] for n in keep]
    code, out = tools.sc(["sc.exe", "start", "Spooler"])
    started = code in (0, 1056)
    items = [("Spool files deleted", f"{len(delete) - failed} of {len(delete)}"),
             ("Print Spooler", "started again" if started else f"did NOT start (sc.exe code {code})"),
             ("Jobs cleared", str(len(jobs)))]
    note = "Print the documents you still need again."
    if failed:
        note = "Some spool files could not be deleted (see the table); restart the PC and try again. " + note
    if not started:
        note = ("The Print Spooler did not start again: start it in Service Manager or restart the PC, or "
                "nothing will print. ") + note
    return Result(items=items, columns=["Spool file", "Result"], rows=rows, note=note)


def run(v: dict, tools, now: datetime) -> Result:
    """tools: jobs_json() -> text; cancel(names) -> {name: error or ''}; spool_files() -> [names];
    delete_spool(name) -> error or ''; sc(args) -> (code, text); wait(s); is_admin() -> bool."""
    action = v.get("action") or LIST
    if action not in ACTIONS:
        fail("Choose what to do.")
    limit = stuck_minutes(v)
    jobs = parse_jobs(tools.jobs_json())
    if action == LIST:
        return list_result(jobs, now, limit)
    if action == RESET:
        return reset(tools, bool(v.get("dry_run")), jobs)
    if not jobs:
        fail("No print jobs are waiting, so there is nothing to cancel.")
    picked = targets(v, jobs, now)
    if not picked:
        return Result(items=[("Jobs cancelled", "0"), ("Jobs waiting", str(len(jobs)))],
                      note=f"No job is stuck (none older than {limit:g} minutes or marked with an error).")
    if v.get("dry_run"):
        return Result(items=[("Would cancel", str(len(picked))), ("Changed", "nothing (dry run)")],
                      columns=["Printer", "Job ID", "Document", "Owner", "Status"],
                      rows=[[j.printer, j.job_id, j.document, j.owner, j.status] for j in picked],
                      note="Dry run: nothing was cancelled.")
    results = tools.cancel([j.wmi_name for j in picked])
    rows, bad, gone = [], 0, 0
    for j in picked:
        err = results.get(j.wmi_name, "no answer from Windows")
        if err == GONE:
            rows.append([j.printer, j.job_id, j.document, "already gone (printed or cancelled meanwhile)"])
            gone += 1
            continue
        if err and re.search(r"access|denied|0x80041003|0x80070005", err, re.IGNORECASE):
            err = "access denied (another user's job: run the app as administrator)"
        bad += bool(err)
        rows.append([j.printer, j.job_id, j.document, "cancelled" if not err else f"NOT cancelled: {err}"])
    done = len(picked) - bad - gone
    items = [("Jobs cancelled", f"{done} of {len(picked)}"),
             ("Already gone before cancelling", str(gone)),
             ("Jobs still waiting", str(len(jobs) - done - gone))]
    note = ("If a cancelled job still shows as 'Deleting' after a minute, use 'Reset the print spooler'."
            if not bad else "Some jobs could not be cancelled (see the table).")
    return Result(items=items, columns=["Printer", "Job ID", "Document", "Result"], rows=rows, note=note)
