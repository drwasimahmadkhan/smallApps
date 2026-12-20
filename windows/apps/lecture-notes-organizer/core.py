"""Lecture Notes Organizer core: lecture notes kept as ordinary files, one folder per subject, by date.

The notes folder holds a folder per subject, and in it one file per lecture named "YYYY-MM-DD Topic.md", so the
notes sort by date in Explorer, open in Notepad and can be copied to a USB drive or phone as they are. Notes
added by the app are Markdown text with the topic, subject, date and teacher at the top. Files put there by hand
count too: Word files (.docx, read with zipfile), text files, and slides, PDFs and photos of the board (listed,
not read). A file's date comes from its name (2026-12-16 or 16-12-2026 at the start), then from a "Date:" line
inside, and only then from the date the file was last changed (marked as such).

Nothing is ever deleted or overwritten: a new note with the same name gets " (2)", and a revision sheet is
saved to a new file. Links and junctions inside the folder are not followed.
"""
from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass
from datetime import date, datetime
from html import unescape
from pathlib import Path

from smallapps_win.files import WalkStats, need_folder, output_file, unique_path, walk_files, write_error_message
from smallapps_win.spec import Result, fail

ADD, LIST, SUBJECTS, REVISION = ("Add a lecture note", "List notes", "Summary by subject",
                                 "Make a revision sheet for a subject")
ACTIONS = [ADD, LIST, SUBJECTS, REVISION]
TEXT_KINDS = {".md": "note", ".txt": "note", ".docx": "Word"}
OTHER_KINDS = {".pdf": "PDF", ".pptx": "slides", ".ppt": "slides", ".doc": "Word (old)", ".jpg": "photo",
               ".jpeg": "photo", ".png": "photo", ".heic": "photo", ".webp": "photo", ".mp3": "recording",
               ".m4a": "recording", ".mp4": "video", ".odt": "document", ".rtf": "document"}
MAX_FILES = 20_000
MAX_READ = 5 * 1024 * 1024
MAX_NOTE = 200_000
MAX_SUBJECT, MAX_TOPIC = 60, 120
NO_SUBJECT = "(no subject)"
SHEETS = "Revision sheets"
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
_BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
_NAME_DATE = re.compile(r"(\d{4})[-_.](\d{1,2})[-_.](\d{1,2})|(\d{1,2})[-_.](\d{1,2})[-_.](\d{4})")


# ---------- dates ----------

def parse_date(value, label: str) -> date:
    """16-12-2026, 16/12/2026, 2026-12-16 or 16-Dec-2026 (day first)."""
    t = " ".join(str(value or "").split())
    d = None
    m = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", t)
    n = re.fullmatch(r"(\d{1,2})[-/. ]+([A-Za-z]{3,9})[-/., ]+(\d{4})", t)
    o = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", t)
    try:
        if m:
            d = date(int(m[1]), int(m[2]), int(m[3]))
        elif n and n[2][:3].lower() in MONTHS:
            d = date(int(n[3]), MONTHS.index(n[2][:3].lower()) + 1, int(n[1]))
        elif o:
            d = date(int(o[3]), int(o[2]), int(o[1]))
    except ValueError:
        d = None
    if d is None:
        fail(f"{label} \"{t}\" is not a date. Write it day first, e.g. 16-12-2026.")
    if not 1990 <= d.year <= 2100:
        fail(f"{label} {t} is outside the years 1990 to 2100.")
    return d


def show_date(d: date) -> str:
    return f"{d.day:02d}-{MONTHS[d.month - 1].title()}-{d.year}"


def date_from_name(stem: str) -> tuple[date | None, str]:
    """(date at the start of a file name, the rest as the topic)."""
    m = _NAME_DATE.match(stem)
    if not m:
        return None, stem.strip()
    try:
        d = date(int(m[1]), int(m[2]), int(m[3])) if m[1] else date(int(m[6]), int(m[5]), int(m[4]))
    except ValueError:
        return None, stem.strip()
    rest = stem[m.end():].strip(" -_.")
    return d, rest


# ---------- reading files ----------

def read_text_file(p: Path) -> str:
    raw = p.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", errors="replace")
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def docx_text(p: Path) -> str:
    """The words of a .docx (a zip of XML): each paragraph on its own line."""
    try:
        with zipfile.ZipFile(p) as z:
            info = z.getinfo("word/document.xml")
            if info.file_size > 50 * 1024 * 1024:
                raise ValueError("too large")
            xml = z.read(info).decode("utf-8", errors="replace")
    except (zipfile.BadZipFile, KeyError, ValueError, OSError, RuntimeError):
        return ""
    xml = re.sub(r"<w:tab/>", "\t", xml)
    xml = re.sub(r"<w:br[^>]*/>", "\n", xml)
    paras = []
    for para in re.findall(r"<w:p[ >].*?</w:p>|<w:p/>", xml, flags=re.S):
        paras.append("".join(unescape(t) for t in re.findall(r"<w:t(?: [^>]*)?>(.*?)</w:t>", para, flags=re.S)))
    return "\n".join(paras).strip()


