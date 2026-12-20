"""Hotkey Launcher core: a list of your own keyboard shortcuts (Ctrl+Alt+N opens Notepad, Win+Shift+D your
Downloads folder, Ctrl+Alt+W a web page) kept in a CSV file you choose, checked, and listened for while the
launcher window is open.

The list is only ever added to: adding a hotkey that is already there writes a new row that replaces it, and
removing one writes a row with nothing to open. The file opens in Excel too (columns Hotkey, Opens, Arguments).

Hotkeys are registered with Windows' RegisterHotKey (smallapps_win.hotkeys), which works in every program and
never sees what you type otherwise. A combination Windows or another program already owns is reported by name.
They work only while the launcher window is open: there is no service and no start with Windows (put a
shortcut to this app in your Startup folder if you want that). A program is started with the arguments you
typed and no command shell, so nothing in the list can run hidden commands.
"""
from __future__ import annotations

import csv
import io
import re
from pathlib import Path, PureWindowsPath
from typing import Callable

from smallapps_win.files import csv_safe_cell
from smallapps_win.hotkeys import Hotkey, parse_hotkey
from smallapps_win.live import Display, LiveView, Tick
from smallapps_win.spec import InputError, Result, fail

SHOW, ADD, REMOVE = "Show my hotkeys", "Add or change a hotkey", "Remove a hotkey"
ACTIONS = [SHOW, ADD, REMOVE]
COLUMNS = ["Hotkey", "Opens", "Arguments"]
CSV_TYPES = [("CSV list", "*.csv"), ("All files", "*.*")]
MAX_FILE = 2 * 1024 * 1024
MAX_ENTRIES = 40
PROGRAMS = (".exe", ".com", ".bat", ".cmd")
_URL = re.compile(r"https?://[^\s\"<>]+", re.IGNORECASE)


# ---------- what a hotkey opens ----------

def target_text(value) -> str:
    t = str(value or "").strip().strip('"')
    if not t:
        fail("Choose what the hotkey opens: a program, shortcut, document, folder or a web address.")
    if len(t) > 1000:
        fail("What the hotkey opens is too long (at most 1000 characters).")
    if "\n" in t or "\r" in t:
        fail("What the hotkey opens must be one path or web address on one line.")
    return t


def short_name(target: str) -> str:
    """The last part of a path, read the Windows way (also on other systems), or a web address as it is."""
    if _URL.fullmatch(target):
        return target
    return PureWindowsPath(target).name or target


def is_absolute(target: str) -> bool:
    return PureWindowsPath(target).is_absolute() or Path(target).is_absolute()


def kind(target: str) -> str:
    if _URL.fullmatch(target):
        return "web page"
    if re.match(r"^[a-z][a-z0-9+.-]+:", target, re.IGNORECASE):   # mailto:, ftp://, ms-settings: ... (not C:\)
        return "unsupported"
    suffix = PureWindowsPath(target).suffix.lower()
    if suffix in PROGRAMS:
        return "program"
    if suffix in (".lnk", ".url", ".appref-ms"):
        return "shortcut"
    return "file or folder"


def check_target(target: str, exists: Callable[[str], bool]) -> str:
    """'' when it can be opened, else the reason."""
    k = kind(target)
    if k == "unsupported":
        return "only web addresses that start with http:// or https:// can be opened"
    if k == "web page":
        return ""
    if not is_absolute(target):
        return "give the full path (like C:\\Windows\\notepad.exe), or use Browse"
    if not exists(target):
        return "not found (moved, renamed or on a drive that is not connected)"
    return ""


def split_args(text: str) -> list[str]:
    """Arguments as Windows programs read them: split on spaces, "double quotes" keep spaces together."""
    t = str(text or "").strip()
    if len(t) > 2000:
        fail("The arguments are too long (at most 2000 characters).")
    if "\n" in t or "\r" in t:
        fail("Arguments must be on one line.")
    if t.count('"') % 2:
        fail("The arguments have an unclosed double quote (\").")
    return [m.group(1) if m.group(1) is not None else m.group(2) for m in re.finditer(r'"([^"]*)"|(\S+)', t)]


