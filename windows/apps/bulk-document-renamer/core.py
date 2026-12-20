"""Bulk Document Renamer core: rename Word, PDF and text files after the title written inside them.

Where the title comes from, in order:
- Word (.docx): the Title in File > Info (document properties), else the first paragraph styled
  Title or Heading 1, else the first line of text;
- PDF: the Title property, else the first line of text on page 1 (scanned PDFs have no text);
- text (.txt, .md): the first line that has letters.
Titles that are only a program's leftovers ("Microsoft Word - report.docx", "Untitled", "Document1")
are ignored. Renaming goes through temporary names so swaps work, and an undo log is saved.
"""
from __future__ import annotations

import csv
import os
import re
import codecs
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

from smallapps_win.files import WalkStats, walk_files
from smallapps_win.spec import InputError, fail

DOC_EXT = (".docx", ".pdf", ".txt", ".md")
SOURCES = ["Title property first, then the first heading or line", "First heading or line of text only"]
LOG = "document-rename-log.csv"
INVALID = re.compile(r'[<>"\\|?*\x00-\x1f]')
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
JUNK = re.compile(r"^(untitled|document\s*\d*|new document|microsoft word\s*-?\s*document\d*|title|slide\s*\d+|"
                  r"page\s*\d+|presentation\d*|book\d*|draft)$", re.IGNORECASE)
MAX_PART = 50 * 1024 * 1024
MAX_FILES = 5000
MAX_NAME = 255
TEMP = ".~renaming~"
TOKEN = re.compile(r"\{(title|name|date)\}")


def list_docs(folder: Path, subfolders: bool, types: tuple[str, ...] = DOC_EXT,
              stats: WalkStats | None = None) -> list[Path]:
    """Documents in the folder (and subfolders). Links and junctions are never followed, so a scan cannot
    leave the chosen folder or loop; they and unreadable folders are counted in `stats`."""
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    out = []
    for p in walk_files(folder, recursive=subfolders, stats=stats):
        n = p.name
        if p.suffix.lower() in types and not n.startswith(("~$", TEMP)) and n != LOG:
            out.append(p)
            if len(out) > MAX_FILES:
                fail(f"More than {MAX_FILES:,} documents found. Choose a smaller folder.")
    return out


def clean_title(raw: str) -> str:
    """Leftovers removed: 'Microsoft Word - Budget 2025.docx' -> 'Budget 2025'; markdown '# ' dropped."""
    t = " ".join((raw or "").replace("\u00a0", " ").replace("\ufffd", "").split())  # no unreadable-byte marks
    t = re.sub(r"^(microsoft (word|powerpoint|excel)\s*-\s*)", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\.(docx?|pdf|txt|rtf|odt)$", "", t, flags=re.IGNORECASE)
    t = t.lstrip("#").strip()
    if not re.search(r"[^\W\d_]", t) or JUNK.match(t):
        return ""
    return t


def safe_name(title: str, max_len: int) -> str:
    """A Windows-safe file name from a title: ':' and '/' become dashes, forbidden characters go,
    and a long title is cut at a word break."""
    t = title.replace(":", " -").replace("/", "-")
    t = INVALID.sub("", t)
    t = " ".join(t.split())
    if len(t) > max_len:
        cut = t[:max_len + 1]
        t = cut[:cut.rfind(" ")] if " " in cut[:max_len] else t[:max_len]
    t = t.strip(" .-")
    if t.split(".")[0].upper() in RESERVED:
        t = f"{t} (document)"
    return t


def _local(tag) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def docx_title(path: Path, use_property: bool) -> tuple[str, str]:
    """(title, where it came from)."""
    try:
        z = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError):
        raise ValueError("not a readable .docx (or password protected)")
    with z:
        names = set(z.namelist())

        def part(name):
            if z.getinfo(name).file_size > MAX_PART:
                raise ValueError("too large to read")
            try:
                return ET.fromstring(z.read(name))
            except ET.ParseError:
                raise ValueError("damaged document")

        if use_property and "docProps/core.xml" in names:
            t = clean_title(next((el.text or "" for el in part("docProps/core.xml").iter() if _local(el.tag) == "title"), ""))
            if t:
                return t, "title property"
        if "word/document.xml" not in names:
            raise ValueError("no document text inside")
        styles = {}
        if "word/styles.xml" in names:
            for st in part("word/styles.xml").iter():
                if _local(st.tag) == "style":
                    sid = next((v for k, v in st.attrib.items() if _local(k) == "styleId"), "")
                    nm = next((v for el in st if _local(el.tag) == "name" for k, v in el.attrib.items() if _local(k) == "val"), "")
                    styles[sid] = nm.lower()
        first = ""
        for p in part("word/document.xml").iter():
            if _local(p.tag) != "p":
                continue
            text = "".join(el.text or "" for el in p.iter() if _local(el.tag) == "t")
            t = clean_title(text)
            if not t:
                continue
            sid = next((v for el in p.iter() if _local(el.tag) == "pStyle" for k, v in el.attrib.items() if _local(k) == "val"), "")
            name = styles.get(sid, sid.lower())
            if name in ("title", "heading 1", "heading1"):
                return t, "heading"
            if not first:
                first = t
        if first:
            return first, "first line"
    raise ValueError("no title or text inside")


