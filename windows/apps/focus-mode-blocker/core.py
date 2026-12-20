"""Focus Mode Blocker core: block distracting sites for a period through the Windows hosts file, touching only
a block of lines this app writes and marks.

Blocking adds, at the end of the hosts file:

    # >>> smallApps Focus Mode Blocker: start (this app adds and removes the lines up to the end mark)
    # blocked until 2026-12-17 17:30
    0.0.0.0 facebook.com
    :: facebook.com
    ...
    # <<< smallApps Focus Mode Blocker: end

0.0.0.0 (IPv4) and :: (IPv6) are addresses that lead nowhere, so the browser cannot reach the site. Every other
line of the file is kept exactly as it was. Unblock removes only that block, and refuses if a line inside it is
not one this app writes (so a line you added there by hand is never deleted) or if the marks are damaged.
Before every change a backup copy of the whole file is written next to it.

Honest limits: changing the hosts file needs "Run as administrator". The hosts file has no wildcards, so each
name is blocked on its own (the app adds the www. and m. forms; other subdomains need their own line). Browsers
keep their own DNS cache, and a browser set to use its own secure DNS (DNS over HTTPS) may not read the hosts
file: restart the browser, and switch that setting off if a site still opens. The block is lifted at the end of
the period only while the timer window is open; otherwise it stays until you press Unblock (the status says when
the time is up). Apps on your phone are not affected.
"""
from __future__ import annotations

import ipaddress
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

from smallapps_win.live import Display, LiveView, Tick, clock, parse_time_of_day
from smallapps_win.spec import Result, fail, number

STATUS, PREVIEW, BLOCK, UNBLOCK = "Show status", "Preview the block (change nothing)", "Block for the period", \
    "Unblock now"
ACTIONS = [STATUS, PREVIEW, BLOCK, UNBLOCK]
START = "# >>> smallApps Focus Mode Blocker: start (this app adds and removes the lines up to the end mark)"
END = "# <<< smallApps Focus Mode Blocker: end"
UNTIL = "# blocked until "
SINKS = ("0.0.0.0", "::")
LISTS = {
    "(only the sites typed above)": [],
    "Social media": ["facebook.com", "instagram.com", "tiktok.com", "x.com", "twitter.com", "snapchat.com",
                     "reddit.com", "pinterest.com"],
    "Video and streaming": ["youtube.com", "netflix.com", "twitch.tv", "dailymotion.com"],
    "Social media and video": [],
}
LISTS["Social media and video"] = LISTS["Social media"] + LISTS["Video and streaming"]
MAX_SITES = 60
MAX_FILE = 5 * 1024 * 1024
_LABEL = re.compile(r"(?!-)[a-z0-9-]{1,63}(?<!-)")
NEVER = {"localhost", "localhost.localdomain", "windowsupdate.com", "microsoft.com", "update.microsoft.com"}


# ---------- reading the hosts file ----------

@dataclass
class Hosts:
    path: Path
    raw: bytes
    lines: list[str]
    newline: str
    encoding: str
    start: int = -1          # index of our start line, -1 when there is no block
    end: int = -1
    until: datetime | None = None
    sites: list[str] = field(default_factory=list)

    @property
    def blocked(self) -> bool:
        return self.start >= 0

    def text(self, lines: list[str] | None = None) -> str:
        ls = self.lines if lines is None else lines
        return (self.newline.join(ls) + self.newline) if ls else ""


def hosts_path(value) -> Path:
    t = str(value or "").strip().strip('"')
    if not t:
        fail("Choose the hosts file (on Windows: C:\\Windows\\System32\\drivers\\etc\\hosts).")
    p = Path(t)
    if p.is_dir():
        p = p / "hosts"
    if not p.is_file():
        fail(f"There is no hosts file at {p}.")
    return p


def ours(line: str) -> bool:
    """A line this app writes inside its block."""
    s = line.strip()
    if s.startswith(UNTIL):
        return True
    parts = s.split()
    return len(parts) == 2 and parts[0] in SINKS and valid_name(parts[1])


