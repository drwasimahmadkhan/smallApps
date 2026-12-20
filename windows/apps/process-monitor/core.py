"""Process Monitor core: the programs using the most CPU and memory right now, and (after a confirmation in
the app) ending one by its process ID.

CPU use is measured the way Task Manager does: PowerShell reads every process's total CPU time twice, a
moment apart; CPU % = CPU seconds used in between / (seconds passed x logical processors) x 100. Memory is the
working set (RAM the process holds now). Ending a process uses Windows' taskkill; looking a PID up uses
`tasklist /fo csv /nh /fi "PID eq N"`. All parsing is here so it is tested with sample output anywhere.
"""
from __future__ import annotations

import base64
import csv
import io
import json
import re

from smallapps_win.spec import Result, fail, human_size, number

SHOW, END = "Show top processes", "End a process"
ACTIONS = [SHOW, END]
BY_CPU, BY_MEM = "CPU", "Memory"
SORTS = [BY_CPU, BY_MEM]
# Ending these crashes or locks Windows (or is refused anyway): never offered.
PROTECTED = {"system", "idle", "registry", "secure system", "memory compression", "smss.exe", "csrss.exe",
             "wininit.exe", "winlogon.exe", "services.exe", "lsass.exe", "lsaiso.exe", "svchost.exe", "dwm.exe",
             "fontdrvhost.exe", "sihost.exe"}
MAX_PID = 4_294_967_295


def script(ms: int) -> str:
    return rf"""
$ErrorActionPreference = 'SilentlyContinue'
$a = @{{}}
Get-Process | ForEach-Object {{ $a[[string]$_.Id] = $_.CPU }}
$sw = [Diagnostics.Stopwatch]::StartNew()
Start-Sleep -Milliseconds {int(ms)}
$b = @(Get-Process | Select-Object Id, ProcessName, CPU, WorkingSet64, @{{n='Title';e={{$_.MainWindowTitle}}}}, Path)
$secs = $sw.Elapsed.TotalSeconds
[ordered]@{{ cores = [Environment]::ProcessorCount; seconds = $secs; before = $a; after = $b;
  ram = (Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory }} | ConvertTo-Json -Depth 3 -Compress
"""


def powershell_args(text: str) -> list[str]:
    prefix = "$ProgressPreference='SilentlyContinue';[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding $false;"
    enc = base64.b64encode((prefix + text).encode("utf-16-le")).decode("ascii")
    return ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", enc]


def decode_console(raw: bytes) -> str:
    """UTF-8 (PowerShell is told to write it) or else the console code page (tasklist, taskkill)."""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        pass
    for enc in ("oem", "cp850"):
        try:
            return raw.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("cp437", errors="replace")


def _num(x) -> float | None:
    if isinstance(x, bool) or x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x) if x == x and abs(x) < 1e18 else None
    s = str(x).strip()
    return float(s) if re.fullmatch(r"\d+(\.\d+)?", s) else None


def load(text: str) -> dict:
    t = (text or "").strip().lstrip("\ufeff")
    if not t:
        fail("Windows returned no process list. PowerShell may be blocked on this PC.")
    try:
        data = json.loads(t)
    except ValueError:
        fail("Windows returned a process list this app could not read: " + " ".join(t.split())[:160])
    if not isinstance(data, dict):
        fail("Windows returned a process list this app could not read.")
    return data


