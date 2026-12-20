"""Contract Clause Finder core: find clauses by their key words across Word, PDF and text documents.

Each clause type is a name and the words or phrases that signal it ("Termination: terminate,
termination"). Documents are split into paragraphs (PDF pages into paragraphs by blank lines,
numbered clause starts and sentence ends) and every paragraph that holds a key word is listed with
where it is, its clause number if it starts with one, and the text around the match. The overview
shows which documents lack a clause, such as a contract with no governing law.
This is a key-word search, not legal advice: a clause worded without the listed words is not found.
"""
from __future__ import annotations

import os
import re
import stat
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from smallapps_win.files import split_paths
from smallapps_win.spec import InputError, fail

DOC_EXT = (".docx", ".pdf", ".txt")
MAX_FILES = 2000
MAX_PART = 100 * 1024 * 1024
MAX_TYPES = 40
DEFAULT_CLAUSES = """Termination: terminat*
Notice period: notice period, days' notice, days notice, written notice
Payment terms: payment, invoice, fee, fees, rent, consideration
Late payment and penalty: late payment, penalty, surcharge, interest at
Confidentiality: confidential*, non-disclosure
Indemnity: indemn*, hold harmless
Limitation of liability: limitation of liability, shall not be liable, liability shall not exceed
Governing law: governing law, laws of, governed by
Disputes and arbitration: arbitrat*, dispute*, courts of, jurisdiction
Force majeure: force majeure, act of god
Renewal: renew*, extension
Non-compete: non-compete, compete, solicit
Security deposit: security deposit, deposit, advance
Stamp duty: stamp duty, stamp paper"""
NUMBER = re.compile(r"^\s*((?:clause|article|section)\s+\d+(?:\.\d+)*|\d+(?:\.\d+)*)[.):]?\s", re.IGNORECASE)


def is_link(path) -> bool:
    """A symlink or a Windows junction. These are never followed, so a scan cannot leave the chosen
    folder or loop (os.walk and scandir only skip symlinks; they walk into junctions)."""
    try:
        st = os.lstat(path)
    except OSError:
        return True
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == 0xA0000003  # IO_REPARSE_TAG_MOUNT_POINT


def gather(files: str, folder: str, subfolders: bool) -> list[Path]:
    out: list[Path] = []
    if (files or "").strip():
        out += split_paths(files, "documents", suffixes=DOC_EXT)
    f = (folder or "").strip().strip('"')
    if f:
        root = Path(f)
        if not root.is_dir():
            fail(f"Folder not found: {root}")
        for dirpath, dirs, names in os.walk(root):
            dirs[:] = sorted(d for d in dirs if not is_link(Path(dirpath) / d)) if subfolders else []
            for n in sorted(names, key=str.lower):
                p = Path(dirpath) / n
                if p.suffix.lower() in DOC_EXT and not n.startswith("~$") and not is_link(p):
                    out.append(p)
    if not (files or "").strip() and not f:
        fail("Choose documents or a folder.")
    seen, uniq = set(), []
    for p in out:
        k = os.path.normcase(str(p.resolve()))
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    if not uniq:
        fail("No documents found (.docx, .pdf or .txt). Old .doc files must be saved as .docx first.")
    if len(uniq) > MAX_FILES:
        fail(f"{len(uniq):,} documents is more than {MAX_FILES:,}. Choose a smaller folder.")
    return uniq


def parse_clauses(text: str) -> list[tuple[str, list[str]]]:
    """'Name: word, phrase' lines -> [(name, [words])]."""
    out = []
    for n, line in enumerate((text or "").splitlines(), 1):
        if not line.strip():
            continue
        if ":" not in line:
            fail(f'Line {n} "{line.strip()[:40]}" needs a name and key words, e.g. Termination: terminate, termination')
        name, words = line.split(":", 1)
        name = " ".join(name.split())
        kws = [" ".join(w.split()) for w in words.split(",") if w.strip()]
        if not name or not kws:
            fail(f'Line {n} "{line.strip()[:40]}" needs a name and at least one key word.')
        if any(w.endswith("*") and len(w.rstrip("*").strip()) < 2 for w in kws):
            fail(f"Line {n}: a key word with * needs at least 2 letters before the *, e.g. terminat*")
        if any(len(w) > 80 for w in kws):
            fail(f"Line {n} has a key word longer than 80 characters.")
        out.append((name, kws))
    if not out:
        fail("List at least one clause type, e.g. Termination: terminate, termination")
    if len(out) > MAX_TYPES:
        fail(f"List at most {MAX_TYPES} clause types.")
    if len({n.lower() for n, _ in out}) != len(out):
        fail("Each clause type needs a different name.")
    return out


def matcher(clauses, whole_words: bool):
    """[(name, compiled pattern)]; a word edge is checked only where the key word starts or ends with a letter.
    A key word ending in * matches any ending: terminat* finds terminate, termination and terminated."""
    out = []
    for name, kws in clauses:
        pats = []
        for w in sorted(kws, key=len, reverse=True):
            star = w.endswith("*")
            w = w.rstrip("*").rstrip()
            p = r"\s+".join(re.escape(x) for x in w.split())  # a line break inside a phrase still matches
            if star:
                p += r"\w*"
            if whole_words:
                p = (r"(?<!\w)" if re.match(r"\w", w[0]) else "") + p
                if not star and re.match(r"\w", w[-1]):
                    p += r"(?!\w)"
            pats.append(p)
        out.append((name, re.compile("|".join(pats), re.IGNORECASE)))
    return out