def read(path: Path) -> Hosts:
    try:
        if path.stat().st_size > MAX_FILE:
            fail(f"{path} is larger than 5 MB, which is far too big for a hosts file.")
        raw = path.read_bytes()
    except PermissionError:
        fail(f"{path} could not be read: permission denied.")
    except OSError as e:
        fail(f"{path} could not be read ({e.strerror or e}).")
    if b"\x00" in raw[:4096]:
        fail(f"{path.name} is not a text file, so it is not a hosts file.")
    if raw.startswith(b"\xef\xbb\xbf"):
        text, enc = raw[3:].decode("utf-8", errors="replace"), "utf-8-sig"
    else:
        try:
            text, enc = raw.decode("utf-8"), "utf-8"
        except UnicodeDecodeError:
            text, enc = raw.decode("cp1252", errors="replace"), "cp1252"
    newline = "\r\n" if "\r\n" in text or (not text.strip() and os.name == "nt") else "\n"
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    h = Hosts(path, raw, lines, newline, enc)
    starts = [i for i, l in enumerate(lines) if l.strip() == START]
    ends = [i for i, l in enumerate(lines) if l.strip() == END]
    if not starts and not ends:
        return h
    if len(starts) != 1 or len(ends) != 1 or ends[0] < starts[0]:
        fail(f"The Focus Mode lines in {path} are damaged (the start and end marks do not pair up), so this app "
             "will not change the file. Open it in Notepad as administrator and remove the lines between the "
             "marks yourself, or copy one of the backups (hosts.backup-...) back.")
    h.start, h.end = starts[0], ends[0]
    for l in lines[h.start + 1:h.end]:
        s = l.strip()
        if s.startswith(UNTIL):
            try:
                h.until = datetime.strptime(s[len(UNTIL):].strip(), "%Y-%m-%d %H:%M")
            except ValueError:
                h.until = None
        else:
            parts = s.split()
            if len(parts) == 2 and parts[0] == SINKS[0]:
                h.sites.append(parts[1])
    return h


def foreign_lines(h: Hosts) -> list[tuple[int, str]]:
    """Lines inside our block that this app did not write: (line number, text)."""
    return [(i + 1, l) for i, l in enumerate(h.lines[h.start + 1:h.end], h.start + 1)
            if l.strip() and not ours(l)] if h.blocked else []


# ---------- what to block ----------

def valid_name(name: str) -> bool:
    if not name or len(name) > 253 or "." not in name:
        return False
    return all(_LABEL.fullmatch(p) for p in name.split("."))


def host_of(text: str) -> str:
    """'https://www.Facebook.com/home?x=1' -> 'www.facebook.com'."""
    n = re.sub(r"^[a-z][a-z0-9+.-]*://", "", text.strip(), flags=re.IGNORECASE)
    n = re.split(r"[/?#]", n, maxsplit=1)[0]
    n = n.rsplit("@", 1)[-1]
    n = re.sub(r":\d+$", "", n)
    return n.lower().rstrip(".")


def sites(text, preset: str) -> list[str]:
    """The base names to block (www./m. stripped), from typed names or addresses and a ready list."""
    if preset not in LISTS:
        fail("Choose a ready list, or (only the sites typed above).")
    out: list[str] = []
    for part in re.split(r"[\s,;]+", str(text or "")) + LISTS[preset]:
        if not part:
            continue
        n = host_of(part)
        try:
            ipaddress.ip_address(n)
            fail(f"\"{part}\" is an IP address. Type the site's name, like youtube.com.")
        except ValueError:
            pass
        if not valid_name(n):
            fail(f"\"{part}\" is not a site name. Type names like youtube.com or paste the web address.")
        for pre in ("www.", "m."):
            if n.startswith(pre) and n.count(".") >= 2:
                n = n[len(pre):]
        if n in NEVER or n.endswith(".microsoft.com") or n.endswith(".windowsupdate.com"):
            fail(f"{n} is not blocked: Windows needs it for updates and sign-in.")
        if n not in out:
            out.append(n)
    if not out:
        fail("Type the sites to block (like youtube.com), or choose a ready list.")
    if len(out) > MAX_SITES:
        fail(f"Block at most {MAX_SITES} sites at a time.")
    return out


