"""Hosts File Editor core: read, check and change the Windows hosts file without breaking it.

The hosts file maps host names to IP addresses before DNS is asked: "127.0.0.1 myshop.local" or
"0.0.0.0 facebook.com" (which blocks a site on this computer). This app keeps every line it does not touch
exactly as it was (comments, spacing, order), and before it saves anything it writes a backup copy next to
the file, so a change can always be undone. Turning an entry off comments it out ("# 0.0.0.0 site.com"),
so it can be turned back on later.

Rules used: one IP address then one or more host names per line, '#' starts a comment. Windows reads at
most 9 host names per line, so new lines never hold more than that. When the same host name appears on two
active lines, Windows uses the first one; the app reports such duplicates.
"""
from __future__ import annotations

import ipaddress
import os
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from smallapps_win.spec import Result, fail

SHOW, ADD, BLOCK, OFF, ON, REMOVE = ("Show entries", "Add or change an entry", "Block a website",
                                     "Turn an entry off", "Turn an entry back on", "Remove an entry")
ACTIONS = [SHOW, ADD, BLOCK, OFF, ON, REMOVE]
CHANGES = ACTIONS[1:]
MAX_FILE = 5 * 1024 * 1024
MAX_NAMES = 50
PER_LINE = 9
WINDOWS_HOSTS = r"C:\Windows\System32\drivers\etc\hosts"


@dataclass
class Line:
    raw: str
    ip: str = ""
    names: list[str] = field(default_factory=list)
    comment: str = ""
    active: bool = False      # an entry Windows uses
    disabled: bool = False    # an entry that was commented out ("# 1.2.3.4 name")
    bad: str = ""             # why an entry-looking line is not valid

    @property
    def entry(self) -> bool:
        return self.active or self.disabled


def valid_ip(text: str) -> bool:
    try:
        ipaddress.ip_address(text.split("%")[0])   # fe80::1%12 has a zone index
        return True
    except ValueError:
        return False


_LABEL = re.compile(r"(?!-)[A-Za-z0-9_-]{1,63}(?<!-)")


def valid_name(name: str) -> bool:
    if not name or len(name) > 253 or name.endswith("..") or name.startswith("."):
        return False
    return all(_LABEL.fullmatch(p) for p in name.rstrip(".").split("."))


def parse_line(raw: str) -> Line:
    body, hash_, comment = raw.partition("#")
    line = Line(raw=raw, comment=comment.strip() if hash_ else "")
    words = body.split()
    if words:
        line.ip, line.names = words[0], words[1:]
        if not valid_ip(line.ip):
            line.bad = f"\"{line.ip}\" is not an IP address"
        elif not line.names:
            line.bad = "an IP address with no host name"
        else:
            bad = [n for n in line.names if not valid_name(n)]
            if bad:
                line.bad = f"\"{bad[0]}\" is not a valid host name"
        line.active = not line.bad
        return line
    # a comment line: is it an entry that was turned off? ("# 127.0.0.1 name", "#0.0.0.0 a b # note")
    inner = comment.strip()
    ibody, ih, icomment = inner.partition("#")
    w = ibody.split()
    if len(w) >= 2 and valid_ip(w[0]) and all(valid_name(n) for n in w[1:]) and len(w) <= PER_LINE + 1:
        line.ip, line.names, line.comment, line.disabled = w[0], w[1:], icomment.strip() if ih else "", True
    return line


@dataclass
class HostsFile:
    path: Path
    lines: list[Line]
    newline: str
    encoding: str
    raw: bytes

    def text(self) -> str:
        out = self.newline.join(ln.raw for ln in self.lines)
        return out + self.newline if out else out


def read(path: Path) -> HostsFile:
    try:
        if path.stat().st_size > MAX_FILE:
            fail(f"{path} is larger than 5 MB, which is far too big for a hosts file.")
        raw = path.read_bytes()
    except FileNotFoundError:
        fail(f"There is no hosts file at {path}.")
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
    newline = "\r\n" if "\r\n" in text or not text.strip() and os.name == "nt" else "\n"
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return HostsFile(path, [parse_line(x) for x in lines], newline, enc, raw)


def host_path(value) -> Path:
    t = str(value or "").strip().strip('"')
    if not t:
        fail("Choose the hosts file (on Windows: " + WINDOWS_HOSTS + ").")
    p = Path(t)
    if p.is_dir():
        p = p / "hosts"
    if not p.is_file():
        fail(f"There is no hosts file at {p}.")
    return p


def site_names(value, *, block: bool = False) -> list[str]:
    """Host names from a box: one per line, or separated by spaces or commas. For blocking, a pasted web
    address (https://www.site.com/page) is cut down to its host name."""
    out: list[str] = []
    for part in re.split(r"[\s,;]+", str(value or "")):
        if not part:
            continue
        name = part
        if block or "://" in part or "/" in part:
            name = re.sub(r"^[a-z][a-z0-9+.-]*://", "", name, flags=re.IGNORECASE)
            name = re.split(r"[/?#]", name, maxsplit=1)[0]
            name = re.sub(r":\d+$", "", name)
            if "@" in name:
                name = name.rsplit("@", 1)[1]
        name = name.lower().rstrip(".")
        if not valid_name(name):
            fail(f"\"{part}\" is not a host name. Use names like myshop.local or example.com "
                 "(letters, digits, hyphens and dots).")
        if valid_ip(name):
            fail(f"\"{part}\" is an IP address; type the host name that should point to it.")
        if name not in out:
            out.append(name)
    if not out:
        fail("Type at least one host name, like example.com.")
    if len(out) > MAX_NAMES:
        fail(f"Change at most {MAX_NAMES} host names at a time.")
    return out