def pdf_title(path: Path, use_property: bool) -> tuple[str, str]:
    from smallapps_win.pdf import open_pdf

    try:
        r = open_pdf(path)
    except InputError as e:
        raise ValueError(str(e).rstrip("."))
    if use_property:
        try:
            t = clean_title(str((r.metadata or {}).get("/Title") or ""))
        except Exception:  # noqa: BLE001 - a damaged info dictionary just means no title
            t = ""
        if t:
            return t, "title property"
    try:
        text = r.pages[0].extract_text() or "" if len(r.pages) else ""
    except Exception:  # noqa: BLE001
        text = ""
    for line in text.splitlines():
        t = clean_title(line)
        if t:
            return t, "first line"
    raise ValueError("no title or text inside (a scanned PDF?)")


def decode_start(raw: bytes) -> str:
    """Text of the first bytes of a file: UTF-16 (with its mark), UTF-8 (a character cut off at the end of the
    sample is dropped, not a reason to give up), else Windows-1252 (old Notepad files)."""
    encs = ("utf-16",) if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig",)
    for enc in encs:
        try:
            return codecs.getincrementaldecoder(enc)().decode(raw, final=False)
        except UnicodeDecodeError:
            continue
    return raw.decode("cp1252", errors="replace")


def text_title(path: Path) -> tuple[str, str]:
    try:
        with open(path, "rb") as f:
            raw = f.read(64 * 1024)
    except OSError as e:
        raise ValueError(e.strerror or str(e))
    text = decode_start(raw)
    for line in text.splitlines():
        t = clean_title(line)
        if t:
            return t, "first line"
    raise ValueError("no text inside")


def read_title(path: Path, use_property: bool) -> tuple[str, str]:
    ext = path.suffix.lower()
    if ext == ".docx":
        return docx_title(path, use_property)
    if ext == ".pdf":
        return pdf_title(path, use_property)
    return text_title(path)


