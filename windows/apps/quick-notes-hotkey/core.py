"""Quick Notes Hotkey core: a small note window that a global hotkey brings to the front from any program, and a
plain text notes file that every saved note is added to with its date and time.

    --- 2026-12-17 14:05 ---
    Call Bilal about the invoice

The notes file is a .txt (or .md) you choose, written in UTF-8 so Urdu and symbols are kept, and only ever
added to: a saved note is never changed or removed by this app, so it opens in Notepad and can be edited there.
What you are typing and have not saved yet is kept in the app's own data folder, so closing the window or a
crash does not lose it.

The hotkey (registered with Windows' RegisterHotKey) works only while the window is open, which can be
minimised with Hide. There is no tray icon and no start with Windows (put a shortcut to this app in your
Startup folder for that).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from smallapps_win.hotkeys import parse_hotkey
from smallapps_win.live import Display, LiveView, Tick
from smallapps_win.spec import InputError, Result, fail, number

RECENT, SEARCH, ADD = "Show recent notes", "Search notes", "Add the note typed below"
ACTIONS = [RECENT, SEARCH, ADD]
HEADER = re.compile(r"^--- (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) ---$")
MAX_NOTE = 20_000
MAX_FILE = 20 * 1024 * 1024
FILETYPES = [("Text notes", "*.txt *.md"), ("All files", "*.*")]


@dataclass
class Note:
    when: str
    text: str


def notes_path(value, *, must_exist: bool) -> Path:
    t = str(value or "").strip().strip('"')
    if not t:
        fail("Choose the notes file (a .txt or .md file; type a new name to start a new one).")
    p = Path(t)
    if p.suffix.lower() not in (".txt", ".md"):
        fail(f"{p.name} is not a .txt or .md file. Give the notes file a name ending in .txt.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a notes file.")
    if must_exist and not p.is_file():
        fail(f"There is no notes file at {p} yet. Save a note first.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return p


def _text(path: Path) -> str:
    try:
        if path.stat().st_size > MAX_FILE:
            fail(f"{path.name} is larger than {MAX_FILE // (1024 * 1024)} MB. Start a new notes file.")
        raw = path.read_bytes()
    except FileNotFoundError:
        return ""
    except PermissionError:
        fail(f"{path.name} is open in another program that locks it. Close it and try again.")
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    if b"\x00" in raw[:4096]:
        fail(f"{path.name} is not a plain text file (it may be saved as UTF-16 or be a Word file). Choose a "
             "new notes file.")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        fail(f"{path.name} is not saved as UTF-8, so notes in Urdu or with symbols could get mixed up. In Notepad "
             "use Save As with Encoding UTF-8, or choose a new notes file.")
    return ""


def read_notes(path: Path) -> list[Note]:
    """Notes in the file, oldest first. Text before the first date line (written by hand) is one note
    with no date."""
    text = _text(path).replace("\r\n", "\n").replace("\r", "\n")
    notes: list[Note] = []
    cur: Note | None = None
    lines: list[str] = []
    for line in text.split("\n"):
        m = HEADER.match(line.rstrip())   # only a line that starts with the dashes; a note line " ---..." stays text
        if m:
            if cur is not None or any(l.strip() for l in lines):
                notes.append(Note(cur.when if cur else "", "\n".join(lines).strip("\n")))
            cur, lines = Note(m.group(1), ""), []
        else:
            lines.append(line)
    if cur is not None or any(l.strip() for l in lines):
        notes.append(Note(cur.when if cur else "", "\n".join(lines).strip("\n")))
    return [n for n in notes if n.text.strip() or n.when]


def clean_note(text: str) -> str:
    t = str(text or "").replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    if not t.strip():
        fail("The note is empty: type something first.")
    if len(t) > MAX_NOTE:
        fail(f"A note can hold up to {MAX_NOTE:,} characters.")
    # a line that looks like a date line would split the note in two when it is read back
    return "\n".join((" " + l) if HEADER.match(l.rstrip()) else l for l in t.split("\n"))


def add_note(path: Path, text: str, when: datetime) -> Note:
    """Add a note at the end of the file (UTF-8). If writing fails half way the file is cut back to its old
    length, so it is never left with half a note."""
    body = clean_note(text)
    note = Note(f"{when:%Y-%m-%d %H:%M}", body)
    old = _text(path) if path.exists() else None
    size = path.stat().st_size if path.exists() else 0
    nl = "\r\n" if (old is None or "\r\n" in old or not old) else "\n"
    lead = "" if not old else (nl if old.endswith("\n") else nl + nl)
    chunk = (lead + f"--- {note.when} ---" + nl + body.replace("\n", nl) + nl).encode("utf-8")
    try:
        with open(path, "ab") as f:
            try:
                f.write(chunk)
                f.flush()
            except OSError:
                f.truncate(size)
                raise
    except PermissionError:
        fail(f"{path.name} could not be written: it is read-only or locked by another program.")
    except OSError as e:
        fail(f"{path.name} could not be written ({e.strerror or e}).")
    return note


def title(text: str, width: int = 60) -> str:
    first = next((l.strip() for l in text.splitlines() if l.strip()), "")
    return first if len(first) <= width else first[:width - 1] + "…"


def search(notes: list[Note], words: str) -> list[Note]:
    terms = [w.casefold() for w in str(words or "").split()]
    if not terms:
        fail("Type the words to search for.")
    if len(terms) > 20:
        fail("Search for at most 20 words.")
    return [n for n in notes if all(t in n.text.casefold() for t in terms)]


def run(v: dict, now: datetime) -> Result:
    action = v.get("action")
    if action not in ACTIONS:
        fail("Choose what to do.")
    hk = parse_hotkey(v.get("hotkey"), "Hotkey")
    count = int(number(v.get("count", 20), "How many notes to show", integer=True, minimum=1, maximum=500))
    if action == ADD:
        path = notes_path(v.get("file"), must_exist=False)
        note = add_note(path, v.get("note"), now)
        total = len(read_notes(path))
        return Result(items=[("Saved", note.when), ("Note", title(note.text)), ("Notes in the file", str(total)),
                             ("File", str(path))], note=f"Press {hk.text} while the note window is open to pop it up.")
    path = notes_path(v.get("file"), must_exist=True)
    notes = read_notes(path)
    found = notes if action == RECENT else search(notes, v.get("words"))
    shown = list(reversed(found))[:count]
    rows = [[n.when or "(no date)", title(n.text), len(n.text)] for n in shown]
    text = "\n\n".join(f"{n.when or '(no date)'}\n{n.text}" for n in shown) if shown else None
    return Result(items=[("Notes", f"{len(found)} of {len(notes)}" if action == SEARCH else str(len(notes))),
                         ("Showing", f"newest {len(shown)}"), ("Newest", notes[-1].when if notes else "none"),
                         ("File", str(path))],
                  columns=["Saved", "Note", "Characters"], rows=rows, text=text,
                  note="" if found else ("No note has all of those words." if action == SEARCH else "No notes yet."))


class QuickNoteView(LiveView):
    """The note window. listener: an object with start() and poll() (smallapps_win.hotkeys.HotkeyListener) or None;
    show(): brings the window to the front; hide(): minimises it."""
    title = "Quick note"
    buttons = (("save", "Save note"), ("hide", "Hide"), ("clear", "Clear"))
    tick_ms = 150
    big_font = 16
    on_top = True
    text_box = True
    text_label = "Type the note, then Save note (it is added to the notes file with the date and time)."
    state_file = "draft.json"

    def __init__(self, path: Path | None, hotkey: str, listener=None, show: Callable[[], None] | None = None,
                 hide: Callable[[], None] | None = None, problem: str = "") -> None:
        self.path, self.hotkey, self.listener, self.show, self.hide = path, hotkey, listener, show, hide
        self.draft = ""
        self.box_id = 0
        self.problem = problem
        self.status = ""
        self.recent: list[str] = []
        self.started = False
        self.read_at = -1e9

    def restore(self, data, from_form: bool) -> None:
        if isinstance(data, dict) and isinstance(data.get("draft"), str):
            self.draft = data["draft"][:MAX_NOTE]

    def state(self):
        return {"version": 1, "draft": self.draft}

    def text_changed(self, text: str, t: Tick) -> None:
        self.draft = text[:MAX_NOTE]

    def confirm(self, button: str) -> str | None:
        if button == "clear" and self.draft.strip():
            return "Clear the note you are typing without saving it?"
        return None

    def _recent(self, mono: float, force: bool = False) -> None:
        if self.path is None or not (force or mono - self.read_at >= 10):
            return
        self.read_at = mono
        try:
            notes = read_notes(self.path) if self.path.is_file() else []
            self.recent = [f"{n.when or '(no date)'}  {title(n.text, 50)}" for n in notes[-3:]][::-1]
        except InputError as e:
            self.recent = [str(e)]

    def press(self, button: str, t: Tick) -> str | None:
        if button == "save":
            if not self.draft.strip():
                return "Nothing to save: type a note first."
            if self.path is None:
                raise InputError(self.problem or "Choose a notes file in Settings… first.")
            note = add_note(self.path, self.draft, t.local)
            self.draft, self.box_id = "", self.box_id + 1
            self._recent(t.mono, force=True)
            return f"Saved at {note.when[11:]} to {self.path.name}."
        if button == "clear":
            self.draft, self.box_id = "", self.box_id + 1
            return None
        if button == "hide":
            if self.hide:
                self.hide()
            return f"Press {self.hotkey} to bring it back." if self.listener else None
        return None

    def render(self, t: Tick) -> Display:
        if not self.started:
            self.started = True
            if self.listener is not None:
                problems = self.listener.start()
                if problems:
                    self.problem = next(iter(problems.values()))
                    self.listener = None
        if self.listener is not None and self.listener.poll() and self.show:
            self.show()
        self._recent(t.mono)
        if self.problem:
            sub, tone = self.problem, "warn"
        elif self.listener is None:
            sub, tone = "The hotkey works only when the app runs on Windows.", "normal"
        else:
            sub, tone = f"{self.hotkey} brings this window up from any program.", "normal"
        where = f"Notes file: {self.path}" if self.path else ""
        return Display(big="Quick note", sub=sub, tone=tone, lines=[where] + self.recent,
                       text=self.draft, text_id=self.box_id)