def names_for(site: str) -> list[str]:
    """facebook.com -> facebook.com, www.facebook.com, m.facebook.com (a sub-site like web.site.com stays alone)."""
    if site.count(".") == 1 or re.fullmatch(r"[a-z0-9-]+\.(com|net|org|edu|gov|co|ac)\.[a-z]{2}", site):
        return [site, f"www.{site}", f"m.{site}"]
    return [site]


def until_time(v: dict, now: datetime) -> datetime:
    """The end of the block: a time of day (the next time it comes round) or a number of minutes from now."""
    at = str(v.get("until") or "").strip()
    if at:
        h, m = parse_time_of_day(at, "Block until")
        end = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if end <= now:
            end += timedelta(days=1)
    else:
        mins = int(number(v.get("minutes"), "Block for (minutes)", integer=True, minimum=5, maximum=720))
        end = (now + timedelta(minutes=mins)).replace(second=0, microsecond=0)
        if end < now + timedelta(minutes=mins):
            end += timedelta(minutes=1)   # never shorter than asked: round the end up to the next minute
    if end - now > timedelta(hours=12, minutes=1):
        fail("Block for at most 12 hours at a time.")
    return end


def block_lines(names: list[str], end: datetime) -> list[str]:
    lines = [START, f"{UNTIL}{end:%Y-%m-%d %H:%M}"]
    for s in names:
        for n in names_for(s):
            lines += [f"0.0.0.0 {n}", f":: {n}"]
    return lines + [END]


def elsewhere(h: Hosts, names: list[str]) -> list[str]:
    """Names that already have an active line outside our block (Windows uses the first line for a name)."""
    wanted = {n for s in names for n in names_for(s)}
    out = []
    for i, l in enumerate(h.lines):
        if h.blocked and h.start <= i <= h.end:
            continue
        body = l.split("#", 1)[0].split()
        for n in body[1:]:
            if n.lower() in wanted:
                out.append(f"{n.lower()} (line {i + 1}: {' '.join(body)})")
    return out


def new_lines(h: Hosts, block: list[str] | None) -> list[str]:
    """The file's lines with our block replaced by `block` (None removes it); nothing else changes."""
    if h.blocked:
        foreign = foreign_lines(h)
        if foreign:
            no, text = foreign[0]
            fail(f"Line {no} inside the Focus Mode block (\"{text.strip()[:60]}\") was not written by this app, so the "
                 "block is left as it is. Move that line above the start mark (Notepad as administrator), then "
                 "try again.")
        lines = h.lines[:h.start] + h.lines[h.end + 1:]
        if h.start > 0 and not lines[h.start - 1].strip() and (h.start == len(lines) or not lines[h.start].strip()):
            del lines[h.start - 1]     # the blank line this app put before its block
    else:
        lines = list(h.lines)
    if block:
        if lines and lines[-1].strip():
            lines.append("")
        lines += block
    return lines


# ---------- saving ----------

def backup_path(path: Path, now: datetime) -> Path:
    base = path.with_name(f"{path.name}.backup-{now:%Y%m%d-%H%M%S}")
    p, n = base, 2
    while p.exists():
        p = base.with_name(f"{base.name}-{n}")
        n += 1
    return p


def save(h: Hosts, lines: list[str], now: datetime) -> Path:
    """Back up the file as it was, check nobody changed it since it was read, then write the new text."""
    enc = "utf-8" if h.encoding == "utf-8-sig" else h.encoding
    try:
        data = h.text(lines).encode(enc)
    except UnicodeEncodeError:
        fail("The new text cannot be saved in this file's character set. Nothing was changed.")
    if h.encoding == "utf-8-sig":
        data = b"\xef\xbb\xbf" + data
    bak = backup_path(h.path, now)
    try:
        with open(bak, "xb") as f:
            f.write(h.raw)
    except PermissionError:
        fail("Windows lets only administrators change the hosts file. Close this app, right-click it, choose "
             "'Run as administrator' and try again. Nothing was changed.")
    except OSError as e:
        fail(f"The backup copy could not be written ({e.strerror or e}), so nothing was changed.")
    try:
        same = h.path.read_bytes() == h.raw
    except OSError:
        same = False
    if not same:
        fail("The hosts file was changed by another program since it was read. Run again. Nothing was changed.")
    try:
        with open(h.path, "r+b") as f:
            f.write(data)
            f.truncate()
            f.flush()
            os.fsync(f.fileno())
    except PermissionError:
        fail("Windows did not allow the hosts file to be changed. Run this app as administrator; if it still fails, "
             f"your antivirus may be guarding the file. The backup is at {bak}.")
    except OSError as e:
        try:
            h.path.write_bytes(h.raw)
        except OSError:
            fail(f"Writing failed ({e.strerror or e}). Copy {bak} back over the hosts file to restore it.")
        fail(f"Writing failed ({e.strerror or e}); the file was put back as it was.")
    return bak