# ---------- reading documents as paragraphs ----------
def _local(tag) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def docx_paragraphs(path: Path) -> list[tuple[str, str]]:
    """[(location, text)] for body paragraphs (tables and text boxes included), then footnotes."""
    try:
        z = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError):
        raise ValueError("not a readable .docx (or password protected)")
    out = []
    with z:
        for part, label in (("word/document.xml", "para"), ("word/footnotes.xml", "footnote")):
            if part not in z.namelist():
                if label == "para":
                    raise ValueError("no document text inside")
                continue
            if z.getinfo(part).file_size > MAX_PART:
                raise ValueError("too large to read")
            try:
                root = ET.fromstring(z.read(part))
            except ET.ParseError:
                raise ValueError("damaged document")
            n = 0
            for el in root.iter():
                if _local(el.tag) == "Fallback":
                    el.clear()  # a text box's old-Word copy: read once only
            for p in root.iter():
                if _local(p.tag) != "p":
                    continue
                bits = []
                for el in p.iter():
                    name = _local(el.tag)
                    if name == "t":
                        bits.append(el.text or "")
                    elif name == "tab":
                        bits.append(" ")
                    elif name in ("br", "cr"):
                        bits.append("\n")
                text = " ".join("".join(bits).split())
                if any(_local(c.tag) == "p" for c in p.iter() if c is not p):
                    continue  # a paragraph holding a text box: its inner paragraphs are read on their own
                if text:
                    n += 1
                    out.append((f"{label} {n}", text))
    return out


def split_page(text: str) -> list[str]:
    """PDF page text into paragraphs: a blank line, a numbered clause start, or a line after one that
    ends a sentence starts a new paragraph."""
    paras, cur = [], []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            if cur:
                paras.append(" ".join(cur))
                cur = []
            continue
        if cur and (NUMBER.match(s) or cur[-1].endswith((".", ":", ";"))):
            paras.append(" ".join(cur))
            cur = []
        cur.append(s)
    if cur:
        paras.append(" ".join(cur))
    return [" ".join(p.split()) for p in paras if p.strip()]


def pdf_paragraphs(path: Path) -> list[tuple[str, str]]:
    from smallapps_win.pdf import open_pdf

    try:
        r = open_pdf(path)
    except InputError as e:
        raise ValueError(str(e).rstrip("."))
    out = []
    for i, page in enumerate(r.pages, 1):
        try:
            text = page.extract_text() or ""
        except Exception:  # noqa: BLE001 - one broken page must not stop the rest
            text = ""
        out += [(f"page {i}", p) for p in split_page(text)]
    if not out and len(r.pages):
        raise ValueError("no text inside (a scanned PDF needs OCR first)")
    return out


def text_paragraphs(path: Path) -> list[tuple[str, str]]:
    try:
        raw = path.read_bytes()
    except OSError as e:
        raise ValueError(e.strerror or str(e))
    if len(raw) > MAX_PART:
        raise ValueError("too large to read")
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = raw.decode("utf-16", errors="replace")
    else:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="replace")
    paras = [" ".join(p.split()) for p in re.split(r"\n\s*\n", text.replace("\r\n", "\n")) if p.strip()]
    return [(f"para {i}", p) for i, p in enumerate(paras, 1)]


def paragraphs(path: Path) -> list[tuple[str, str]]:
    ext = path.suffix.lower()
    if ext == ".docx":
        return docx_paragraphs(path)
    if ext == ".pdf":
        return pdf_paragraphs(path)
    return text_paragraphs(path)


def snippet(text: str, start: int, end: int, width: int = 300) -> str:
    """The paragraph, or the part of it around the first match when it is long."""
    if len(text) <= width:
        return text
    a = max(0, start - width * 2 // 5)
    b = min(len(text), a + width)
    a = max(0, b - width)
    return ("…" if a else "") + text[a:b].strip() + ("…" if b < len(text) else "")


def search(paths: list[Path], clauses, whole_words: bool, root: Path | None) -> tuple[list[list], dict, list[list]]:
    """Returns (matches: file, where, clause no., clause types, text), {file: {clause: count}}, problems."""
    pats = matcher(clauses, whole_words)
    hits, found, problems = [], {}, []
    for p in paths:
        shown = str(p.relative_to(root)) if root else p.name
        try:
            paras = paragraphs(p)
        except ValueError as e:
            problems.append([shown, str(e)])
            continue
        counts = found.setdefault(shown, {name: 0 for name, _ in clauses})
        for where, text in paras:
            names, first = [], None
            for name, rx in pats:
                m = rx.search(text)
                if m:
                    names.append(name)
                    counts[name] += 1
                    first = m if first is None or m.start() < first.start() else first
            if names:
                num = NUMBER.match(text)
                hits.append([shown, where, num.group(1) if num else "", ", ".join(names),
                             snippet(text, first.start(), first.end())])
    return hits, found, problems