@dataclass
class Note:
    path: Path
    subject: str
    day: date
    from_file_date: bool
    topic: str
    kind: str
    text: str | None          # None: a file the app does not read (PDF, photo...)

    @property
    def body(self) -> str:
        """The note without the heading and Subject/Date/Teacher lines the app puts at the top."""
        lines = (self.text or "").split("\n")
        while lines and (lines[0].startswith("# ") or not lines[0].strip()
                         or re.match(r"(Subject|Date|Teacher):", lines[0].strip(), re.I)):
            lines.pop(0)
        return "\n".join(lines).rstrip()

    @property
    def words(self) -> int:
        return len(re.findall(r"\w+", self.body)) if self.text else 0


def header_value(text: str, name: str) -> str:
    m = re.search(rf"^\s*{name}:\s*(.+?)\s*$", text[:2000], flags=re.M | re.I)
    return m.group(1) if m else ""


def read_note(p: Path, root: Path) -> Note | None:
    ext = p.suffix.lower()
    if ext not in TEXT_KINDS and ext not in OTHER_KINDS:
        return None
    rel = p.relative_to(root)
    subject = rel.parts[0] if len(rel.parts) > 1 else NO_SUBJECT
    day, topic = date_from_name(p.stem)
    text = None
    if ext in TEXT_KINDS:
        try:
            if p.stat().st_size <= MAX_READ:
                text = docx_text(p) if ext == ".docx" else read_text_file(p)
        except OSError:
            text = None
    if text:
        h = re.search(r"^#\s+(.+?)\s*$", text[:500], flags=re.M)
        if h and ext == ".md":
            topic = h.group(1)
        if day is None:
            try:
                day = parse_date(header_value(text, "Date"), "Date") if header_value(text, "Date") else None
            except Exception:     # a "Date:" line that is not a date: fall back to the file's date
                day = None
    from_file = day is None
    if day is None:
        try:
            day = datetime.fromtimestamp(p.stat().st_mtime).date()
        except (OSError, ValueError, OverflowError):
            day = date(1990, 1, 1)
    return Note(p, subject, day, from_file, topic or p.stem, TEXT_KINDS.get(ext) or OTHER_KINDS[ext], text)


def scan(root: Path) -> tuple[list[Note], WalkStats]:
    stats = WalkStats()
    notes = []
    for f in walk_files(root, stats=stats, skip_names=[".git", "__pycache__", SHEETS]):
        if f.name.startswith(("~$", ".")):            # Word's lock files, hidden files
            continue
        n = read_note(f, root)
        if n:
            notes.append(n)
            if len(notes) > MAX_FILES:
                fail(f"The folder has more than {MAX_FILES:,} note files. Choose the notes folder itself.")
    notes.sort(key=lambda n: (n.subject.casefold(), n.day, n.topic.casefold()))
    return notes, stats


# ---------- adding ----------

def subject_name(value, required: bool = True) -> str:
    s = " ".join(str(value or "").split())
    if not s:
        if required:
            fail("Type the subject, such as Physics or Islamiat.")
        return ""
    if _BAD.search(s):
        fail(f"The subject \"{s}\" is a folder name, so it cannot contain < > : \" / \\ | ? *.")
    if s.split(".")[0].lower() in _RESERVED or s.endswith(".") or s in (".", ".."):
        fail(f"Windows does not allow a folder called \"{s}\". Choose another subject name.")
    if len(s) > MAX_SUBJECT:
        fail(f"The subject name is too long (at most {MAX_SUBJECT} characters).")
    return s


def topic_text(value) -> str:
    t = " ".join(str(value or "").split())
    if not t:
        fail("Type the lecture's topic, such as Newton's laws of motion.")
    if len(t) > MAX_TOPIC:
        fail(f"The topic is too long (at most {MAX_TOPIC} characters).")
    return t


def file_safe(topic: str) -> str:
    """The topic as part of a Windows file name: characters Windows refuses become '-'."""
    s = _BAD.sub("-", topic).strip(" .")
    s = re.sub(r"-{2,}", "-", s)[:80].rstrip(" .")
    return s or "note"


