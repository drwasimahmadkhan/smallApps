"""Webcam Usage Monitor core: which apps used the camera (and microphone), when, and whether one is using it now.

Windows 10 (version 1903 and later) and Windows 11 record, for every app that asks for the camera or the
microphone, the last time it started and stopped using it. The same record feeds the camera icon in the
taskbar and Settings > Privacy & security > Camera > "Recent activity". It is kept in the registry under
  HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\CapabilityAccessManager\\ConsentStore\\webcam      (this user)
  HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\CapabilityAccessManager\\ConsentStore\\webcam      (the PC)
(and ...\\microphone for the microphone). Each Store app has a subkey named after its package
(Microsoft.WindowsCamera_8wekyb3d8bbwe); each desktop program has one under NonPackaged named after its .exe
path with '#' in place of '\\' (C:#Program Files#Zoom#bin#Zoom.exe). The values are
  LastUsedTimeStart, LastUsedTimeStop   REG_QWORD, Windows FILETIME (100-nanosecond steps since 1601-01-01 UTC)
  Value                                 "Allow" or "Deny" (the app's permission)
A start without a later stop means the app is using the device right now (or was cut off before it could
record the stop, e.g. by a crash or power cut).
Windows keeps only the LAST use of each app, not a full history, and this app says so.
"""
from __future__ import annotations

import ntpath
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from smallapps_win.spec import Result, fail, number

CAMERA, MIC, BOTH = "Camera", "Microphone", "Camera and microphone"
DEVICES = [CAMERA, MIC, BOTH]
STORES = {CAMERA: "webcam", MIC: "microphone"}
STORE_NAMES = {v: k for k, v in STORES.items()}
THIS_USER, WHOLE_PC = "This user", "Whole PC"
EPOCH_1601 = datetime(1601, 1, 1, tzinfo=timezone.utc)
MAX_FILETIME = 2650467743999999999      # 9999-12-31 23:59:59.9999999 UTC; anything above is garbage
MAX_DAYS = 3650
MAX_SEARCH = 200
STALE_HOURS = 24          # a start with no stop older than this is more likely a crash than a live use
# A few Store apps whose package names do not say what they are.
FRIENDLY = {
    "microsoft.windowscamera": "Camera (Windows)",
    "microsoft.windowssoundrecorder": "Sound Recorder (Windows)",
    "msteams": "Microsoft Teams",
    "microsoftteams": "Microsoft Teams (classic)",
    "microsoft.skypeapp": "Skype",
    "microsoft.windowscommunicationsapps": "Mail and Calendar",
    "microsoft.windows.cortana": "Cortana",
    "5319275a.whatsappdesktop": "WhatsApp",
    "microsoft.yourphone": "Phone Link",
    "microsoft.windowsstore": "Microsoft Store",
}


@dataclass
class Use:
    device: str            # Camera / Microphone
    scope: str             # This user / Whole PC
    app: str               # friendly name
    where: str             # .exe path or package name
    start: datetime | None  # UTC
    stop: datetime | None   # UTC
    permission: str        # Allowed / Denied / ''

    @property
    def in_use(self) -> bool:
        return self.start is not None and (self.stop is None or self.stop < self.start)

    @property
    def last(self) -> datetime | None:
        """Most recent moment we know the app had the device."""
        if self.start is None:
            return None
        return self.start if self.in_use else max(self.start, self.stop)