def ip_text(value) -> str:
    t = str(value or "").strip()
    if not t:
        fail("Type the IP address the names should point to, like 127.0.0.1 or 192.168.1.20.")
    if not valid_ip(t):
        fail(f"\"{t}\" is not an IP address. Use four numbers 0-255 with dots, like 192.168.1.20 (or an IPv6 "
             "address such as ::1).")
    return t


def comment_text(value) -> str:
    t = " ".join(str(value or "").split())
    if len(t) > 200:
        fail("The note is too long (at most 200 characters).")
    if not t.isascii() or "#" in t:
        fail("Write the note in plain English letters, without '#': the hosts file is read as plain ASCII text.")
    return t


def _fmt(ip: str, names: list[str], comment: str, disabled: bool = False) -> str:
    s = f"{ip}\t{' '.join(names)}" + (f"\t# {comment}" if comment else "")
    return ("# " + s) if disabled else s


def _strip_name(hf: HostsFile, i: int, name: str) -> None:
    """Take `name` out of line i; an entry left with no names is removed."""
    ln = hf.lines[i]
    names = [n for n in ln.names if n.lower() != name]
    if names:
        hf.lines[i] = parse_line(_fmt(ln.ip, names, ln.comment, ln.disabled))
    else:
        hf.lines[i] = None  # type: ignore[assignment]


def _tidy(hf: HostsFile) -> None:
    hf.lines = [x for x in hf.lines if x is not None]


def where(hf: HostsFile, name: str, *, active: bool | None = None) -> list[int]:
    return [i for i, ln in enumerate(hf.lines)
            if ln.entry and (active is None or ln.active == active) and name in (n.lower() for n in ln.names)]


def _append(hf: HostsFile, ip: str, names: list[str], comment: str, disabled: bool = False) -> None:
    for k in range(0, len(names), PER_LINE):
        hf.lines.append(parse_line(_fmt(ip, names[k:k + PER_LINE], comment, disabled)))


def change(hf: HostsFile, action: str, v: dict) -> list[list[str]]:
    """Apply one change to hf.lines; returns rows [host name, what happened]."""
    log: list[list[str]] = []
    note = comment_text(v.get("comment"))
    if action in (ADD, BLOCK):
        if action == BLOCK:
            names = []
            for n in site_names(v.get("names"), block=True):
                if n in ("localhost", "localhost.localdomain"):
                    fail("localhost is this computer itself; blocking it would break programs that use it.")
                # most sites answer both with and without www., so block both
                pair = [n[4:], n] if n.startswith("www.") and n.count(".") >= 2 else \
                    [n, f"www.{n}"] if n.count(".") >= 1 and not n.startswith("www.") else [n]
                names += [x for x in pair if x not in names]
            ip = "0.0.0.0"
            note = note or "blocked"
        else:
            names, ip = site_names(v.get("names")), ip_text(v.get("ip"))
        new = []
        for n in names:
            act = where(hf, n, active=True)
            if any(hf.lines[i].ip == ip for i in act) and len(act) == 1:
                log.append([n, f"already points to {ip}; left as it is"])
                continue
            for i in act:
                log.append([n, f"was {hf.lines[i].ip}, now {ip}"])
                _strip_name(hf, i, n)
            _tidy(hf)
            for i in where(hf, n, active=False):   # an old switched-off copy would only confuse later
                _strip_name(hf, i, n)
            _tidy(hf)
            if not act:
                log.append([n, ("blocked (" if action == BLOCK else "added (") + ip + ")"])
            new.append(n)
        if new:
            _append(hf, ip, new, note)
        return log
    names = site_names(v.get("names"))
    for n in names:
        if action == OFF:
            act = where(hf, n, active=True)
            if not act:
                log.append([n, "no entry that is on; nothing changed"])
                continue
            for i in act:
                ip, cm = hf.lines[i].ip, hf.lines[i].comment
                _strip_name(hf, i, n)
                _append(hf, ip, [n], cm, disabled=True)
                log.append([n, f"turned off (was {ip})"])
            _tidy(hf)
        elif action == ON:
            if where(hf, n, active=True):
                log.append([n, "is already on; nothing changed"])
                continue
            off = where(hf, n, active=False)
            if not off:
                log.append([n, "no switched-off entry found; use Add to create one"])
                continue
            i = off[-1]                     # the most recent switched-off copy
            ip, cm = hf.lines[i].ip, hf.lines[i].comment
            _strip_name(hf, i, n)
            _tidy(hf)
            _append(hf, ip, [n], cm)
            log.append([n, f"turned on ({ip})"])
        elif action == REMOVE:
            found = where(hf, n)
            if not found:
                log.append([n, "not in the file; nothing changed"])
                continue
            for i in found:
                _strip_name(hf, i, n)
            _tidy(hf)
            log.append([n, f"removed ({len(found)} line{'s' if len(found) > 1 else ''})"])
        else:
            fail("Choose what to do.")
    return log


