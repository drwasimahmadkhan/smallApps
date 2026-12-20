"""Screen Locker Timer core: decide when to lock from how long the mouse and keyboard have been idle.

app.py asks Windows for the time of the last input (GetLastInputInfo, compared with GetTickCount, both in
milliseconds that wrap round every 49.7 days) and locks with LockWorkStation, the same as pressing Win+L. Locking
closes nothing: programs and unsaved work stay open behind the lock screen.

The watcher is a small state machine, tested here with made-up idle times:
  watching --idle reaches the limit minus the warning--> warned (a beep) --idle reaches the limit--> lock
  after a lock it waits until someone uses the PC again (idle time drops), then watches again;
  any input before the limit cancels a warning.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from smallapps_win.spec import Result, fail, number

WATCH, COUNTDOWN, STOP, STATUS, NOW = ("Lock after inactivity", "Lock once after a countdown", "Stop",
                                       "Show status", "Lock now")
ACTIONS = [WATCH, COUNTDOWN, STOP, STATUS, NOW]
WAIT, WARN, LOCK = "wait", "warn", "lock"
MAX_IDLE_MIN, MAX_COUNTDOWN_MIN, MAX_WARN_S = 240, 24 * 60, 120
TICK_WRAP = 1 << 32


def idle_seconds(now_tick: int, last_input_tick: int) -> float:
    """GetTickCount() - LASTINPUTINFO.dwTime, correct across the 49.7-day wrap of the 32-bit counter."""
    return ((now_tick - last_input_tick) % TICK_WRAP) / 1000


def plan(v: dict) -> dict:
    action = v.get("action")
    if action not in ACTIONS:
        fail("Choose what to do.")
    p = {"action": action, "idle": None, "countdown": None, "warn": 0}
    if action in (WATCH, COUNTDOWN):
        p["warn"] = int(number(v.get("warn") or "0", "Warning beep (seconds before)", integer=True, minimum=0,
                               maximum=MAX_WARN_S))
    if action == WATCH:
        p["idle"] = int(number(v.get("minutes"), "Lock after (minutes without input)", integer=True, minimum=1,
                               maximum=MAX_IDLE_MIN))
        if p["warn"] >= p["idle"] * 60:
            fail("The warning must come before the lock: make it shorter than the idle time.")
    if action == COUNTDOWN:
        p["countdown"] = int(number(v.get("countdown"), "Countdown (minutes)", integer=True, minimum=1,
                                    maximum=MAX_COUNTDOWN_MIN))
        if p["warn"] >= p["countdown"] * 60:
            fail("The warning must come before the lock: make it shorter than the countdown.")
    return p


class Watcher:
    """step(idle seconds) -> 'wait', 'warn' (beep once) or 'lock' (once per time away)."""

    def __init__(self, limit_s: float, warn_s: float = 0):
        self.limit, self.warn_at = limit_s, limit_s - warn_s if warn_s else None
        self.warned = False
        self.locked = False
        self.last_idle = 0.0
        self.locks = 0

    def step(self, idle: float) -> str:
        came_back = idle < self.last_idle
        self.last_idle = idle
        if came_back:
            self.warned = False
            self.locked = False
        if self.locked:
            return WAIT
        if idle >= self.limit:
            self.locked = True
            self.locks += 1
            return LOCK
        if self.warn_at is not None and idle >= self.warn_at and not self.warned:
            self.warned = True
            return WARN
        return WAIT

    def seconds_left(self, idle: float) -> float:
        return 0.0 if self.locked else max(0.0, self.limit - idle)


def countdown_step(now: datetime, end: datetime, warn_s: int, warned: bool) -> str:
    left = (end - now).total_seconds()
    if left <= 0:
        return LOCK
    if warn_s and left <= warn_s and not warned:
        return WARN
    return WAIT


def mmss(seconds: float) -> str:
    s = max(0, int(seconds + 0.999))      # 0.2 s left still shows 0:01, never a lock "at 0:00" that has not happened
    h, rest = divmod(s, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def describe(p: dict, now: datetime) -> str:
    beep = f" A beep sounds {p['warn']} seconds before." if p["warn"] else ""
    if p["action"] == WATCH:
        return (f"Lock this PC whenever nobody has used the mouse or keyboard for {p['idle']} minute"
                f"{'s' if p['idle'] != 1 else ''}, while this app is open?{beep} Programs and unsaved work stay open "
                "behind the lock screen.")
    end = now + timedelta(minutes=p["countdown"])
    return f"Lock this PC at {end:%H:%M} ({p['countdown']} min from now), even if someone is using it?{beep}"


def status(state: dict, idle: float | None, now: datetime) -> Result:
    mode = state.get("mode")
    items = [("Running", {WATCH: "locking after inactivity", COUNTDOWN: "counting down"}.get(mode, "no"))]
    if mode == WATCH:
        w = state["watcher"]
        items.append(("Locks after", f"{state['idle']} min without input"))
        if idle is not None:
            items.append(("Idle now", mmss(idle)))
            items.append(("Locks in", "after the next time away" if w.locked else mmss(w.seconds_left(idle))))
        items.append(("Locked so far", str(w.locks)))
    elif mode == COUNTDOWN:
        items.append(("Locks at", f"{state['end']:%H:%M:%S}"))
        items.append(("Time left", mmss((state["end"] - now).total_seconds())))
    if state.get("started"):
        items.append(("Started", f"{state['started']:%H:%M}"))
    if state.get("error"):
        items.append(("Problem", state["error"]))
    return Result(items=items, note="Runs while this window is open (minimise it). Windows can also lock by itself: "
                                    "Settings > Accounts > Sign-in options, or a screen saver with 'On resume, "
                                    "display logon screen'. A video with no mouse or keyboard use counts as idle.")
