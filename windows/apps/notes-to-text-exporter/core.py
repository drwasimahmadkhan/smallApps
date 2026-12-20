"""Notes to Text Exporter core: notes exported from OneNote and other note apps, turned into plain .txt files.

Read: OneNote pages exported as Word (.docx) or Single File Web Page (.mht/.mhtml), web pages (.htm/.html),
Evernote exports (.enex, many notes in one file) and Google Keep notes from Google Takeout (.json).
OneNote's own .one/.onepkg files are a closed format and are reported with the way to export them.
Written: one .txt per note in a new folder, or every note in one .txt file. Nothing is ever overwritten.
"""
from __future__ import annotations

import email
import email.policy
import html as _html
import json
import os
import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

from smallapps_win.files import (WalkStats, move_no_replace, remove_partial, split_paths, unique_path, walk_files,
                                 write_error_message)
from smallapps_win.spec import InputError, Result, fail

READ = {".docx", ".htm", ".html", ".mht", ".mhtml", ".enex", ".json"}
ONENOTE = {".one", ".onepkg", ".onetoc2"}
MAX_FILE = 200 * 1024 * 1024   # an .enex of a whole notebook can be big
MAX_NOTES = 20_000
OUT_NAME = "Notes as text"
EACH, ONE_FILE = "One .txt file per note", "All notes in one .txt file"
MODES = [EACH, ONE_FILE]
ENCODINGS = {"UTF-8 with BOM (best for Notepad and Excel)": ("utf-8-sig", True),
             "UTF-8": ("utf-8", True), "Windows-1252 (ANSI, for old programs)": ("cp1252", False)}
ENDINGS = {"Windows (CRLF)": "\r\n", "Mac / Linux (LF)": "\n"}


@dataclass
class Note:
    title: str
    text: str
    source: Path
    when: datetime | None = None
    tags: list[str] = field(default_factory=list)


# ---------- HTML (and Evernote's ENML) to text ----------
BLOCK = {"p", "div", "section", "article", "header", "footer", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6",
         "ul", "ol", "table", "pre", "hr", "address", "figure", "dl", "dt", "dd", "en-note", "body"}
SKIP = {"script", "style", "head", "title", "noscript", "template", "svg", "object"}


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.skip = 0
        self.pre = 0
        self.lists: list[list] = []   # [kind, counter]
        self.cell = False
        self.in_cell = 0
        self.title = ""
        self.in_title = False
        self.links: list[str | None] = []

    def nl(self, n: int = 1):
        text = "".join(self.out)
        line = text[text.rfind("\n") + 1:]
        if self.in_cell:  # paragraphs inside a table cell stay on the row's line
            if line and not line.endswith((" ", "\t")):
                self.out.append(" ")
            return
        if re.fullmatch(r"\s*(-|\d+\.) ", line):  # <li><p>text</p>: the text goes after the bullet
            return
        have = len(text) - len(text.rstrip("\n"))
        if text.strip() and have < n:
            self.out.append("\n" * (n - have))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self.in_title = True
        if tag in SKIP:
            self.skip += 1
            return
        if self.skip:
            return
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6", "p", "pre", "blockquote", "table", "ul", "ol", "hr"):
            self.nl(2 if not self.lists else 1)
        elif tag in BLOCK:
            self.nl()
        if tag == "pre":
            self.pre += 1
        elif tag in ("ul", "ol"):
            self.lists.append([tag, 0])
        elif tag == "li":
            self.nl()
            depth = max(len(self.lists) - 1, 0)
            if self.lists and self.lists[-1][0] == "ol":
                self.lists[-1][1] += 1
                self.out.append("  " * depth + f"{self.lists[-1][1]}. ")
            else:
                self.out.append("  " * depth + "- ")
        elif tag == "br":
            self.out.append("\n")
        elif tag == "tr":
            self.in_cell = 0
            self.nl()
            self.cell = False
        elif tag in ("td", "th"):
            self.in_cell = 0
            text = "".join(self.out[-1:])
            if self.cell:
                if text.endswith(" "):
                    self.out[-1] = text.rstrip(" ")
                self.out.append("\t")
            self.cell = True
            self.in_cell = 1
        elif tag == "hr":
            self.out.append("-" * 20)
            self.nl()
        elif tag == "en-todo":
            self.out.append("[x] " if str(a.get("checked", "")).lower() == "true" else "[ ] ")
        elif tag == "input" and (a.get("type") or "").lower() == "checkbox":
            self.out.append("[x] " if "checked" in a else "[ ] ")
        elif tag == "en-media":
            self.out.append(f"[attachment: {a.get('type') or 'file'}]")
        elif tag == "img":
            alt = " ".join((a.get("alt") or "").split())
            self.out.append(f"[picture{': ' + alt if alt else ''}]")
        elif tag == "a":
            href = (a.get("href") or "").strip()
            self.links.append(href if re.match(r"https?://", href, re.IGNORECASE) else None)
            self.link_start = len("".join(self.out))

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag in SKIP:
            self.skip = max(self.skip - 1, 0)
            return
        if self.skip:
            return
        if tag == "pre":
            self.pre = max(self.pre - 1, 0)
        if tag in ("td", "th", "table"):
            self.in_cell = 0
        if tag in ("ul", "ol") and self.lists:
            self.lists.pop()
        if tag == "a" and self.links:
            href = self.links.pop()
            shown = "".join(self.out)[getattr(self, "link_start", 0):].strip()
            if href and shown and href.rstrip("/") != shown.rstrip("/"):
                self.out.append(f" ({href})")
        if tag in BLOCK or tag in ("li", "tr"):
            self.nl(2 if tag in ("h1", "h2", "h3", "h4", "h5", "h6", "p", "pre", "blockquote", "table", "ul", "ol")
                    and not self.lists else 1)

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        if self.skip:
            return
        if self.pre:
            self.out.append(data)
            return
        text = re.sub(r"[ \t\r\n\f\v]+", " ", data)
        if not text.strip() and (not self.out or self.out[-1].endswith(("\n", "\t", " "))):
            return
        last = "".join(self.out[-1:])
        if last.endswith(("\n", "\t")) or not self.out:
            text = text.lstrip()
        self.out.append(text)