def problems(hf: HostsFile) -> list[str]:
    out = []
    seen: dict[str, tuple[int, str]] = {}
    for no, ln in enumerate(hf.lines, 1):
        if ln.bad:
            out.append(f"Line {no}: {ln.bad} — Windows skips this line.")
        if ln.active:
            if len(ln.names) > PER_LINE:
                out.append(f"Line {no} has {len(ln.names)} host names; Windows reads only the first {PER_LINE}.")
            for n in ln.names:
                k = n.lower()
                if k in seen and seen[k][1] != ln.ip:
                    out.append(f"{n} is on line {seen[k][0]} ({seen[k][1]}) and line {no} ({ln.ip}); "
                               f"Windows uses line {seen[k][0]}.")
                seen.setdefault(k, (no, ln.ip))
    return out


def table(hf: HostsFile) -> list[list]:
    return [[no, "on" if ln.active else "off" if ln.disabled else "invalid", ln.ip, " ".join(ln.names), ln.comment or ln.bad]
            for no, ln in enumerate(hf.lines, 1) if ln.entry or ln.bad]


def backup_path(path: Path, now: datetime) -> Path:
    base = path.with_name(f"{path.name}.backup-{now:%Y%m%d-%H%M%S}")
    p, n = base, 2
    while p.exists():
        p = base.with_name(f"{base.name}-{n}")
        n += 1
    return p


def save(hf: HostsFile, now: datetime) -> Path:
    """Write a backup copy of the file as it was, then the new text in place (keeping its permissions).
    If writing fails half way, the old bytes are put back."""
    try:
        data = hf.text().encode("utf-8" if hf.encoding == "utf-8-sig" else hf.encoding, errors="strict")
    except UnicodeEncodeError:
        fail("The new text cannot be saved in this file's character set. Nothing was changed.")
    if hf.encoding == "utf-8-sig":
        data = b"\xef\xbb\xbf" + data
    bak = backup_path(hf.path, now)
    try:
        with open(bak, "xb") as f:
            f.write(hf.raw)
    except PermissionError:
        fail("Windows lets only administrators change the hosts file. Close this app, right-click it, choose "
             "'Run as administrator' and try again. Nothing was changed.")
    except OSError as e:
        fail(f"The backup copy could not be written ({e.strerror or e}), so nothing was changed.")
    if hf.path.read_bytes() != hf.raw:
        fail("The hosts file was changed by another program since it was read. Run again. Nothing was changed.")
    try:
        with open(hf.path, "r+b") as f:
            f.write(data)
            f.truncate()
            f.flush()
            os.fsync(f.fileno())
    except PermissionError:
        fail("Windows did not allow the hosts file to be changed. Run this app as administrator; if it still "
             "fails, your antivirus may be protecting the file. The backup is at " + str(bak) + ".")
    except OSError as e:
        try:
            hf.path.write_bytes(hf.raw)
        except OSError:
            fail(f"Writing failed ({e.strerror or e}). Copy {bak} back over the hosts file to restore it.")
        fail(f"Writing failed ({e.strerror or e}); the file was put back as it was.")
    return bak


def run(v: dict, now: datetime) -> Result:
    action = v.get("action")
    if action not in ACTIONS:
        fail("Choose what to do.")
    hf = read(host_path(v.get("path")))
    before = hf.text()
    log = [] if action == SHOW else change(hf, action, v)
    changed = hf.text() != before
    items = [("File", str(hf.path))]
    note = ""
    if action != SHOW:
        items.insert(0, ("Result", "changed" if changed else "nothing to change"))
        if changed and v.get("preview"):
            items.insert(0, ("Preview only", "not saved — untick 'Only preview' to save"))
            note = "This is how the file would look. Nothing was written."
        elif changed:
            bak = save(hf, now)
            items.append(("Backup of the old file", str(bak)))
            note = "Saved. Browsers keep their own cache: restart the browser if a site still opens the old way."
    rows = table(hf)
    on = sum(1 for r in rows if r[1] == "on")
    items += [("Entries on", str(on)), ("Entries off", str(sum(1 for r in rows if r[1] == "off")))]
    warn = problems(hf)
    if warn:
        items.append(("Problems", str(len(warn))))
        note = (note + " " + " ".join(warn[:5]) + (f" ...and {len(warn) - 5} more." if len(warn) > 5 else "")).strip()
    if log:
        return Result(items=items, columns=["Host name", "What happened"], rows=log,
                      text=hf.text() if v.get("preview") else None, note=note)
    return Result(items=items, columns=["Line", "State", "IP address", "Host names", "Note"], rows=rows,
                  note=note or ("Windows reads only the lines marked on." if rows else
                                "The file has no entries yet (only comments)."))
