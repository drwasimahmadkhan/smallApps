"""Clipboard Manager core: a history of the text you copy, kept while the window is open, with search, copy
back, and an optional CSV file of the clips (never images or files).

app.py watches Windows' clipboard sequence number (it goes up by one on every copy) and reads the text only
when it changes. Text that looks secret (passwords, access keys, card numbers, CNIC numbers, one-time codes;
the same cautious checks as Secure Clipboard Clear) is not kept, and neither is anything the copying program
marks as private (password managers set ExcludeClipboardContentFromMonitorProcessing or
CanIncludeInClipboardHistory = 0). The history lives in memory and is gone when the window closes, unless you
choose a CSV file, where each kept clip is added as a row. Nothing is sent anywhere.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from smallapps_win.files import csv_safe_cell
from smallapps_win.live import Display, LiveView, Tick, parse_date_time
from smallapps_win.spec import InputError, Result, fail, number

LOG_COLUMNS = ["Time", "Characters", "Text"]
MAX_CLIP = 100_000          # characters; longer copies are not kept
MAX_TOTAL = 5_000_000       # characters in the whole history; past this the oldest clips go
ORDERS = ["Newest first", "Oldest first"]
# ---------- the CSV log (append only, read back, rolled back if the new rows do not read back) ----------

MAX_LOG_BYTES = 50 * 1024 * 1024


def cell_out(value) -> str:
    """A cell as written to the CSV: text Excel would run as a formula gets a leading ' (csv_safe_cell); text that
    already starts with ' gets one more, so cell_in gives back exactly what was written."""
    s = "" if value is None else str(value)
    return "'" + s if s[:1] == "'" else csv_safe_cell(s)


def cell_in(t: str) -> str:
    t = t.replace("\r\n", "\n").replace("\r", "\n")
    return t[1:] if t[:1] == "'" and t[1:2] in ("=", "+", "-", "@", "'", "\t", "\n") else t