def plan(paths: list[Path], template: str, use_property: bool, max_len: int) -> list[dict]:
    """One row per document: path, title, source, new name ('' if skipped) and status.

    New names never clash with a file that stays (another file, a skipped document) or with each other;
    a document may take the name of another document that is itself being renamed (they swap safely)."""
    if "{title}" not in (template or ""):
        fail("The name pattern must contain {title}.")
    rows = []
    for p in paths:
        row = {"path": p, "title": "", "source": "", "stem": "", "new": "", "status": ""}
        rows.append(row)
        try:
            title, source = read_title(p, use_property)
        except ValueError as e:
            row["status"] = f"skipped: {e}"
            continue
        date = datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d")
        parts = {"title": safe_name(title, max_len), "name": p.stem, "date": date}
        stem = TOKEN.sub(lambda m: parts[m.group(1)], template)  # one pass: a title holding "{date}" stays as is
        stem = " ".join(INVALID.sub("", stem.replace(":", " -").replace("/", "-")).split()).strip(" .")
        row["title"], row["source"], row["stem"] = title, source, stem
        if not stem:
            row["status"] = "skipped: the title has no usable characters"
    by_folder: dict[str, list[dict]] = {}
    for row in rows:
        by_folder.setdefault(os.path.normcase(str(row["path"].parent)), []).append(row)
    for group in by_folder.values():
        folder = group[0]["path"].parent
        moving = {r["path"].name.lower() for r in group if r["stem"]}
        taken = {x.name.lower() for x in folder.iterdir()} - moving  # files that keep their names
        for r in group:  # a document already named after its title keeps its name
            if r["stem"] and (r["stem"] + r["path"].suffix).lower() == r["path"].name.lower():
                r["new"], r["status"] = r["path"].name, "unchanged"
                taken.add(r["path"].name.lower())
        for r in group:
            if not r["stem"] or r["status"]:
                continue
            ext = r["path"].suffix
            new, n = r["stem"] + ext, 2
            while new.lower() in taken:
                new = f"{r['stem']} ({n}){ext}"
                n += 1
            if len(new) > MAX_NAME:
                r["new"], r["status"] = "", f"skipped: the new name would be longer than {MAX_NAME} characters"
                taken.add(r["path"].name.lower())
                continue
            taken.add(new.lower())
            if new.lower() == r["path"].name.lower():
                r["new"], r["status"] = r["path"].name, "unchanged"
            else:
                r["new"], r["status"] = new, "ok"
    return rows


def apply(rows: list[dict], log_path: Path | None) -> int:
    """Rename through temporary names (so swaps work); on any error every file is put back."""
    todo = [(r["path"], r["path"].with_name(r["new"])) for r in rows if r["status"] == "ok"]
    for old, new in todo:
        if not old.exists():
            fail(f"{old.name} is no longer there. Preview again.")
    temps, done = [], []
    try:
        for i, (old, new) in enumerate(todo):
            tmp = old.with_name(f"{TEMP}{i}~{old.name}")
            old.rename(tmp)
            temps.append((tmp, new, old))
        for tmp, new, old in temps:
            if new.exists():
                raise FileExistsError(0, f"{new.name} appeared while renaming")
            tmp.rename(new)
            done.append(tmp)
    except OSError as e:
        for tmp, new, old in temps:
            try:
                (new if tmp in done else tmp).rename(old)
            except OSError:
                pass
        fail(f"Renaming stopped ({e.strerror or e}); the files were put back under their old names.")
    if log_path and temps:
        try:
            with open(log_path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(["folder", "old", "new"])
                for _, new, old in temps:
                    w.writerow([str(old.parent.relative_to(log_path.parent)), old.name, new.name])
        except OSError as e:
            fail(f"The {len(temps)} documents were renamed, but the undo log could not be saved "
                 f"({e.strerror or e}).")
    return len(temps)


def is_own_log(path: Path) -> bool:
    """True when the file starts with this app's undo-log header, so a new log may replace it."""
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            return f.readline().strip() == "folder,old,new"
    except (OSError, UnicodeDecodeError):
        return False


def undo(root: Path) -> tuple[int, list[str]]:
    """Give the documents their old names back. Returns (renamed back, log names no longer found)."""
    log = root / LOG
    if not log.is_file():
        fail("No rename log found in this folder, so there is nothing to undo.")
    try:
        with open(log, newline="", encoding="utf-8-sig") as f:
            entries = [(r["folder"], r["old"], r["new"]) for r in csv.DictReader(f)]
    except (KeyError, csv.Error, UnicodeDecodeError, OSError):
        fail(f"{LOG} is not a log from this app.")
    rows, missing = [], []
    for folder, old, new in entries:
        d = (root / folder).resolve()
        if root.resolve() not in (d, *d.parents) or "/" in old or "\\" in old or "/" in new or "\\" in new:
            fail(f"{LOG} has an entry outside this folder; it was not made by this app.")
        if (d / new).is_file():
            if (d / old).exists():
                fail(f"Cannot undo: {old} exists again in {d}. Move it away first.")
            rows.append({"path": d / new, "new": old, "status": "ok"})
        else:
            missing.append(os.path.join(folder, new) if folder not in ("", ".") else new)
    n = apply(rows, None)
    log.unlink()
    return n, missing