def measure(data: dict) -> tuple[list[dict], float | None]:
    """Processes with cpu % and memory bytes, and the total RAM (or None)."""
    cores = int(_num(data.get("cores")) or 1)
    secs = _num(data.get("seconds")) or 0
    if secs <= 0:
        fail("The CPU sample took no time, so CPU use cannot be worked out. Try again.")
    before = data.get("before") if isinstance(data.get("before"), dict) else {}
    after = data.get("after")
    after = [after] if isinstance(after, dict) else after if isinstance(after, list) else []
    procs = []
    for p in after:
        if not isinstance(p, dict):
            continue
        pid = _num(p.get("Id"))
        if pid is None or pid == 0:
            continue                                   # "Idle" is free CPU time, not a program
        cpu1, cpu0 = _num(p.get("CPU")), _num(before.get(str(int(pid))))
        if cpu1 is None:
            pct = None                                 # Windows did not let us read it (needs administrator)
        else:
            used = cpu1 - (cpu0 if cpu0 is not None else 0.0)
            pct = min(100.0, max(0.0, 100.0 * used / (secs * cores)))
        procs.append({"pid": int(pid), "name": str(p.get("ProcessName") or "?"), "cpu": pct,
                      "mem": int(_num(p.get("WorkingSet64")) or 0), "title": " ".join(str(p.get("Title") or "").split()),
                      "path": str(p.get("Path") or "")})
    ram = _num(data.get("ram"))
    return procs, ram if ram and ram > 0 else None


def group(procs: list[dict]) -> list[dict]:
    out: dict[str, dict] = {}
    for p in procs:
        k = p["name"].lower()
        g = out.setdefault(k, {"pid": None, "name": p["name"], "cpu": None, "mem": 0, "title": "", "path": p["path"],
                               "count": 0})
        g["count"] += 1
        g["mem"] += p["mem"]
        if p["cpu"] is not None:
            g["cpu"] = (g["cpu"] or 0.0) + p["cpu"]
        g["title"] = g["title"] or p["title"]
    return list(out.values())


def options(v: dict) -> tuple[str, int, float]:
    how = v.get("sort") or BY_CPU
    if how not in SORTS:
        fail("Choose CPU or Memory to sort by.")
    top = int(number(str(v.get("top") or "").strip() or "15", "How many to show", integer=True, minimum=1, maximum=500))
    secs = number(str(v.get("seconds") or "").strip() or "2", "Measuring time", minimum=0.5, maximum=10)
    return how, top, secs


def top_processes(data: dict, v: dict) -> Result:
    how, top, _ = options(v)
    procs, ram = measure(data)
    if not procs:
        fail("Windows listed no processes.")
    rows_src = group(procs) if v.get("group") else procs
    key = (lambda p: (-(p["cpu"] or 0), -p["mem"])) if how == BY_CPU else (lambda p: (-p["mem"], -(p["cpu"] or 0)))
    rows_src.sort(key=key)
    total_cpu = min(100.0, sum(p["cpu"] or 0 for p in procs))
    total_mem = sum(p["mem"] for p in procs)
    rows = []
    for p in rows_src[:top]:
        cpu = "n/a (needs admin)" if p["cpu"] is None else f"{p['cpu']:.1f}%"
        mem = human_size(p["mem"]) + (f" ({100 * p['mem'] / ram:.1f}% of RAM)" if ram else "")
        first = str(p["count"]) if v.get("group") else str(p["pid"])
        rows.append([first, p["name"], cpu, mem, p["title"] or p["path"]])
    hog = max(procs, key=lambda p: p["cpu"] or 0)
    big = max(procs, key=lambda p: p["mem"])
    items = [("CPU in use", f"{total_cpu:.0f}%"),
             ("Memory held by processes", human_size(total_mem) + (f" of {human_size(ram)}" if ram else "")),
             ("Busiest", f"{hog['name']} ({hog['cpu'] or 0:.1f}% CPU)"),
             ("Largest", f"{big['name']} ({human_size(big['mem'])})"),
             ("Processes", str(len(procs)))]
    note = ("CPU % is a share of the whole processor (all cores), as in Task Manager. Memory is the working set. "
            "Processes of other users show n/a for CPU unless the app runs as administrator.")
    return Result(items=items, columns=["Count" if v.get("group") else "PID", "Name", "CPU", "Memory",
                                        "Window / path"], rows=rows, note=note)


