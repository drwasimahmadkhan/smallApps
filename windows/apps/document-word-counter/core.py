"""Count words, characters and paragraphs in Word (.docx) files without Word installed.

A .docx file is a zip of XML parts. The text of the body is read from the main document part
(found through the package relationships, so renamed parts work too); footnotes, endnotes,
headers and footers are separate parts that can be included.

Counting rules (close to Word's status bar):
- text split across formatting runs (Hel|lo in two styles) is joined, so it is one word;
- a word is a run of characters between spaces, tabs or line breaks that holds at least one
  letter or digit, so a lone dash or bullet symbol is not a word;
- characters with spaces count tabs and line breaks as one space each, paragraph marks are not counted;
- a paragraph is counted when it holds any visible text;
- text boxes are counted once (Word stores a second, fallback copy for old versions, which is skipped);
- deleted text in tracked changes and field codes are not counted.
"""
from __future__ import annotations

import posixpath
import re
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from smallapps_win.spec import fail

DOC_EXT = (".docx", ".docm")
MAX_PART = 200 * 1024 * 1024  # uncompressed size of one XML part (zip bomb guard)
WORD_RE = re.compile(r"\S+")
HAS_ALNUM = re.compile(r"[^\W_]")  # any letter or digit, in any script (Urdu, Arabic, ...)
REL_OFFICE = "/officeDocument"


@dataclass
class Counts:
    words: int = 0
    chars_no_spaces: int = 0
    chars_with_spaces: int = 0
    paragraphs: int = 0

    def add(self, other: "Counts") -> None:
        self.words += other.words
        self.chars_no_spaces += other.chars_no_spaces
        self.chars_with_spaces += other.chars_with_spaces
        self.paragraphs += other.paragraphs


def local(tag) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def count_text(paragraphs: list[str]) -> Counts:
    c = Counts()
    for p in paragraphs:
        flat = re.sub(r"[\t\n\r\v\f]", " ", p)
        if not flat.strip():
            continue
        c.paragraphs += 1
        c.words += sum(1 for w in WORD_RE.findall(flat) if HAS_ALNUM.search(w))
        c.chars_with_spaces += len(flat)
        c.chars_no_spaces += len(re.sub(r"\s", "", flat))
    return c


def paragraphs_of(root, include_boxes: bool = True) -> list[str]:
    """Text of every paragraph (w:p) under root, in document order. A text box inside a
    paragraph becomes its own paragraph(s) and is not mixed into the outer one."""
    out: list[str] = []

    def walk_para(p) -> None:
        buf: list[str] = []
        nested: list = []

        def visit(el) -> None:
            for ch in el:
                name = local(ch.tag)
                if name == "Fallback":  # mc:Fallback repeats a text box for old Word versions
                    continue
                if name == "txbxContent":
                    if include_boxes:
                        nested.append(ch)
                    continue
                if name == "p":
                    nested.append(ch)
                    continue
                if name == "t":
                    buf.append(ch.text or "")
                elif name == "tab":
                    buf.append("\t")
                elif name in ("br", "cr"):
                    buf.append("\n")
                elif name == "noBreakHyphen":
                    buf.append("-")
                elif name in ("delText", "instrText", "delInstrText"):
                    continue
                visit(ch)

        visit(p)
        out.append("".join(buf))
        for n in nested:
            if local(n.tag) == "p":
                walk_para(n)
            else:
                walk(n)

    def walk(el) -> None:
        for ch in el:
            name = local(ch.tag)
            if name == "Fallback":
                continue
            if name == "txbxContent" and not include_boxes:
                continue
            if name == "p":
                walk_para(ch)
            else:
                walk(ch)

    walk(root)
    return out


def _read_xml(z: zipfile.ZipFile, name: str):
    try:
        info = z.getinfo(name)
    except KeyError:
        return None
    if info.file_size > MAX_PART:
        raise ValueError("the document is too large to read safely")
    data = z.read(info)
    if b"<!DOCTYPE" in data[:4096] or b"<!ENTITY" in data[:4096]:
        raise ValueError("the file holds unsafe XML and was not read")
    try:
        return ET.fromstring(data)
    except ET.ParseError as e:
        raise ValueError(f"the file is damaged ({e})") from e


def _rels(z: zipfile.ZipFile, part: str) -> list[tuple[str, str]]:
    """[(type, target part name)] for a part's relationships file."""
    d, f = posixpath.split(part)
    root = _read_xml(z, posixpath.join(d, "_rels", f + ".rels"))
    if root is None:
        return []
    out = []
    for r in root:
        if r.get("TargetMode") == "External":
            continue
        target = r.get("Target") or ""
        name = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join(d, target))
        out.append((r.get("Type") or "", name))
    return out


def analyse(path: Path, include_notes: bool = True, include_headers: bool = False) -> tuple[Counts, str]:
    """Counts for one .docx and the page count Word saved in it ('' if none)."""
    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile as e:
        with open(path, "rb") as f:
            head = f.read(8)
        if head.startswith(b"\xd0\xcf\x11\xe0"):  # an OLE container: password-protected .docx or an old .doc
            raise ValueError("password-protected, or an old .doc with a .docx name; open it in Word "
                             "and save it again without a password") from e
        raise ValueError("not a Word .docx file (it may be an old .doc or damaged)") from e
    except OSError as e:
        raise ValueError(f"cannot open the file ({e.__class__.__name__})") from e
    with z:
        main = next((t for typ, t in _rels(z, "") if typ.endswith(REL_OFFICE)), "word/document.xml")
        root = _read_xml(z, main)
        if root is None:
            raise ValueError("not a Word document (no document body inside)")
        if local(root.tag) != "document":
            raise ValueError("not a Word document (it may be an Excel or PowerPoint file)")
        total = count_text(paragraphs_of(root, include_notes))
        wanted = []
        if include_notes:
            wanted += ["/footnotes", "/endnotes"]
        if include_headers:
            wanted += ["/header", "/footer"]
        seen = set()
        for typ, part in _rels(z, main):
            if any(typ.endswith(w) for w in wanted) and part not in seen:
                seen.add(part)
                sub = _read_xml(z, part)
                if sub is not None:
                    total.add(count_text(paragraphs_of(sub, include_notes)))
        pages = ""
        app = _read_xml(z, "docProps/app.xml")
        if app is not None:
            el = next((e for e in app if local(e.tag) == "Pages"), None)
            if el is not None and (el.text or "").strip().isdigit():
                pages = el.text.strip()
    return total, pages


def find_documents(paths: list[Path], folder: str, recursive: bool) -> list[Path]:
    out = []
    for p in paths:
        suf = p.suffix.lower()
        if suf == ".doc":
            fail(f"{p.name} is an old Word 97-2003 file. Open it in Word and save it as .docx first.")
        if suf not in DOC_EXT:
            fail(f"{p.name} is not a Word .docx file.")
        out.append(p)
    f = (folder or "").strip().strip('"')
    if f:
        d = Path(f)
        if not d.is_dir():
            fail(f"Folder not found: {d}")
        it = d.rglob("*") if recursive else d.iterdir()
        out += sorted((p for p in it if p.is_file() and p.suffix.lower() in DOC_EXT
                       and not p.name.startswith("~$")),  # Word's lock files for open documents
                      key=lambda p: str(p).lower())
    seen, uniq = set(), []
    for p in out:
        k = str(p.resolve()).lower()
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    return uniq