def log_path(value, label: str, *, must_exist: bool) -> Path:
    t = str(value or "").strip().strip('"')
    if not t:
        fail(f"Choose the {label} (a .csv file; type a new name to start a new one).")
    p = Path(t)
    if p.suffix.lower() in (".xlsx", ".xls", ".xlsm", ".ods"):
        fail(f"{p.name} is an Excel file. Use a .csv file (Excel opens and saves CSV).")
    if p.suffix.lower() != ".csv":
        fail(f"{p.name} is not a .csv file. Give the {label} a name ending in .csv.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a file.")
    if must_exist and not p.is_file():
        fail(f"There is no {label} at {p} yet.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return p


def _decode(raw: bytes, name: str) -> str:
    if raw[:2] == b"PK":
        fail(f"{name} is really an Excel file. In Excel use Save As, CSV.")
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def _header_map(header: list[str], columns: list[str], name: str) -> dict[str, int]:
    keys = [" ".join(c.split()).casefold() for c in header]
    where = {}
    for col in columns:
        if col.casefold() not in keys:
            fail(f"{name} was not made by this app: its first row has no \"{col}\" column. "
                 f"Its first row should be: {', '.join(columns)}.")
        where[col] = keys.index(col.casefold())
    return where


def read_log(path: Path, columns: list[str]) -> list[tuple[int, dict]]:
    """[(spreadsheet row number, {column: text})] for every non-blank row under the header row."""
    try:
        if path.stat().st_size > MAX_LOG_BYTES:
            fail(f"{path.name} is larger than 50 MB. Start a new file, or split this one in Excel.")
        raw = path.read_bytes()
    except FileNotFoundError:
        fail(f"File not found: {path}")
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    try:
        rows = list(csv.reader(io.StringIO(_decode(raw, path.name))))
    except csv.Error as e:
        fail(f"{path.name} is not a readable CSV file ({e}).")
    h = next((i for i, r in enumerate(rows) if any(c.strip() for c in r)), None)
    if h is None:
        return []
    where = _header_map(rows[h], columns, path.name)
    out = []
    for i in range(h + 1, len(rows)):
        r = rows[i]
        if any(c.strip() for c in r):
            out.append((i + 1, {c: cell_in(r[j].strip()) if j < len(r) else "" for c, j in where.items()}))
    return out


def append_log(path: Path, columns: list[str], rows: list[list]) -> None:
    """Add rows at the end of the CSV (made with a header row when new). Old rows are never rewritten. The new
    rows are read back; if they do not read back exactly, the file is cut back to what it was."""
    if not rows:
        return
    lines = [[cell_out(c) for c in r] for r in rows]

    def text(ls):
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\r\n").writerows(ls)
        return buf.getvalue()
    try:
        if not path.exists():
            head = io.StringIO()
            csv.writer(head, lineterminator="\r\n").writerow(columns)
            with open(path, "x", encoding="utf-8-sig", newline="") as f:   # BOM: Excel shows Urdu text
                f.write(head.getvalue() + text(lines))
            size = None
        else:
            size = path.stat().st_size
            with open(path, "rb") as f:
                start = f.read(65536)
                f.seek(max(0, size - 1))
                last = f.read(1)
            first = next(csv.reader(io.StringIO(_decode(start, path.name).split("\n", 1)[0])), [])
            if any(x.strip() for x in first):   # put each value under its own heading, even if moved in Excel
                where = _header_map(first, columns, path.name)
                width = max(len(first), max(where.values()) + 1)
                placed = []
                for ln in lines:
                    out = [""] * width
                    for c, v in zip(columns, ln):
                        out[where[c]] = v
                    placed.append(out)
                lines = placed
            if start.startswith((b"\xff\xfe", b"\xfe\xff")):
                fail(f"{path.name} is saved as Unicode text. In Excel use Save As, CSV UTF-8.")
            data = ("" if size == 0 or last in (b"\n", b"\r") else "\r\n") + text(lines)
            if size == 0:
                head = io.StringIO()
                csv.writer(head, lineterminator="\r\n").writerow(columns)
                data = "\ufeff" + head.getvalue() + data
            with open(path, "ab") as f:
                f.write(data.encode("utf-8"))
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except FileExistsError:
        fail(f"{path.name} was created by another program just now. Try again.")
    except OSError as e:
        fail(f"Could not write to {path.name} ({e.strerror or e}).")
    try:                                      # read back only what was added, so a big log stays quick
        with open(path, "rb") as f:
            f.seek(size or 0)
            tail = f.read()
        got = [r for r in csv.reader(io.StringIO(_decode(tail, path.name))) if any(c.strip() for c in r)]
        if size is None or size == 0:
            got = got[1:]                     # the header row written with them
        ok = [[cell_in(c.strip()) for c in r] for r in got] == [[cell_in(x.strip()) for x in ln] for ln in lines]
    except (OSError, InputError, csv.Error):
        ok = False
    if not ok:
        try:
            if size is None:
                path.unlink()
            else:
                with open(path, "r+b") as f:
                    f.truncate(size)
        except OSError:
            fail(f"The new rows in {path.name} did not read back correctly and could not be taken out again. "
                 "Check the last rows in Excel.")
        fail(f"The new rows did not read back correctly from {path.name}, so they were taken out again. "
             "Check the file in Excel (it may have been changed while this app was writing).")


# ---------- what not to keep ----------

_KEY_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_-]{20,}"),                                 # OpenAI-style and similar secret keys
    re.compile(r"(ghp|gho|ghu|ghs|ghr|github_pat)_[A-Za-z0-9_]{20,}"),    # GitHub tokens
    re.compile(r"AKIA[0-9A-Z]{16}"),                                      # AWS access key id
    re.compile(r"xox[abpr]-[A-Za-z0-9-]{10,}"),                           # Slack tokens
    re.compile(r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+"),     # JSON web token
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),                    # a pasted private key
]


def luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0


def secret_kind(text: str) -> str:
    """Why copied text looks secret ('' when it does not). Cautious on purpose: sentences, links, e-mail
    addresses and phone numbers are kept."""
    t = (text or "").strip()
    if not t:
        return ""
    if any(p.search(t[:20000]) for p in _KEY_PATTERNS):
        return "an access key or token"
    if "\n" in t or len(t) > 128:
        return ""
    if re.fullmatch(r"\d{5}-\d{7}-\d", t):
        return "a CNIC number"
    compact = re.sub(r"[ -]", "", t)
    if re.fullmatch(r"\d{13,19}", compact) and luhn_ok(compact):
        return "a card number"
    if re.fullmatch(r"\d{6}|\d{8}", t):
        return "a one-time code"
    if " " in t or len(t) < 8:
        return ""
    if re.fullmatch(r"https?://\S+|www\.\S+|[\w.+-]+@[\w-]+\.[\w.]+", t):
        return ""                                  # a link or an e-mail address
    classes = sum(bool(re.search(p, t)) for p in (r"[a-z]", r"[A-Z]", r"\d", r"[^A-Za-z0-9]"))
    if classes >= 3:
        return "a password-like text"
    if re.fullmatch(r"[A-Fa-f0-9]{32,}|[A-Za-z0-9+/_-]{32,}={0,2}", t) and classes >= 2:
        return "a long key"
    return ""


# ---------- the history ----------

@dataclass
class Clip:
    text: str
    when: datetime
    folded: str = ""          # the text in lower case, for searching

    def __post_init__(self) -> None:
        self.folded = self.folded or self.text.casefold()