def unblock(path: Path, now: datetime) -> tuple[bool, str]:
    """Remove this app's block. (changed, message). Nothing is written when there is no block."""
    h = read(path)
    if not h.blocked:
        return False, "No sites are blocked by this app."
    lines = new_lines(h, None)
    bak = save(h, lines, now)
    return True, f"Unblocked {len(h.sites)} site name(s). Backup of the old file: {bak.name}"


# ---------- the form ----------

def describe(h: Hosts, now: datetime) -> list[tuple[str, str]]:
    if not h.blocked:
        return [("Status", "nothing blocked by this app")]
    if h.until is None:
        left = "no end time recorded"
    elif h.until <= now:
        left = f"time was up at {h.until:%H:%M} on {h.until:%d %b} — press Unblock now"
    else:
        left = f"{clock((h.until - now).total_seconds())} left (until {h.until:%H:%M})"
    return [("Status", f"{len(h.sites)} site names blocked"), ("Time", left)]


def confirm_text(v: dict, now: datetime) -> str | None:
    action = v.get("action")
    if action not in (BLOCK, UNBLOCK):
        return None
    h = read(hosts_path(v.get("path")))
    if action == UNBLOCK:
        if not h.blocked:
            return None
        new_lines(h, None)            # refuses here, before asking, when the block holds a line it did not write
        n = h.end - h.start + 1
        return (f"Remove the {n} lines this app added to {h.path} (from its start mark to its end mark)?\n\n"
                "A backup copy is saved first. Windows asks for administrator rights.")
    end = until_time(v, now)
    block = block_lines(sites(v.get("sites"), v.get("preset", next(iter(LISTS)))), end)
    new_lines(h, block)
    shown = block[:14] + ([f"... and {len(block) - 15} more lines", block[-1]] if len(block) > 15 else block[14:])
    replace = f" (this replaces the {h.end - h.start + 1} lines of the block that is there now)" if h.blocked else ""
    return (f"Add these {len(block)} lines to the end of {h.path}{replace}?\n\n" + "\n".join(shown) +
            f"\n\nSites stay blocked until {end:%H:%M} ({end:%d %b}). A backup copy is saved first. Windows asks for "
            "administrator rights.")


def run(v: dict, now: datetime) -> Result:
    action = v.get("action")
    if action not in ACTIONS:
        fail("Choose what to do.")
    path = hosts_path(v.get("path"))
    h = read(path)
    if action == STATUS:
        rows = [[s, "0.0.0.0 and ::"] for s in h.sites]
        items = describe(h, now) + [("Hosts file", str(path)), ("Backups", str(len(list(path.parent.glob(
            path.name + ".backup-*")))))]
        return Result(items=items, columns=["Blocked name", "Points to"], rows=rows,
                      note="" if h.blocked else "Type the sites and choose 'Block for the period'.")
    if action == UNBLOCK:
        changed, msg = unblock(path, now)
        return Result(items=[("Result", "unblocked" if changed else "nothing to unblock"), ("Details", msg),
                             ("Hosts file", str(path))],
                      note="Restart the browser if a site still does not open." if changed else "")
    names = sites(v.get("sites"), v.get("preset", next(iter(LISTS))))
    end = until_time(v, now)
    block = block_lines(names, end)
    lines = new_lines(h, block)
    clash = elsewhere(h, names)
    rows = [[s, ", ".join(names_for(s))] for s in names]
    items = [("Sites", str(len(names))), ("Lines added", str(len(block))), ("Blocked until", f"{end:%Y-%m-%d %H:%M}")]
    note = " ".join(f"Also in your own lines: {c}; Windows uses whichever line comes first." for c in clash[:3])
    if action == PREVIEW:
        return Result(items=[("Preview only", "nothing was changed")] + items, columns=["Site", "Names blocked"],
                      rows=rows, text="\n".join(block), note=note)
    bak = save(h, lines, now)
    return Result(items=[("Result", "blocked")] + items + [("Backup of the old file", str(bak))],
                  columns=["Site", "Names blocked"], rows=rows,
                  note=(note + " Restart the browser so it forgets sites it already looked up. Open the timer "
                        "window to unblock automatically at the end.").strip())