def filetime(value) -> datetime | None:
    """A Windows FILETIME number -> UTC datetime; None for 0, missing, negative or impossible values."""
    if isinstance(value, bool) or not isinstance(value, int):
        try:
            value = int(str(value).strip(), 0)
        except (TypeError, ValueError):
            return None
    if value <= 0 or value > MAX_FILETIME:
        return None
    return EPOCH_1601 + timedelta(microseconds=value // 10)


def app_name(key: str) -> tuple[str, str]:
    """(friendly name, where) from the subkey name under the consent store."""
    k = str(key or "").strip().strip("\\")
    if k.lower().startswith("nonpackaged\\"):
        path = k.split("\\", 1)[1].replace("#", "\\")
        base = ntpath.basename(path) or path
        return base, path
    package = k.split("\\")[-1]
    family = re.sub(r"_[a-z0-9]{13}$", "", package, flags=re.IGNORECASE)   # publisher id: 13 characters
    return FRIENDLY.get(family.lower(), family), package


def permission(value) -> str:
    v = str(value or "").strip().lower()
    return {"allow": "Allowed", "deny": "Denied", "prompt": "Asks first"}.get(v, "")


def parse(records: list[dict]) -> tuple[list[Use], dict]:
    """records: {"store": "webcam"|"microphone", "scope": ..., "key": subkey ('' for the store itself),
    "values": {name: data}}. Returns (uses, {(store, scope): "Allowed"/"Denied"/"" for the store switch})."""
    uses, switches = [], {}
    for r in records or []:
        if not isinstance(r, dict):
            continue
        store = str(r.get("store") or "").lower()
        if store not in STORE_NAMES:
            continue
        vals = r.get("values") if isinstance(r.get("values"), dict) else {}
        key = str(r.get("key") or "")
        scope = r.get("scope") or THIS_USER
        if not key.strip("\\"):
            switches[(store, scope)] = permission(vals.get("Value"))
            continue
        if key.strip("\\").lower() == "nonpackaged":
            continue
        start, stop = filetime(vals.get("LastUsedTimeStart")), filetime(vals.get("LastUsedTimeStop"))
        name, where = app_name(key)
        uses.append(Use(STORE_NAMES[store], scope, name, where, start, stop, permission(vals.get("Value"))))
    return uses, switches


def duration(seconds: float) -> str:
    s = int(max(0, seconds))
    if s < 60:
        return f"{s} s"
    m, s = divmod(s, 60)
    if m < 60:
        return f"{m} min {s} s" if s else f"{m} min"
    h, m = divmod(m, 60)
    if h < 48:
        return f"{h} h {m} min"
    d, h = divmod(h, 24)
    return f"{d} days {h} h"


def ago(t: datetime, now: datetime) -> str:
    secs = (now - t).total_seconds()
    if secs < -60:
        return "in the future (PC clock was changed?)"
    if secs < 60:
        return "just now"
    return duration(secs) + " ago"


def show_time(t: datetime | None, to_local) -> str:
    return to_local(t).strftime("%Y-%m-%d %H:%M:%S") if t else ""


def run(v: dict, records: list[dict], now: datetime, to_local=None) -> Result:
    """now: aware UTC datetime. to_local: UTC datetime -> local datetime (default: keep UTC)."""
    to_local = to_local or (lambda d: d)
    device = v.get("device") or CAMERA
    if device not in DEVICES:
        fail("Choose Camera, Microphone or both.")
    days = number(str(v.get("days") or "").strip() or "0", "Only uses in the last (days)",
                  minimum=0, maximum=MAX_DAYS, integer=True)
    search = " ".join(str(v.get("search") or "").split()).lower()
    if len(search) > MAX_SEARCH:
        fail(f"The search can have at most {MAX_SEARCH} characters.")
    wanted = {CAMERA, MIC} if device == BOTH else {device}
    uses, switches = parse(records)
    if not uses and not switches:
        fail("Windows has no camera or microphone records here. They exist on Windows 10 (version 1903 or "
             "later) and Windows 11.")
    since = now - timedelta(days=days) if days else None
    shown = []
    for u in uses:
        if u.device not in wanted:
            continue
        if search and search not in u.app.lower() and search not in u.where.lower():
            continue
        if u.start is None and not v.get("never_used"):
            continue
        if since and u.start is not None and not u.in_use and u.last < since:
            continue
        shown.append(u)
    oldest = datetime.min.replace(tzinfo=timezone.utc)
    shown.sort(key=lambda u: (u.in_use, u.last or oldest), reverse=True)
    now_using = [u for u in shown if u.in_use]
    rows = []
    for u in shown:
        if u.start is None:
            status, length = "Never used (permission only)", ""
        elif u.in_use:
            recent = (now - u.start) <= timedelta(hours=STALE_HOURS)
            status = "IN USE NOW" if recent else "Started, no stop recorded (in use for a long time, or cut off)"
            length = "for " + duration((now - u.start).total_seconds()) if recent else ""
        else:
            status, length = "Used " + ago(u.last, now), duration((u.stop - u.start).total_seconds())
        rows.append([u.device, u.app, show_time(u.start, to_local), show_time(u.stop if not u.in_use else None,
                     to_local), length, status, u.permission or "-", u.scope, u.where])
    used = [u for u in shown if u.start is not None]
    latest = max(used, key=lambda u: u.last) if used else None

    def switch(store):
        s = switches.get((store, THIS_USER)) or switches.get((store, WHOLE_PC))
        return s or "not set (Windows default: allowed)"

    live = [u for u in now_using if now - u.start <= timedelta(hours=STALE_HOURS)]
    items = [("In use right now", ", ".join(f"{u.app} ({u.device.lower()})" for u in live) or "nothing"),
             ("Apps listed", str(len(shown))),
             ("Most recent use", f"{latest.app} ({latest.device.lower()}), {show_time(latest.last, to_local)}, "
                                 f"{ago(latest.last, now)}" if latest else "none in this period")]
    for d in sorted(wanted):
        items.append((f"{d} access for apps", switch(STORES[d])))
    note = ("Windows keeps only the last start and stop of each app, not every use. Desktop programs show their "
            ".exe path, Store apps their package name; a website using the camera shows as the browser. "
            "A start with no stop means the app has the device now, or it was cut off (crash, power cut) "
            "before Windows recorded the stop.")
    if not shown:
        note = "No app matches. " + note
    return Result(items=items, columns=["Device", "App", "Last started", "Last stopped", "Length",
                                        "Status", "Permission", "Recorded for", "Program or package"],
                  rows=rows, note=note)
