"""Sticky Notes core: notes kept in a JSON file in the user's app data folder, a small note window that
saves as you type, and search and export of the saved notes.

The window shows one note at a time (Previous / Next to move between them), can stay on top of other
windows, and saves each change within about a second, writing a temporary file and then replacing the
notes file, so a crash or power cut never leaves half a file. It is one window, not separate notes stuck
on the desktop, and it shows nothing while it is closed (no tray icon, no start with Windows).
"""
from __future__ import annotations

import csv
import io
import json
from datetime import datetime
from pathlib import Path

from smallapps_win.files import csv_safe_cell, output_file, write_error_message
from smallapps_win.live import Display, LiveView, Tick, app_data_dir
from smallapps_win.spec import Result, fail

SLUG = "sticky-notes"
NOTES_FILE = "notes.json"
MAX_NOTES, MAX_CHARS = 500, 20_000
SORTS = ["Last edited first", "Oldest first", "A to Z"]


def default_file() -> Path:
    return app_data_dir(SLUG) / NOTES_FILE


def stamp(dt: datetime) -> str:
    return dt.replace(microsecond=0).isoformat(timespec="minutes")


def title(text: str) -> str:
    first = next((l.strip() for l in text.splitlines() if l.strip()), "")
    return (first[:60] + "…") if len(first) > 60 else (first or "(empty note)")


def clean(data) -> tuple[list[dict], int]:
    """Notes from saved data, and how many entries were not notes (left out)."""
    items = data.get("notes") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return [], 0 if data is None else 1
    out, bad = [], 0
    for n in items:
        if (isinstance(n, dict) and isinstance(n.get("text"), str) and isinstance(n.get("updated"), str)
                and isinstance(n.get("created", ""), str)):
            out.append({"id": len(out) + 1, "text": n["text"][:MAX_CHARS], "created": n.get("created") or n["updated"],
                        "updated": n["updated"]})
        else:
            bad += 1
    return out[:MAX_NOTES], bad


def read_notes(path_text: str) -> tuple[list[dict], Path]:
    """Notes from a notes file (empty = the app's own file), for search and export. Never changes the file."""
    v = (path_text or "").strip().strip('"')
    path = Path(v) if v else default_file()
    if not path.exists():
        if v:
            fail(f"File not found: {path}")
        return [], path
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as e:
        fail(f"Cannot read {path} ({e.strerror or e}).")
    except (UnicodeDecodeError, ValueError):
        fail(f"{path.name} is not a Sticky Notes file (it is not readable JSON).")
    notes, bad = clean(data)
    if bad and not notes:
        fail(f"{path.name} is not a Sticky Notes file.")
    return notes, path


def search(notes: list[dict], words: str, sort: str) -> list[dict]:
    """Notes containing every word typed (any case), sorted."""
    if sort not in SORTS:
        fail("Choose how to sort the notes.")
    terms = [w.casefold() for w in str(words or "").split()]
    if len(terms) > 20:
        fail("Search for at most 20 words.")
    hits = [n for n in notes if all(w in n["text"].casefold() for w in terms)]
    if sort == SORTS[0]:
        hits.sort(key=lambda n: n["updated"], reverse=True)
    elif sort == SORTS[1]:
        hits.sort(key=lambda n: n["created"])
    else:
        hits.sort(key=lambda n: title(n["text"]).casefold())
    return hits


def export_text(notes: list[dict], kind: str) -> str:
    if kind == ".csv":
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\r\n")
        w.writerow(["Created", "Last edited", "Note"])
        for n in notes:
            w.writerow([csv_safe_cell(n["created"]), csv_safe_cell(n["updated"]), csv_safe_cell(n["text"])])
        return buf.getvalue()
    parts = [f"{n['updated'].replace('T', ' ')}\n{n['text'].rstrip()}" for n in notes]
    return ("\n\n" + "-" * 40 + "\n\n").join(parts) + "\n"


def export(notes: list[dict], target: str) -> Path:
    """Write the notes to a new .txt or .csv file (never replacing an existing file)."""
    out = output_file(target, Path.home() / "Sticky notes.txt", ".txt", allowed=(".csv",))
    try:
        with open(out, "x", encoding="utf-8-sig" if out.suffix.lower() == ".csv" else "utf-8", newline="") as f:
            f.write(export_text(notes, out.suffix.lower()))
    except OSError as e:
        fail(write_error_message(out, e))
    return out