def launch_plan(entry: dict) -> tuple[str, list[str]]:
    """('run', [program, args...]) for a program with arguments, else ('open', [target]) for os.startfile."""
    args = split_args(entry.get("args", ""))
    if entry["kind"] == "program" and args:
        return "run", [entry["target"], *args]
    if args:
        fail(f"Arguments can only be given to a program (.exe, .bat, .cmd), not to {short_name(entry['target'])}.")
    return "open", [entry["target"]]


# ---------- the list file ----------

def book_path(value, *, must_exist: bool) -> Path:
    t = str(value or "").strip().strip('"')
    if not t:
        fail("Choose the hotkey list (a .csv file; type a new name to start a new list).")
    p = Path(t)
    if p.suffix.lower() != ".csv":
        fail(f"{p.name} is not a .csv file. Give the hotkey list a name ending in .csv.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a hotkey list.")
    if must_exist and not p.is_file():
        fail(f"There is no hotkey list at {p} yet. Add the first hotkey to start it.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return p


def _cell_in(t: str) -> str:
    return t[1:] if t[:2] in ("'=", "'+", "'-", "'@") else t


def read_book(path: Path) -> list[dict]:
    """The hotkeys as the list stands now (later rows replace earlier ones, removed ones left out), in the order
    first added. A row whose hotkey cannot be read is kept with its problem, so it can be fixed."""
    if not path.is_file():
        return []
    try:
        if path.stat().st_size > MAX_FILE:
            fail(f"{path.name} is too large to be a hotkey list.")
        raw = path.read_bytes()
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    if raw[:2] == b"PK":
        fail(f"{path.name} is really an Excel file. In Excel use Save As, CSV UTF-8.")
    try:
        body = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        body = raw.decode("cp1252", errors="replace")
    rows = [r for r in csv.reader(io.StringIO(body, newline="")) if any(c.strip() for c in r)]
    if not rows:
        return []
    head = [c.strip().lower() for c in rows[0]]
    if head[:2] != ["hotkey", "opens"]:
        fail(f"{path.name} is not a hotkey list: its first row should be {', '.join(COLUMNS)}.")
    book: dict[str, dict] = {}
    for n, r in enumerate(rows[1:], 2):
        r = (r + ["", "", ""])[:3]
        key_text, target, args = _cell_in(r[0].strip()), _cell_in(r[1].strip()), _cell_in(r[2].strip())
        try:
            hk = parse_hotkey(key_text, f"Row {n}")
            key, shown, problem = (hk.mods, hk.vk), hk.text, ""
        except InputError as e:
            key, shown, problem = ("bad", key_text.lower()), key_text, str(e)
        k = str(key)
        if not target:
            book.pop(k, None)
            continue
        book.pop(k, None)   # a changed hotkey moves to where it was last written
        book[k] = {"hotkey": shown, "hk": None if problem else hk, "target": target, "args": args,
                   "kind": kind(target), "problem": problem, "row": n}
    return list(book.values())


def append_row(path: Path, row: list[str]) -> None:
    """Add one row at the end (a new list gets the header), then read the list back; if it cannot be read the
    file is put back exactly as it was."""
    existed = path.exists()
    size = path.stat().st_size if existed else 0
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    if not existed:
        w.writerow(COLUMNS)
    w.writerow([csv_safe_cell(c) for c in row])
    try:
        if existed:
            with open(path, "rb") as f:
                f.seek(max(0, size - 1))
                last = f.read(1)
            data = ("\r\n" if size and last not in (b"\n", b"\r") else "") + buf.getvalue()
            with open(path, "ab") as f:
                f.write(data.encode("utf-8"))
        else:
            with open(path, "x", encoding="utf-8-sig", newline="") as f:
                f.write(buf.getvalue())
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except FileExistsError:
        fail(f"{path.name} was created by another program just now. Try again.")
    except OSError as e:
        fail(f"Could not write to {path.name} ({e.strerror or e}).")
    try:
        read_book(path)
    except InputError as e:
        try:
            if existed:
                with open(path, "r+b") as f:
                    f.truncate(size)
            else:
                path.unlink()
        except OSError:
            pass
        fail(f"The hotkey was not saved, because the list would then be unreadable: {e}")


def table(entries: list[dict], exists: Callable[[str], bool]) -> list[list]:
    rows = []
    for e in entries:
        problem = e["problem"] or check_target(e["target"], exists)
        if not problem:
            try:
                launch_plan(e)
            except InputError as err:
                problem = str(err)
        rows.append([e["hotkey"], e["target"], e["args"], e["kind"], problem or "ready"])
    return rows


def run(v: dict, exists: Callable[[str], bool]) -> Result:
    action = v.get("action")
    if action not in ACTIONS:
        fail("Choose what to do.")
    if action == SHOW:
        path = book_path(v.get("book"), must_exist=True)
        entries = read_book(path)
        rows = table(entries, exists)
        ready = sum(1 for r in rows if r[4] == "ready")
        return Result(items=[("Hotkeys", str(len(entries))), ("Ready", str(ready)),
                             ("Need fixing", str(len(entries) - ready)), ("List", str(path))],
                      columns=["Hotkey", "Opens", "Arguments", "Kind", "Check"], rows=rows,
                      note="Open the launcher window to start listening for these hotkeys." if entries
                      else "The list is empty: add a hotkey.")
    path = book_path(v.get("book"), must_exist=action == REMOVE)
    hk = parse_hotkey(v.get("hotkey"), "Hotkey")
    entries = read_book(path)
    current = next((e for e in entries if e["hk"] and (e["hk"].mods, e["hk"].vk) == (hk.mods, hk.vk)), None)
    if action == REMOVE:
        if current is None:
            fail(f"{hk.text} is not in the list.")
        append_row(path, [hk.text, "", ""])
        return Result(items=[("Removed", hk.text), ("It opened", current["target"]),
                             ("Hotkeys left", str(len(entries) - 1)), ("List", str(path))],
                      note="Press Reload list in the launcher window (or reopen it) to stop listening for it.")
    target = target_text(v.get("target"))
    entry = {"target": target, "args": str(v.get("args") or "").strip(), "kind": kind(target)}
    problem = check_target(target, exists)
    if problem:
        fail(f"{target}: {problem}.")
    launch_plan(entry)
    if current is None and len([e for e in entries if not e["problem"]]) >= MAX_ENTRIES:
        fail(f"The list already has {MAX_ENTRIES} hotkeys, the most that are listened for at once. Remove one first.")
    append_row(path, [hk.text, target, entry["args"]])
    rows = table(read_book(path), exists)
    return Result(items=[("Saved", f"{hk.text} opens {short_name(target)}"),
                         ("Replaced", current["target"] if current else "nothing (new hotkey)"),
                         ("Hotkeys in the list", str(len(rows))), ("List", str(path))],
                  columns=["Hotkey", "Opens", "Arguments", "Kind", "Check"], rows=rows,
                  note="Press Reload list in the launcher window (or reopen it) to use the new hotkey.")


# ---------- the launcher window ----------

class LauncherView(LiveView):
    """Listens for the list's hotkeys and opens what each one opens. listener_factory(list of Hotkey) gives an
    object with start() -> {text: problem}, poll() -> [texts pressed], stop(); launch(entry) opens one entry.
    Without a listener (tests, other systems) it only shows the list."""
    title = "Hotkey Launcher"
    buttons = (("reload", "Reload list"), ("pause", "Pause"), ("resume", "Resume"))
    tick_ms = 150
    big_font = 26
    active: "LauncherView | None" = None   # only one window listens at a time

    def __init__(self, book: Path, listener_factory=None, launch: Callable[[dict], None] | None = None,
                 exists: Callable[[str], bool] = lambda p: Path(p).exists()) -> None:
        self.book, self.factory, self.launch, self.exists = book, listener_factory, launch, exists
        self.entries: list[dict] = []
        self.listener = None
        self.problems: dict[str, str] = {}
        self.message = ""
        self.loaded = False
        self.paused = False
        self.log: list[str] = []

    def _stop(self) -> None:
        if self.listener is not None:
            try:
                self.listener.stop()
            except Exception:  # noqa: BLE001
                pass
            self.listener = None

    def load(self) -> None:
        self._stop()
        self.loaded = True
        self.problems = {}
        try:
            path = book_path(self.book, must_exist=False)
            self.entries = [e for e in read_book(path) if not e["problem"]]
            self.message = "" if path.is_file() else f"No hotkey list at {path} yet: add hotkeys with Edit hotkeys…"
        except InputError as e:
            self.entries, self.message = [], str(e)
            return
        if not self.entries or self.factory is None or self.paused:
            if self.entries and self.factory is None:
                self.message = "Hotkeys are listened for only when the app runs on Windows."
            return
        if LauncherView.active is not None and LauncherView.active is not self:
            LauncherView.active._stop()
        LauncherView.active = self
        try:
            self.listener = self.factory([e["hk"] for e in self.entries[:MAX_ENTRIES]])
            self.problems = self.listener.start()
        except InputError as e:
            self.listener, self.message = None, str(e)

    def press(self, button: str, t: Tick) -> str | None:
        if button == "reload":
            self.load()
            return f"List read again: {len(self.entries)} hotkey(s)."
        if button == "pause":
            self.paused = True
            self._stop()
            return "Paused: the hotkeys work normally in other programs until you press Resume."
        if button == "resume":
            self.paused = False
            self.load()
            return None
        return None

    def render(self, t: Tick) -> Display:
        if not self.loaded:
            self.load()
        if self.listener is not None:
            for text in self.listener.poll():
                e = next((x for x in self.entries if x["hotkey"] == text), None)
                if e is None:
                    continue
                try:
                    problem = check_target(e["target"], self.exists)
                    if problem:
                        raise InputError(problem)
                    if self.launch:
                        self.launch(e)
                    self.log.insert(0, f"{t.local:%H:%M:%S}  {text} opened {short_name(e['target'])}")
                except (InputError, OSError) as err:
                    self.log.insert(0, f"{t.local:%H:%M:%S}  {text}: could not open ({err})")
                del self.log[5:]
        listening = [e for e in self.entries if e["hotkey"] not in self.problems]
        lines = [f"{e['hotkey']:<18} {short_name(e['target'])}"
                 + (f"   ✗ {self.problems[e['hotkey']]}" if e["hotkey"] in self.problems else "")
                 for e in self.entries[:12]]
        if len(self.entries) > 12:
            lines.append(f"... and {len(self.entries) - 12} more")
        lines += ([""] + self.log) if self.log else []
        if self.paused:
            big, sub, tone = "Paused", "Press Resume to listen again.", "warn"
        elif self.listener is None:
            big, sub, tone = "Not listening", self.message or "Add hotkeys with Edit hotkeys…", "warn"
        else:
            big = f"Listening for {len(listening)} hotkey{'s' if len(listening) != 1 else ''}"
            sub = (f"{len(self.problems)} could not be registered (see ✗)" if self.problems else
                   "Press a hotkey anywhere in Windows. Keep this window open (it can be minimised).")
            tone = "warn" if self.problems else "normal"
        return Display(big=big, sub=sub, lines=lines, tone=tone,
                       disabled={"resume"} if not self.paused else {"pause"})