# ---------- the timer window ----------

class FocusView(LiveView):
    """Counts down to the end of the block read from the hosts file, and removes the block when the time is up
    (if 'auto' is on and the app may write the file). Reads the file every few seconds, so a block made or
    removed from the form shows up by itself."""
    title = "Focus mode"
    buttons = (("refresh", "Refresh"), ("unblock", "Unblock now"))
    tick_ms = 1000
    big_font = 44

    def __init__(self, path: Path, auto: bool, after_change: Callable[[], None] | None = None) -> None:
        self.path, self.auto, self.after_change = path, auto, after_change
        self.state_: Hosts | None = None
        self.read_at = -1e9
        self.message = ""
        self.failed_auto = False
        self.rang_for: datetime | None = None   # the end time the chime has rung for (it rings once)

    def _load(self, mono: float, force: bool = False) -> None:
        if force or mono - self.read_at >= 5:
            self.read_at = mono
            try:
                self.state_ = read(self.path)
                self.message = "" if self.message.startswith("Cannot read") else self.message
            except Exception as e:  # noqa: BLE001 - shown in the window
                self.state_, self.message = None, f"Cannot read the hosts file: {e}"

    def confirm(self, button: str) -> str | None:
        if button == "unblock" and self.state_ is not None and self.state_.blocked:
            return "Remove the Focus Mode block from the hosts file now? A backup copy is saved first."
        return None

    def press(self, button: str, t: Tick) -> str | None:
        if button == "unblock":
            self._load(t.mono, force=True)
            if self.state_ is None or not self.state_.blocked:
                return "No sites are blocked by this app."
            changed, msg = unblock(self.path, t.local)
            if changed and self.after_change:
                self.after_change()
            self._load(t.mono, force=True)
            return msg
        self._load(t.mono, force=True)
        return None

    def render(self, t: Tick) -> Display:
        self._load(t.mono)
        h = self.state_
        if h is None:
            return Display(big="--:--", sub=self.message, tone="warn", disabled={"unblock"})
        if not h.blocked:
            return Display(big="Not blocking", sub="Block sites from the form, then come back here.",
                           lines=[self.message] if self.message else [], disabled={"unblock"})
        names = ", ".join(h.sites[:6]) + (f" and {len(h.sites) - 6} more" if len(h.sites) > 6 else "")
        if h.until is None:
            return Display(big="Blocking", sub="No end time recorded: press Unblock now when you are done.",
                           lines=[names])
        left = (h.until - t.local).total_seconds()
        if left > 0:
            return Display(big=clock(left), sub=f"Focus until {h.until:%H:%M}. Blocked: {names}",
                           lines=[self.message] if self.message else [], tone="warn" if left <= 60 else "normal")
        ring = self.rang_for != h.until
        self.rang_for = h.until
        if self.auto and not self.failed_auto:
            try:
                changed, msg = unblock(self.path, t.local)
                if changed and self.after_change:
                    self.after_change()
                self.message = "Time is up. " + msg
                self._load(t.mono, force=True)
                return Display(big="Done", sub=self.message, tone="done", chime=ring, disabled={"unblock"})
            except Exception as e:  # noqa: BLE001 - e.g. not running as administrator
                self.failed_auto = True
                self.message = f"Time is up, but the block could not be removed: {e}"
        return Display(big="Time is up", sub=self.message or "Press Unblock now to open the sites again.",
                       tone="done", chime=ring)