def body_text(value) -> str:
    t = str(value or "").replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    if not t.strip():
        fail("Type the note itself.")
    if len(t) > MAX_NOTE:
        fail(f"The note is too long (at most {MAX_NOTE:,} characters).")
    return t


def subject_folder(root: Path, subject: str) -> Path:
    """The subject's folder, reusing one whose name differs only in capitals ("physics" -> "Physics")."""
    try:
        for e in sorted(root.iterdir(), key=lambda p: p.name):
            if e.is_dir() and not e.is_symlink() and e.name.casefold() == subject.casefold():
                return e
    except OSError:
        pass
    return root / subject


def add(root: Path, subject: str, topic: str, day: date, teacher: str, body: str) -> Path:
    folder = subject_folder(root, subject)
    subject = folder.name
    target = unique_path(folder / f"{day.isoformat()} {file_safe(topic)}.md")
    content = f"# {topic}\n\nSubject: {subject}\nDate: {show_date(day)}\n" + \
              (f"Teacher: {teacher}\n" if teacher else "") + f"\n{body}\n"
    try:
        folder.mkdir(exist_ok=True)
        with open(target, "x", encoding="utf-8", newline="\n") as f:
            f.write(content)
    except FileExistsError:
        fail(f"{target.name} was made by another program just now. Try again.")
    except OSError as e:
        fail(write_error_message(target, e))
    return target


# ---------- finding and summing up ----------

def dates(start_text, end_text) -> tuple[date | None, date | None]:
    s = " ".join(str(start_text or "").split())
    e = " ".join(str(end_text or "").split())
    start = parse_date(s, "From date") if s else None
    end = parse_date(e, "To date") if e else None
    if start and end and start > end:
        fail("The From date is after the To date.")
    return start, end


def pick(notes: list[Note], subject: str, start, end, terms: list[str]) -> list[Note]:
    out = []
    for n in notes:
        if subject and n.subject.casefold() != subject.casefold():
            continue
        if (start and n.day < start) or (end and n.day > end):
            continue
        if terms:
            hay = (n.topic + "\n" + (n.text or "")).casefold()
            if not all(t in hay for t in terms):
                continue
        out.append(n)
    return out


def need_subject(notes: list[Note], subject: str) -> str:
    import difflib

    names = sorted({n.subject for n in notes}, key=str.casefold)
    hit = next((s for s in names if s.casefold() == subject.casefold()), None)
    if hit:
        return hit
    close = difflib.get_close_matches(subject.casefold(), [s.casefold() for s in names], n=3, cutoff=0.6)
    sug = [s for s in names if s.casefold() in close]
    fail(f"There is no subject \"{subject}\" in this folder." + (f" Did you mean {', '.join(sug)}?" if sug else
                                                                  f" Subjects: {', '.join(names[:12]) or 'none yet'}."))


def first_line(n: Note) -> str:
    if n.text is None:
        return f"({n.kind}: open the file)"
    t = next((ln.strip() for ln in n.body.split("\n") if ln.strip()), "")
    return t if len(t) <= 70 else t[:69] + "\u2026"


def rows(notes: list[Note], root: Path) -> list[list]:
    return [[n.subject, show_date(n.day) + (" (file date)" if n.from_file_date else ""), n.topic, n.kind,
             n.words if n.text is not None else "-", first_line(n), str(n.path.relative_to(root))] for n in notes]