def find(words: str, file: str, sort: str, target: str) -> Result:
    notes, path = read_notes(file)
    hits = search(notes, words, sort)
    rows = [[i, title(n["text"]), n["updated"].replace("T", " "), f"{len(n['text']):,}"] for i, n in enumerate(hits, 1)]
    out = None
    if (target or "").strip():
        if not hits:
            fail("No notes match, so there is nothing to export.")
        out = export(hits, target)
    items = [("Notes found", f"{len(hits)} of {len(notes)}"),
             ("Searched for", " + ".join(str(words).split()) if str(words or "").strip() else "everything"),
             ("Notes file", str(path)),
             ("Exported to", str(out) if out else "not exported")]
    note = "" if notes else "There are no saved notes yet: open the note window and start typing."
    return Result(items=items, columns=["#", "Note", "Last edited", "Characters"], rows=rows, note=note)


class StickyView(LiveView):
    title = "Sticky notes"
    buttons = (("new", "New note"), ("prev", "◀ Previous"), ("next", "Next ▶"), ("delete", "Delete"))
    tick_ms = 300
    big_font = 18
    on_top = True
    text_box = True
    state_file = NOTES_FILE

    def __init__(self) -> None:
        self.notes: list[dict] = []
        self.i = 0
        self.next_id = 1
        self.warning = ""

    def _blank(self, now: datetime) -> dict:
        n = {"id": self.next_id, "text": "", "created": stamp(now), "updated": stamp(now)}
        self.next_id += 1
        return n

    def restore(self, data, from_form: bool) -> None:
        self.notes, bad = clean(data)
        self.next_id = len(self.notes) + 1
        if bad:
            self.warning = f"{bad} saved entr{'y was' if bad == 1 else 'ies were'} not a note and left out."
        if not self.notes:
            self.notes = [self._blank(datetime.now())]
        self.i = 0 if not self.notes else max(range(len(self.notes)), key=lambda k: self.notes[k]["updated"])

    def state(self):
        return {"version": 1, "notes": [{k: n[k] for k in ("text", "created", "updated")}
                                        for n in self.notes if n["text"].strip()]}

    def text_changed(self, text: str, t: Tick) -> None:
        if not self.notes:
            self.notes = [self._blank(t.local)]
            self.i = 0
        if len(text) > MAX_CHARS:
            fail(f"A note can hold up to {MAX_CHARS:,} characters; the rest is not saved.")
        n = self.notes[self.i]
        if text != n["text"]:
            n["text"], n["updated"] = text, stamp(t.local)

    def _drop_empty(self) -> None:
        if len(self.notes) > 1 and not self.notes[self.i]["text"].strip():
            del self.notes[self.i]
            self.i = min(self.i, len(self.notes) - 1)

    def confirm(self, button: str) -> str | None:
        if button == "delete" and self.notes and self.notes[self.i]["text"].strip():
            return f"Delete the note \"{title(self.notes[self.i]['text'])}\"? This cannot be undone."
        return None

    def press(self, button: str, t: Tick) -> str | None:
        if button == "new":
            if not self.notes[self.i]["text"].strip():
                return "This note is still empty: type in it."
            if len(self.notes) >= MAX_NOTES:
                fail(f"You have {MAX_NOTES} notes, the most this app keeps. Delete some first.")
            self.notes.append(self._blank(t.local))
            self.i = len(self.notes) - 1
        elif button in ("prev", "next"):
            if len(self.notes) < 2:
                return None
            step = 1 if button == "next" else -1
            if not self.notes[self.i]["text"].strip():   # leaving an empty note: it is dropped
                del self.notes[self.i]
                self.i = (self.i if step == 1 else self.i - 1) % len(self.notes)
            else:
                self.i = (self.i + step) % len(self.notes)
        elif button == "delete":
            del self.notes[self.i]
            if not self.notes:
                self.notes = [self._blank(t.local)]
            self.i = min(self.i, len(self.notes) - 1)
            return "Note deleted."
        return None

    def render(self, t: Tick) -> Display:
        n = self.notes[self.i]
        others = [f"{'▶' if k == self.i else ' '} {title(m['text'])}" for k, m in enumerate(self.notes)]
        start = max(0, min(self.i - 2, len(others) - 5))
        lines = ([self.warning] if self.warning else []) + others[start:start + 5]
        return Display(big=f"Note {self.i + 1} of {len(self.notes)}",
                       sub=f"Saved automatically · last edited {n['updated'].replace('T', ' ')}",
                       lines=lines, text=n["text"], text_id=n["id"],
                       disabled=set() if len(self.notes) > 1 else {"prev", "next"})


def make_view(values: dict) -> StickyView:
    return StickyView()