def one_line(text: str, width: int) -> str:
    t = " ⏎ ".join(part.strip() for part in text.strip().splitlines() if part.strip()) or "(spaces only)"
    return t if len(t) <= width else t[:width - 1] + "…"


class History:
    """Clips newest first. A copy of text already in the history moves it to the top instead of adding it twice."""

    def __init__(self, limit: int, skip_secrets: bool = True):
        self.limit, self.skip_secrets = limit, skip_secrets
        self.clips: list[Clip] = []
        self.skipped: dict[str, int] = {}

    def add(self, text: str | None, when: datetime, private: bool = False) -> str:
        """'added', 'moved' or why the copy was not kept."""
        if private:
            reason = "marked private by the program that copied it"
        elif text is None:
            return "not text"
        elif not text.strip():
            return "empty"
        elif len(text) > MAX_CLIP:
            reason = f"longer than {MAX_CLIP:,} characters"
        else:
            reason = secret_kind(text) if self.skip_secrets else ""
            reason = f"looked like {reason}" if reason else ""
        if reason:
            self.skipped[reason] = self.skipped.get(reason, 0) + 1
            return reason
        old = next((i for i, c in enumerate(self.clips) if c.text == text), None)
        if old is not None:
            self.clips.pop(old)
            self.clips.insert(0, Clip(text, when))
            return "moved"
        self.clips.insert(0, Clip(text, when))
        del self.clips[self.limit:]
        while len(self.clips) > 1 and sum(len(c.text) for c in self.clips) > MAX_TOTAL:
            self.clips.pop()                       # very long clips: the oldest go first
        return "added"


def settings(limit) -> int:
    return int(number(limit, "Clips to keep", integer=True, minimum=5, maximum=1000))


# ---------- the live window ----------

class ClipView(LiveView):
    title = "Clipboard history"
    buttons = (("older", "◀ Older"), ("newer", "Newer ▶"), ("copy", "Copy back"), ("remove", "Remove"),
               ("pause", "Pause / resume"), ("clear", "Clear all"))
    tick_ms = 500
    big_font = 30
    text_box = True
    text_label = "Search: type words to show only the clips that contain them"

    def __init__(self, limit: int, skip_secrets: bool, save: Path | None,
                 seq: Callable[[], int] | None = None, read: Callable[[], tuple[str | None, bool]] | None = None,
                 write: Callable[[str], bool] | None = None, available: bool = True):
        self.history = History(limit, skip_secrets)
        self.save = save
        self.seq, self.read, self.write = seq, read, write
        self.available = available
        self.last_seq: int | None = None
        self.paused = False
        self.sel = 0                 # position in the shown (filtered) list, 0 = newest
        self.words: list[str] = []
        self.msg = ""
        self.saved = 0

    def confirm(self, button: str) -> str | None:
        if button == "clear" and self.history.clips:
            return f"Remove all {len(self.history.clips)} clips from this window's history? The saved file is not changed."
        return None

    def shown(self) -> list[Clip]:
        if not self.words:
            return self.history.clips
        return [c for c in self.history.clips if all(w in c.folded for w in self.words)]

    def text_changed(self, text: str, t: Tick) -> None:
        self.words = [w.casefold() for w in text.split()]
        self.sel = 0

    def poll(self, t: Tick) -> None:
        """Look at the clipboard (only its sequence number unless it changed)."""
        if not self.available or self.seq is None or self.read is None:
            return
        try:
            n = self.seq()
            if n == self.last_seq:
                return
            if self.paused:            # copies made while paused are never kept, even after resuming
                self.last_seq = n
                return
            text, private = self.read()
        except Exception as e:     # another program holding the clipboard: tried again at the next tick
            self.msg = f"Could not read the clipboard ({e})."
            return
        first = self.last_seq is None
        self.last_seq = n
        self.msg = ""
        if first and text is None:
            return
        before = self.shown()[self.sel] if self.shown() and self.sel < len(self.shown()) else None
        status = self.history.add(text, t.local, private)
        if status == "added" and self.save:
            try:
                append_log(self.save, LOG_COLUMNS, [[f"{t.local:%Y-%m-%d %H:%M}", len(text), text]])
                self.saved += 1
            except InputError as e:
                self.msg = f"Not saved to the file: {e}"
        if status in ("added", "moved") and before is not None and self.sel:
            shown = self.shown()
            self.sel = next((i for i, c in enumerate(shown) if c is before or c.text == before.text), 0)

    def press(self, button: str, t: Tick) -> str | None:
        shown = self.shown()
        if button == "pause":
            self.paused = not self.paused
            return "Paused: new copies are not kept." if self.paused else "Watching the clipboard again."
        if button == "clear":
            self.history.clips.clear()
            self.sel = 0
            return "History cleared."
        if not shown:
            return "No clips yet." if not self.history.clips else "No clip matches the search."
        if button == "older":
            self.sel = min(self.sel + 1, len(shown) - 1)
        elif button == "newer":
            self.sel = max(self.sel - 1, 0)
        elif button == "remove":
            clip = shown[min(self.sel, len(shown) - 1)]
            self.history.clips.remove(clip)
            self.sel = max(0, min(self.sel, len(self.shown()) - 1))
            return "Removed from this window's history."
        elif button == "copy":
            clip = shown[min(self.sel, len(shown) - 1)]
            if not self.available or self.write is None:
                return "Copying back works on Windows only."
            try:
                ok = self.write(clip.text)
            except Exception as e:
                ok, self.msg = False, str(e)
            if not ok:
                return "Another program is holding the clipboard. Try again in a moment."
            return "Copied. Paste it with Ctrl+V."
        return None

    def render(self, t: Tick) -> Display:
        self.poll(t)
        shown = self.shown()
        self.sel = max(0, min(self.sel, len(shown) - 1))
        lines = []
        if shown:
            lo = max(0, min(self.sel - 3, len(shown) - 8))
            for i in range(lo, min(len(shown), lo + 8)):
                c = shown[i]
                lines.append(f"{'▶' if i == self.sel else ' '} {i + 1:>3}  {c.when:%H:%M}  {one_line(c.text, 60)}")
        skipped = sum(self.history.skipped.values())
        status = ("Paused" if self.paused else "Watching") + f" · {len(self.history.clips)} clips kept"
        if skipped:
            status += f" · {skipped} not kept (" + ", ".join(f"{n} {why}" for why, n in self.history.skipped.items()) + ")"
        lines.append(status)
        if self.save:
            lines.append(f"Saving new clips to {self.save.name} ({self.saved} so far)")
        if self.msg:
            lines.append(self.msg)
        if not self.available:
            return Display(big="Windows only", sub="This window reads the Windows clipboard.", lines=lines,
                           text="", text_id=0)
        if not shown:
            sub = "Copy some text (Ctrl+C) and it appears here." if not self.history.clips else "No clip matches the search."
            return Display(big="No clips yet" if not self.history.clips else "No match", sub=sub, lines=lines,
                           tone="warn" if self.paused else "normal", text="", text_id=0,
                           disabled={"older", "newer", "copy", "remove"})
        c = shown[self.sel]
        return Display(big=f"#{self.sel + 1} of {len(shown)}", sub=one_line(c.text, 200) + f"  ({len(c.text):,} characters)",
                       lines=lines, tone="warn" if self.paused else "normal", text="", text_id=0,
                       disabled=({"newer"} if self.sel == 0 else set()) | ({"older"} if self.sel >= len(shown) - 1 else set()))