def subjects(notes: list[Note], today: date) -> list[list]:
    groups: dict[str, list[Note]] = {}
    for n in notes:
        groups.setdefault(n.subject, []).append(n)
    out = []
    for s, ns in sorted(groups.items(), key=lambda kv: kv[0].casefold()):
        first, last = min(n.day for n in ns), max(n.day for n in ns)
        weeks = max(1, ((last - first).days // 7) + 1)
        out.append([s, len(ns), show_date(first), show_date(last), (today - last).days,
                    sum(n.words for n in ns), round(len(ns) / weeks, 1)])
    return out


def revision_sheet(subject: str, notes: list[Note]) -> str:
    out = [f"{subject}: revision sheet", ""]
    others = []
    for n in notes:
        if n.text is None:
            others.append(n)
            continue
        out.append(f"=== {show_date(n.day)} \u2014 {n.topic} ===")
        out += n.body.split("\n") + [""]
    if others:
        out.append("Also for this subject (open these files yourself):")
        out += [f"- {show_date(n.day)} {n.topic} ({n.kind}): {n.path.name}" for n in others]
    return "\n".join(out).rstrip() + "\n"


def save_sheet(text: str, target: str, root: Path, subject: str) -> Path:
    default = root / SHEETS / f"{file_safe(subject)} revision sheet.txt"
    if not str(target or "").strip():
        try:
            default.parent.mkdir(exist_ok=True)   # kept apart, so sheets are not listed as notes
        except OSError as e:
            fail(write_error_message(default.parent, e))
    out = output_file(target, default, ".txt", allowed=(".md",))
    try:
        with open(out, "x", encoding="utf-8-sig", newline="\r\n") as f:   # BOM: Notepad shows Urdu correctly
            f.write(text)
    except FileExistsError:
        fail(f"{out.name} was made by another program just now. Try again.")
    except OSError as e:
        fail(write_error_message(out, e))
    return out


def run(v: dict, today: date) -> Result:
    action = v.get("action") or LIST
    if action not in ACTIONS:
        fail("Choose what to do.")
    if action == ADD:
        given = str(v.get("folder") or "").strip().strip('"')
        if given and not Path(given).exists() and Path(given).parent.is_dir():
            try:
                Path(given).mkdir()             # the first note makes the notes folder
            except OSError as e:
                fail(write_error_message(Path(given), e))
    root = need_folder(v.get("folder"), "notes folder")
    if action == ADD:
        subject = subject_name(v.get("subject"))
        topic = topic_text(v.get("topic"))
        dv = " ".join(str(v.get("date") or "").split())
        day = parse_date(dv, "Lecture date") if dv else today
        if day > today:
            fail(f"The lecture date {show_date(day)} is in the future.")
        teacher = " ".join(str(v.get("teacher") or "").split())[:80]
        body = body_text(v.get("text"))
        path = add(root, subject, topic, day, teacher, body)
        notes, _ = scan(root)
        same = [n for n in notes if n.subject.casefold() == subject.casefold()]
        return Result(items=[("Saved", path.name), ("Subject", f"{subject} ({len(same)} notes)"),
                             ("Date", show_date(day)), ("Words", str(len(re.findall(r'\w+', body))))],
                      columns=["Subject", "Date", "Topic", "Kind", "Words", "Starts with", "File"],
                      rows=rows(same, root),
                      note=f"Saved in {path.parent}. It is a plain text (Markdown) file: open it in Notepad to edit.")
    notes, stats = scan(root)
    if not notes:
        fail(f"There are no notes in {root} yet. Choose \"{ADD}\" to add the first one.")
    start, end = dates(v.get("start"), v.get("end"))
    extra = []
    if stats.links:
        extra.append(f"{stats.links} link(s) or junction(s) were not followed")
    if stats.unreadable:
        extra.append(f"{stats.unreadable} place(s) could not be read")
    tail = (" " + "; ".join(extra) + ".") if extra else ""
    if action == SUBJECTS:
        table = subjects(pick(notes, "", start, end, []), today)
        return Result(items=[("Subjects", str(len(table))), ("Notes", str(sum(r[1] for r in table))),
                             ("Most behind", max(table, key=lambda r: r[4])[0] + f" (last note {max(r[4] for r in table)} days ago)"
                              if table else "-")],
                      columns=["Subject", "Notes", "First", "Last", "Days since last", "Words", "Notes a week"],
                      rows=table, note="Days since last shows which subject has not had a note for a while." + tail)
    subj = need_subject(notes, subject_name(v.get("subject"), required=action == REVISION)) \
        if " ".join(str(v.get("subject") or "").split()) or action == REVISION else ""
    terms = [t.casefold() for t in str(v.get("find") or "").split()][:20]
    chosen = pick(notes, subj, start, end, terms)
    if action == LIST:
        unread = sum(1 for n in chosen if n.text is None)
        return Result(items=[("Notes", f"{len(chosen)} of {len(notes)}"), ("Subject", subj or "all"),
                             ("Dates", f"{show_date(start) if start else 'start'} to {show_date(end) if end else 'today'}"),
                             ("Files not read (PDF, slides, photos)", str(unread))],
                      columns=["Subject", "Date", "Topic", "Kind", "Words", "Starts with", "File"],
                      rows=rows(chosen, root),
                      note="Words are searched in the topic and in .md, .txt and .docx notes." + tail)
    if not chosen:
        fail(f"No {subj} notes match these dates and words.")
    sheet = revision_sheet(subj, chosen)
    items = [("Subject", subj), ("Notes in the sheet", str(sum(1 for n in chosen if n.text is not None))),
             ("Words", f"{sum(n.words for n in chosen):,}"),
             ("From", f"{show_date(chosen[0].day)} to {show_date(chosen[-1].day)}")]
    if v.get("save"):
        out = save_sheet(sheet, v.get("save_to"), root, subj)
        items.append(("Saved", str(out)))
    return Result(items=items, text=sheet, note="Notes in date order. Copy the text, or tick Save to keep it as a file." + tail)

