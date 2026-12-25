"""Batch Print Files core: put many documents in the order you want, check them, count their pages and send them
to the printer one by one.

Windows prints a file through the program that opens it (the file type's "print" command, or "printto" when a
printer is named): Word prints .docx, your PDF reader prints .pdf, Notepad prints .txt. The app sends the files
one at a time, in the order shown, waiting a few seconds between them so each reaches the print queue before the
next. Each program prints on its own, so a slow program can still finish after a fast one: raise the pause if
pages come out mixed. Files whose type has no print command are reported, not skipped silently. With Microsoft
Edge as the only PDF viewer, Windows has no print command for PDFs: install a PDF reader (such as Adobe Acrobat
Reader or SumatraPDF) to print them in a batch. Pictures open Windows' Print Pictures window for each file.
Page counts: PDFs are counted exactly (pypdf), pictures are 1 page each, other types are not counted.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from smallapps_win.files import split_paths, walk_files
from smallapps_win.pdf import open_pdf
from smallapps_win.spec import InputError, Result, fail, number

LISTED, NAME, OLDEST, NEWEST = ("As listed", "By name (2 before 10)", "By date modified, oldest first",
                                "By date modified, newest first")
ORDERS = [LISTED, NAME, OLDEST, NEWEST]
PRINTABLE = {".pdf": "PDF", ".txt": "Text", ".doc": "Word", ".docx": "Word", ".rtf": "Word", ".odt": "Document",
             ".xls": "Excel", ".xlsx": "Excel", ".csv": "Excel", ".ppt": "PowerPoint", ".pptx": "PowerPoint",
             ".jpg": "Picture", ".jpeg": "Picture", ".png": "Picture", ".bmp": "Picture", ".gif": "Picture",
             ".tif": "Picture", ".tiff": "Picture", ".htm": "Web page", ".html": "Web page", ".xps": "XPS"}
MAX_FILES = 300
MAX_COPIES = 20
MAX_PAUSE = 600
MAX_PRINTER = 260


@dataclass
class Doc:
    path: Path
    kind: str
    pages: int | None
    problem: str = ""


def natural_key(name: str):
    """'Page 2' before 'Page 10' (numbers compared as numbers), ignoring case."""
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", name)]


def gather(v: dict) -> list[Path]:
    paths: list[Path] = []
    if str(v.get("files") or "").strip():
        paths += split_paths(v.get("files"), "files to print")
    folder = str(v.get("folder") or "").strip().strip('"')
    if folder:
        if not Path(folder).is_dir():
            fail(f"Folder not found: {folder}")
        paths += sorted((p for p in walk_files(folder, recursive=False) if p.suffix.lower() in PRINTABLE),
                        key=lambda p: natural_key(p.name))
    if not paths:
        fail("Choose the files to print, or a folder of documents.")
    if len(paths) > MAX_FILES:
        fail(f"Print at most {MAX_FILES} files at a time; you chose {len(paths)}.")
    return paths


def order(paths: list[Path], how: str, mtime=None) -> list[Path]:
    if how not in ORDERS:
        fail("Choose the print order.")
    mtime = mtime or (lambda p: p.stat().st_mtime)
    if how == NAME:
        return sorted(paths, key=lambda p: natural_key(p.name))
    if how in (OLDEST, NEWEST):
        return sorted(paths, key=lambda p: (mtime(p), natural_key(p.name)), reverse=how == NEWEST)
    return list(paths)


def inspect(p: Path) -> Doc:
    ext = p.suffix.lower()
    kind = PRINTABLE.get(ext)
    if not kind:
        return Doc(p, ext.lstrip(".").upper() or "no type", None, "Windows has no print command for this type")
    try:
        if p.stat().st_size == 0:
            return Doc(p, kind, None, "the file is empty")
    except OSError as e:
        return Doc(p, kind, None, f"cannot be read ({e.strerror or e})")
    if ext == ".pdf":
        try:
            n = len(open_pdf(p).pages)
        except InputError as e:
            return Doc(p, kind, None, str(e))
        return Doc(p, kind, n) if n else Doc(p, kind, 0, "the PDF has no pages")
    return Doc(p, kind, 1 if kind == "Picture" else None)


def settings(v: dict) -> tuple[int, float, str]:
    copies = number(str(v.get("copies") or "").strip() or "1", "Copies of each file", minimum=1,
                    maximum=MAX_COPIES, integer=True)
    pause = number(str(v.get("pause") or "").strip() or "10", "Pause between files (seconds)", minimum=0,
                   maximum=MAX_PAUSE)
    printer = " ".join(str(v.get("printer") or "").split())
    if len(printer) > MAX_PRINTER or '"' in printer:
        fail("Type the printer's name as Windows shows it (no quotation marks), or leave it empty.")
    return copies, pause, printer


def plan(v: dict, mtime=None) -> tuple[list[Doc], int, float, str]:
    copies, pause, printer = settings(v)
    docs = [inspect(p) for p in order(gather(v), v.get("order") or LISTED, mtime)]
    return docs, copies, pause, printer


def page_total(docs: list[Doc], copies: int) -> tuple[int, int]:
    """(pages counted, files whose pages could not be counted) for the files that will print."""
    ok = [d for d in docs if not d.problem]
    return sum(d.pages or 0 for d in ok) * copies, sum(d.pages is None for d in ok)


def describe(docs: list[Doc], copies: int, printer: str) -> str | None:
    ok = [d for d in docs if not d.problem]
    if not ok:
        return None
    pages, unknown = page_total(docs, copies)
    lines = [f"{i}. {d.path.name}" for i, d in enumerate(ok[:15], 1)]
    more = f"\n...and {len(ok) - 15} more" if len(ok) > 15 else ""
    count = f"{pages} pages" + (f" plus {unknown} file(s) not counted" if unknown else "")
    return (f"Print {len(ok)} file(s), {copies} cop{'y' if copies == 1 else 'ies'} each ({count}) on "
            f"{printer or 'the default printer'}?\n\n" + "\n".join(lines) + more)


def run(v: dict, tools, mtime=None) -> Result:
    """tools: print_file(path, printer) -> error text or ''; wait(seconds); printers() -> names; default_printer()."""
    docs, copies, pause, printer = plan(v, mtime)
    if printer:
        names = tools.printers()
        match = [n for n in names if n.lower() == printer.lower()]
        if not match:
            fail(f"There is no printer called \"{printer}\". Printers: {', '.join(names[:6]) or 'none'}.")
        printer = match[0]
    target = printer or tools.default_printer() or "the default printer"
    ok = [d for d in docs if not d.problem]
    pages, unknown = page_total(docs, copies)
    rows = []
    dry = bool(v.get("dry_run"))
    sent = failed = 0
    step = 0
    for d in docs:
        size = "" if d.pages is None else d.pages
        if d.problem:
            rows.append(["-", d.path.name, d.kind, size, f"NOT printed: {d.problem}", str(d.path)])
            continue
        step += 1
        if dry:
            rows.append([step, d.path.name, d.kind, size, "will print" + (f" x{copies}" if copies > 1 else ""),
                         str(d.path)])
            continue
        errs, copies_sent = [], 0
        for c in range(copies):
            if sent or failed or errs:
                tools.wait(pause)
            err = tools.print_file(d.path, printer)
            if err:
                errs.append(err)
                break
            copies_sent += 1
        if errs:
            failed += 1
            what = f"only {copies_sent} of {copies} copies sent" if copies_sent else "NOT printed"
            rows.append([step, d.path.name, d.kind, size, f"{what}: {errs[0]}", str(d.path)])
        else:
            sent += 1
            rows.append([step, d.path.name, d.kind, size, f"sent{f' x{copies}' if copies > 1 else ''}", str(d.path)])
    count = f"{pages}" + (f" + {unknown} file(s) not counted" if unknown else "")
    items = [("Files to print" if dry else "Files sent to the printer", f"{len(ok) if dry else sent} of {len(docs)}"),
             ("Printer", target), ("Pages (counted)", count), ("Copies of each", str(copies))]
    note = []
    if dry:
        note.append("Dry run: nothing was printed. This is the order the files will print in.")
    else:
        note.append(f"Files were sent one by one with {pause:g} seconds between them. Each program prints on its "
                    "own: if pages come out mixed, raise the pause.")
    if any(d.problem for d in docs) or failed:
        note.append("Some files were not printed (see the table).")
    if any(d.kind == "PDF" and "NOT printed" in r[4] and "no program" in r[4].lower() for d, r in zip(docs, rows)):
        note.append("To print PDFs in a batch, install a PDF reader and make it the default for .pdf files.")
    if any(d.kind == "Picture" and not d.problem for d in docs):
        note.append("Pictures open Windows' Print Pictures window, one for each picture.")
    return Result(items=items, columns=["#", "File", "Type", "Pages", "Result", "Path"], rows=rows,
                  note=" ".join(note))