def parse_tasklist(text: str) -> list[tuple[str, int]]:
    """(image name, PID) rows from `tasklist /fo csv /nh` (any language; the 'no tasks' message is skipped)."""
    out = []
    for rec in csv.reader(io.StringIO(str(text or ""))):
        if len(rec) >= 2 and re.fullmatch(r"\d{1,10}", rec[1].strip()):
            out.append((rec[0].strip(), int(rec[1])))
    return out


def lookup_args(pid: int) -> list[str]:
    return ["tasklist", "/fo", "csv", "/nh", "/fi", f"PID eq {pid}"]


def pid_of(v: dict) -> int:
    t = str(v.get("pid") or "").strip()
    if not t:
        fail("Type the PID (process ID) to end. Run 'Show top processes' first to see it.")
    return int(number(t, "PID", integer=True, minimum=1, maximum=MAX_PID))


def kill_args(pid: int, tree: bool, force: bool) -> list[str]:
    return ["taskkill", "/PID", str(pid)] + (["/T"] if tree else []) + (["/F"] if force else [])


def find(runner, pid: int) -> str | None:
    code, out, _ = runner(lookup_args(pid))
    hits = [n for n, p in parse_tasklist(out) if p == pid]
    return hits[0] if hits else None


def check_end(v: dict, runner, self_pid: int) -> tuple[int, str, list[str]]:
    """(pid, process name, taskkill arguments) once the PID is checked; refused kindly when not allowed."""
    pid = pid_of(v)
    if pid == self_pid:
        fail("That PID is this app itself.")
    if pid == 4:
        fail("PID 4 is Windows itself (System) and cannot be ended.")
    name = find(runner, pid)
    if name is None:
        fail(f"No running process has PID {pid}. It may have closed already; run 'Show top processes' again.")
    if name.lower() in PROTECTED:
        fail(f"{name} (PID {pid}) is part of Windows; ending it would crash or lock the PC, so this app will not.")
    return pid, name, kill_args(pid, bool(v.get("tree")), bool(v.get("force")))


def confirm_text(v: dict, runner, self_pid: int) -> str | None:
    if v.get("action") != END or v.get("dry_run"):
        return None
    pid, name, args = check_end(v, runner, self_pid)
    how = "forcefully (unsaved work in it is lost)" if v.get("force") else "by asking it to close"
    return (f"End {name} (PID {pid}) {how}" + (" together with the programs it started" if v.get("tree") else "")
            + f"?\n\nCommand: {' '.join(args)}")


def end_process(v: dict, runner, self_pid: int) -> Result:
    pid, name, args = check_end(v, runner, self_pid)
    cmd = " ".join(args)
    if v.get("dry_run"):
        return Result(items=[("Dry run", "nothing was ended"), ("Would end", f"{name} (PID {pid})"),
                             ("Command", cmd)], note="Untick 'Dry run' to end it (you will be asked first).")
    code, out, err = runner(args)
    said = " ".join(f"{out} {err}".split())[:300]
    if code != 0:
        hint = (" Windows refused: this needs administrator rights, or the program is protected. Run the app as "
                "administrator and try again." if re.search(r"denied|zugriff|accès|acceso", said, re.I) or code == 1
                else "")
        fail(f"Could not end {name} (PID {pid}), taskkill code {code}.{hint} {said}".strip())
    still = find(runner, pid) is not None
    state = ("still running: it may be asking to save work; tick 'Force' to end it anyway" if still
             else "ended")
    return Result(items=[("Process", f"{name} (PID {pid})"), ("Result", state), ("Command", cmd)],
                  note=said or "Done.")


def run(v: dict, runner, self_pid: int = 0) -> Result:
    """runner(args) -> (exit code, stdout, stderr)."""
    action = v.get("action") or SHOW
    if action not in ACTIONS:
        fail("Choose what to do.")
    if action == END:
        return end_process(v, runner, self_pid)
    _, _, secs = options(v)
    code, out, err = runner(powershell_args(script(int(secs * 1000))))
    if code != 0 and not (out or "").strip():
        fail("PowerShell could not list the processes. " + " ".join(str(err or "").split())[:200])
    return top_processes(load(out), v)