def tidy(text: str) -> str:
    """No spaces at line ends, at most one empty line in a row, nothing at the start or end."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ").replace("\u200b", "")
    lines = [ln.rstrip() for ln in text.split("\n")]
    out: list[str] = []
    for ln in lines:
        if ln or (out and out[-1]):
            out.append(ln)
    return "\n".join(out).strip("\n")


def html_to_text(markup: str) -> tuple[str, str]:
    """(title, text) of an HTML page."""
    p = _Text()
    try:
        p.feed(markup)
        p.close()
    except Exception:  # HTMLParser can raise on broken markup in old Pythons
        pass
    return " ".join(_html.unescape(p.title).split()), tidy("".join(p.out))


# ---------- the readers ----------
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def read_docx(path: Path) -> list[Note]:
    import xml.etree.ElementTree as ET

    try:
        with zipfile.ZipFile(path) as z:
            info = z.getinfo("word/document.xml")
            if info.file_size > MAX_FILE:
                fail("the text inside is too large")
            root = ET.fromstring(z.read(info))
            core_xml = z.read("docProps/core.xml") if "docProps/core.xml" in z.namelist() else b""
    except (zipfile.BadZipFile, KeyError):
        fail("not a Word .docx file (or it is password protected)")
    except ET.ParseError:
        fail("the Word file is damaged")
    lines: list[str] = []

    def para_text(p) -> str:
        parts = []
        for el in p.iter():
            if el.tag == W + "t":
                parts.append(el.text or "")
            elif el.tag == W + "tab":
                parts.append("\t")
            elif el.tag in (W + "br", W + "cr"):
                parts.append("\n")
        return "".join(parts)

    def walk(parent):
        for el in parent:
            if el.tag == W + "p":
                t = para_text(el)
                ppr = el.find(W + "pPr")
                style = ppr.find(W + "pStyle") if ppr is not None else None
                listed = ppr is not None and (ppr.find(W + "numPr") is not None or (style is not None and re.match(
                    r"List ?(Bullet|Number|Paragraph)", style.get(W + "val", ""), re.IGNORECASE)))
                if listed and t.strip():
                    lvl = ppr.find(f"{W}numPr/{W}ilvl")
                    depth = int(lvl.get(W + "val", "0")) if lvl is not None and lvl.get(W + "val", "0").isdigit() else 0
                    t = "  " * min(depth, 8) + "- " + t
                lines.append(t)
            elif el.tag == W + "tbl":
                for tr in el.iter(W + "tr"):
                    cells = [" ".join(para_text(p) for p in tc.iter(W + "p")).strip() for tc in tr.findall(W + "tc")]
                    lines.append("\t".join(cells))
                lines.append("")
            elif el.tag in (W + "sdt", W + "sdtContent", W + "body", W + "customXml"):
                walk(el)

    body = root.find(W + "body")
    walk(body if body is not None else root)
    text = tidy("\n".join(lines))
    title = ""
    when = None
    if core_xml:
        m = re.search(rb"<dc:title>([^<]*)</dc:title>", core_xml)
        title = _html.unescape(m.group(1).decode("utf-8", "replace")).strip() if m else ""
        m = re.search(rb"<dcterms:modified[^>]*>([^<]+)<", core_xml)
        when = parse_iso(m.group(1).decode()) if m else None
    return [Note(title or path.stem, text, path, when)]


def parse_iso(s: str) -> datetime | None:
    s = s.strip()
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y%m%dT%H%M%SZ", "%Y-%m-%dT%H:%M:%S.%fZ"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def _decode_html(raw: bytes) -> str:
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", "replace")
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", "replace")
    m = re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", raw[:4096], re.IGNORECASE)
    for enc in ([m.group(1).decode("ascii", "ignore")] if m else []) + ["utf-8"]:
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("cp1252", "replace")


def read_html(path: Path, raw: bytes) -> list[Note]:
    title, text = html_to_text(_decode_html(raw))
    return [Note(title or path.stem, text, path)]


def read_mht(path: Path, raw: bytes) -> list[Note]:
    """A Single File Web Page (what OneNote's 'Export > Single File Web Page' makes): the first HTML part."""
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    for part in msg.walk():
        if part.get_content_type() == "text/html":
            try:
                markup = part.get_content()
            except (LookupError, ValueError):
                markup = (part.get_payload(decode=True) or b"").decode("cp1252", "replace")
            title, text = html_to_text(markup)
            when = None
            if msg["Date"]:
                try:
                    when = email.utils.parsedate_to_datetime(str(msg["Date"]))
                except (TypeError, ValueError):
                    when = None
            return [Note(title or path.stem, text, path, when)]
    fail("no web page inside (not a Single File Web Page)")


def read_enex(path: Path, raw: bytes) -> list[Note]:
    """Evernote export: many <note> elements, each with a title and ENML (XHTML) content."""
    import xml.etree.ElementTree as ET

    if b"<!ENTITY" in raw[:65536]:
        fail("it declares its own XML entities, which Evernote exports never do")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as e:
        fail(f"the Evernote file is damaged ({e})")
    notes = []
    for n in root.iter("note"):
        title = " ".join((n.findtext("title") or "").split())
        _, text = html_to_text(n.findtext("content") or "")
        when = parse_iso(n.findtext("updated") or n.findtext("created") or "")
        tags = [" ".join((t.text or "").split()) for t in n.findall("tag") if (t.text or "").strip()]
        notes.append(Note(title or f"{path.stem} {len(notes) + 1}", text, path, when, tags))
    if not notes:
        fail("no notes inside (not an Evernote export)")
    return notes


def read_keep(path: Path, raw: bytes, with_bin: bool) -> list[Note]:
    """A Google Keep note from Google Takeout (one .json per note)."""
    try:
        d = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        fail("not a Google Keep note (the JSON could not be read)")
    if not isinstance(d, dict) or not ({"textContent", "listContent"} & set(d)):
        fail("not a Google Keep note (no note text inside)")
    if d.get("isTrashed") and not with_bin:
        return []
    lines = []
    if d.get("textContent"):
        lines.append(str(d["textContent"]))
    for item in d.get("listContent") or []:
        if isinstance(item, dict):
            lines.append(("[x] " if item.get("isChecked") else "[ ] ") + " ".join(str(item.get("text", "")).split()))
    when = None
    usec = d.get("userEditedTimestampUsec") or d.get("createdTimestampUsec")
    if isinstance(usec, (int, float)) and 0 < usec < 4e15:
        when = datetime.fromtimestamp(usec / 1e6, tz=timezone.utc)
    tags = [str(lb.get("name")) for lb in d.get("labels") or [] if isinstance(lb, dict) and lb.get("name")]
    title = " ".join(str(d.get("title") or "").split())
    return [Note(title or path.stem, tidy("\n".join(lines)), path, when, tags)]


def read_notes(path: Path, with_bin: bool = False) -> list[Note]:
    ext = path.suffix.lower()
    if ext in ONENOTE:
        fail("OneNote's own file format cannot be read. In OneNote choose File > Export, pick the page or "
             "section and save it as Word Document (.docx) or Single File Web Page (.mht), then use that file")
    if ext == ".pdf":
        fail("a PDF; use the PDF Text Extractor app for PDFs")
    if ext not in READ:
        fail("not a note file this app reads (.docx, .mht, .html, .enex or Google Keep .json)")
    try:
        size = path.stat().st_size
        if size > MAX_FILE:
            fail(f"larger than {MAX_FILE // (1024 * 1024)} MB")
        if ext == ".docx":
            return read_docx(path)
        raw = path.read_bytes()
    except PermissionError:
        fail("could not be opened (close it in the other program)")
    except OSError as e:
        fail(f"could not be read ({e.strerror or e})")
    if ext in (".htm", ".html"):
        return read_html(path, raw)
    if ext in (".mht", ".mhtml"):
        return read_mht(path, raw)
    if ext == ".enex":
        return read_enex(path, raw)
    return read_keep(path, raw, with_bin)


# ---------- choosing the files ----------
def find_sources(files_text: str, folder_text: str, out_folder: Path | None) -> tuple[list[Path], Path | None, WalkStats]:
    files_text, folder_text = (files_text or "").strip(), " ".join(str(folder_text or "").split()).strip('"')
    stats = WalkStats()
    if files_text and folder_text:
        fail("Choose files or a folder, not both.")
    if folder_text:
        root = Path(folder_text)
        if not root.is_dir():
            fail(f"Folder not found: {root}")
        found = [p for p in walk_files(root, True, skip=[out_folder] if out_folder else [], skip_names=[OUT_NAME],
                                       stats=stats) if p.suffix.lower() in READ | ONENOTE]
        # a Google Takeout Keep folder holds note.json and note.html for every note: read the .json only
        stems = {(p.parent, p.stem.lower()) for p in found if p.suffix.lower() == ".json"}
        found = [p for p in found if not (p.suffix.lower() in (".htm", ".html") and (p.parent, p.stem.lower()) in stems)]
        if not found:
            fail(f"No note files (.docx, .mht, .html, .enex, .json) in {root}.")
        return found, root, stats
    if files_text:
        return split_paths(files_text, "note files"), None, stats
    fail("Choose the note files, or a folder of them.")


# ---------- writing ----------
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def safe_name(title: str, fallback: str) -> str:
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", title)
    s = " ".join(s.split()).strip(". ")[:80].rstrip(". ")
    if not s or s.split(".")[0].upper() in RESERVED:
        s = fallback
    return s


def note_text(n: Note, header: bool) -> str:
    if not header:
        return n.text
    top = [n.title]
    if n.when:
        top.append((n.when.astimezone() if n.when.tzinfo else n.when).strftime("%d-%m-%Y %H:%M"))  # this PC's time
    if n.tags:
        top.append("Tags: " + ", ".join(n.tags))
    return "\n".join(top + ["=" * min(max(len(n.title), 10), 60), "", n.text]).rstrip("\n")


def encode(text: str, encoding: str, ending: str) -> tuple[bytes, int]:
    """Bytes to write, and how many characters the chosen encoding could not hold (written as ?)."""
    text = text.replace("\n", ending)
    codec, full = ENCODINGS[encoding]
    if full:
        return text.encode(codec), 0
    bad = sum(1 for ch in text if not _fits(ch, codec))
    return text.encode(codec, errors="replace"), bad


def _fits(ch: str, codec: str) -> bool:
    try:
        ch.encode(codec)
        return True
    except UnicodeEncodeError:
        return False


def write_file(dest: Path, data: bytes, when: datetime | None, set_date: bool) -> None:
    tmp = dest.with_name(dest.name + ".part")
    try:
        tmp.write_bytes(data)
        move_no_replace(tmp, dest)
    except FileExistsError:
        remove_partial(tmp)
        fail(f"{dest.name} appeared while the notes were being written. Nothing was replaced; run it again.")
    except OSError as e:
        remove_partial(tmp)
        fail(write_error_message(dest, e))
    if set_date and when:
        try:
            ts = when.timestamp()
            os.utime(dest, (ts, ts))
        except (OSError, OverflowError, ValueError):
            pass


def run(v: dict) -> Result:
    mode = v.get("mode") or EACH
    if mode not in MODES:
        fail("Choose how to save the notes.")
    enc = v.get("encoding") or next(iter(ENCODINGS))
    ending = ENDINGS.get(v.get("endings") or "Windows (CRLF)")
    if enc not in ENCODINGS or ending is None:
        fail("Choose the text encoding and line endings.")
    out_text = " ".join(str(v.get("out") or "").split()).strip('"')
    if out_text and not Path(out_text).is_dir():
        fail(f"Folder not found: {out_text}")
    sources, root, stats = find_sources(v.get("files"), v.get("folder"), None)
    base = Path(out_text) if out_text else (root.parent if root else sources[0].parent)
    header, set_date, with_bin = bool(v.get("header")), bool(v.get("set_date")), bool(v.get("with_bin"))

    notes: list[Note] = []
    problems: list[list] = []
    for src in sources:
        try:
            got = read_notes(src, with_bin)
        except InputError as e:
            problems.append([src.name, "Not read", str(e)])
            continue
        if not got and src.suffix.lower() == ".json":
            problems.append([src.name, "Skipped", "in Google Keep's bin (tick 'Include notes in the bin')"])
        notes += got
        if len(notes) > MAX_NOTES:
            fail(f"More than {MAX_NOTES:,} notes. Choose fewer files or a smaller folder.")
    empty = [n for n in notes if not n.text.strip()]
    if not notes:
        detail = "; ".join(f"{p[0]}: {p[2]}" for p in problems[:3])
        fail("No notes could be read." + (f" {detail}." if detail else ""))

    rows: list[list] = []
    replaced = 0
    if mode == ONE_FILE:
        stem = root.name if root else (sources[0].stem if len(sources) == 1 else "All notes")
        dest = unique_path(base / f"{safe_name(stem, 'All notes')} - notes.txt")
        sep = "\n\n" + "-" * 40 + "\n\n"
        data, replaced = encode(sep.join(note_text(n, True) for n in notes) + "\n", enc, ending)
        write_file(dest, data, None, False)
        rows = [[n.source.name, n.title, f"{len(n.text):,}", ""] for n in notes]
        saved = ("Saved as", str(dest))
    else:
        out_dir = unique_path(base / OUT_NAME)
        try:
            out_dir.mkdir()
        except OSError as e:
            fail(write_error_message(out_dir, e))
        for k, n in enumerate(notes, 1):
            sub = out_dir
            if root:
                rel = n.source.parent.relative_to(root)
                if rel.parts:
                    sub = out_dir / rel
                    sub.mkdir(parents=True, exist_ok=True)
            dest = unique_path(sub / (safe_name(n.title, f"Note {k}") + ".txt"))
            data, bad = encode(note_text(n, header) + "\n", enc, ending)
            replaced += bad
            write_file(dest, data, n.when, set_date)
            rows.append([n.source.name, n.title, f"{len(n.text):,}", str(dest.relative_to(out_dir))])
        saved = ("Saved in folder", str(out_dir))
    notes_out = [f"{len(sources):,} file(s) looked at."]
    if empty:
        notes_out.append(f"{len(empty)} note(s) had no text (pictures or attachments only) and were saved empty.")
    if replaced:
        notes_out.append(f"{replaced:,} character(s) that {enc.split(' (')[0]} cannot hold were written as ?. "
                         "Choose UTF-8 to keep them.")
    if stats.links or stats.unreadable:
        notes_out.append(f"Not followed: {stats.links} link(s)/junction(s); {stats.unreadable} unreadable item(s).")
    if problems:
        notes_out.append(f"{len(problems)} file(s) were not read (listed at the end).")
    return Result(items=[("Notes saved", f"{len(notes):,}"), saved, ("Files not read", str(len(problems)))],
                  columns=["File", "Note", "Characters", "Saved as"], rows=rows + [[p[0], p[1], "", p[2]] for p in problems],
                  note=" ".join(notes_out))