def make_view(values: dict, seq=None, read=None, write=None, available: bool = True) -> ClipView:
    save_text = str(values.get("save") or "").strip()
    save = log_path(save_text, "clips file", must_exist=False) if save_text else None
    return ClipView(settings(values.get("limit", "100")), bool(values.get("skip_secrets", True)), save, seq, read,
                    write, available)


# ---------- searching a saved clips file ----------

def search(values: dict) -> Result:
    order = values.get("order", ORDERS[0])
    if order not in ORDERS:
        fail("Choose the order.")
    most = int(number(values.get("rows") or "200", "Clips to list", integer=True, minimum=1, maximum=5000))
    words = [w.casefold() for w in str(values.get("words") or "").split()]
    path = log_path(values.get("save"), "clips file", must_exist=True)
    clips, bad = [], []
    for row, d in read_log(path, LOG_COLUMNS):
        try:
            when = parse_date_time(d["Time"], "Time")
        except InputError:
            bad.append(row)
            continue
        clips.append((when, row, d["Text"]))
    found = [c for c in clips if all(w in c[2].casefold() for w in words)]
    found.sort(key=lambda c: (c[0], c[1]), reverse=order == ORDERS[0])
    rows = [[f"{w:%Y-%m-%d %H:%M}", len(text), one_line(text, 80), text] for w, _, text in found[:most]]
    items = [("Clips found", f"{len(found)} of {len(clips)}" if words else str(len(clips))),
             ("Listed", str(len(rows))),
             ("From", f"{min(c[0] for c in clips):%d %b %Y %H:%M}" if clips else "-"),
             ("To", f"{max(c[0] for c in clips):%d %b %Y %H:%M}" if clips else "-")]
    note = "The last column has each clip's whole text; Copy and Export CSV include it."
    if len(found) > most:
        note = f"Only the first {most} of {len(found)} clips are listed. " + note
    if bad:
        note += f" {len(bad)} row(s) had no readable time and were left out (spreadsheet row " + \
                ", ".join(map(str, bad[:5])) + ")."
    return Result(items=items, columns=["Copied", "Characters", "Preview", "Text"], rows=rows, note=note)
