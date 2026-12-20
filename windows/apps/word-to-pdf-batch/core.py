"""Word to PDF (batch) core: pick the documents, check them, plan new PDF names, build the converter commands and
finish each PDF safely. The conversion itself is done by a program already on the PC:

  * Microsoft Word, driven through its COM automation from Windows PowerShell: each document is opened
    read-only (never saved) and written with Document.ExportAsFixedFormat(path, wdExportFormatPDF = 17), the
    same as File > Save As > PDF in Word;
  * LibreOffice (free), run as `soffice --headless --convert-to pdf`, with a profile folder of its own so a
    LibreOffice window that is already open does not swallow the job.

One of them must be installed; the app says so plainly when neither is found. Every PDF is first written into
a temporary folder next to where it will go, checked with pypdf (it must open and have pages), and only then
moved to its final name, which never replaces an existing file ("report (2).pdf" instead). Documents are only
read, never changed. Password-protected documents are reported, not unlocked.
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from smallapps_win.files import (WalkStats, move_no_replace, need_folder, remove_partial, split_paths, unique_path,
                                 walk_files, write_error_message)
from smallapps_win.spec import Result, fail, number

SUFFIXES = (".docx", ".docm", ".doc", ".rtf", ".odt")
AUTO, WORD, LIBRE = "Automatic (Word, else LibreOffice)", "Microsoft Word", "LibreOffice"
ENGINES = [AUTO, WORD, LIBRE]
CONVERT, CHECK = "Convert to PDF", "Only check the documents"
ACTIONS = [CONVERT, CHECK]
MAX_FILES = 500
MAX_BYTES = 200 * 1024 * 1024
OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"   # old .doc files, and encrypted (password) .docx files


@dataclass
class Job:
    src: Path
    target: Path | None = None   # planned PDF name (free when planned)
    problem: str = ""            # why the document is skipped
    pages_hint: str = ""         # the page count Word saved in the file, if any
    result: str = ""
    pages: int = 0
    out: Path | None = None


# ---------- choosing and checking documents ----------

def collect(files: str, folder: str, recursive: bool) -> tuple[list[Path], WalkStats]:
    """The documents chosen (files and/or every document in a folder), without Word's ~$ lock files and
    without duplicates, in the order given (folder files sorted by path)."""
    stats = WalkStats()
    out: list[Path] = []
    if str(files or "").strip():
        out += split_paths(files, "documents", suffixes=SUFFIXES)
    if str(folder or "").strip():
        d = need_folder(folder, "folder of documents")
        found = sorted((p for p in walk_files(d, recursive, stats=stats) if p.suffix.lower() in SUFFIXES),
                       key=lambda p: str(p).lower())
        out += found
    if not str(files or "").strip() and not str(folder or "").strip():
        fail("Choose the Word documents, or a folder that holds them.")
    seen, docs = set(), []
    for p in out:
        key = os.path.normcase(os.path.abspath(p))
        if key in seen or p.name.startswith("~$"):
            continue
        seen.add(key)
        docs.append(p)
    if not docs:
        fail("No Word documents (.docx, .doc, .docm, .rtf, .odt) were found there.")
    if len(docs) > MAX_FILES:
        fail(f"{len(docs)} documents were found; convert at most {MAX_FILES} at a time (choose a smaller folder).")
    return docs, stats


def check_document(path: Path) -> tuple[str, str]:
    """(problem, page count saved in the file). problem is '' for a document that looks convertible."""
    try:
        size = path.stat().st_size
        with open(path, "rb") as f:
            head = f.read(8)
    except OSError as e:
        return f"cannot be read ({e.strerror or e})", ""
    if size == 0:
        return "the file is empty (0 bytes)", ""
    if size > MAX_BYTES:
        return f"larger than {MAX_BYTES // (1024 * 1024)} MB", ""
    ext = path.suffix.lower()
    if ext in (".docx", ".docm"):
        if head == OLE_MAGIC:
            return "password protected (encrypted); open it in Word, remove the password, then convert", ""
        try:
            with zipfile.ZipFile(path) as z:
                names = set(z.namelist())
                if "word/document.xml" not in names:
                    return "not a Word document inside (no word/document.xml)", ""
                pages = ""
                if "docProps/app.xml" in names:
                    info = z.read("docProps/app.xml")[:200_000].decode("utf-8", errors="replace")
                    start, end = info.find("<Pages>"), info.find("</Pages>")
                    if 0 <= start < end and info[start + 7:end].strip().isdigit():
                        pages = info[start + 7:end].strip()
                return "", pages
        except (zipfile.BadZipFile, OSError, ValueError):
            return "damaged: it is not a valid .docx (zip) file", ""
    if ext == ".doc" and head != OLE_MAGIC and not head.startswith(b"PK") and not head.startswith(b"{\\rtf"):
        return "not a Word .doc file (unknown contents)", ""
    if ext == ".rtf" and not head.startswith(b"{\\rtf"):
        return "not an RTF document (it should start with {\\rtf)", ""
    if ext == ".odt" and not head.startswith(b"PK"):
        return "damaged: it is not a valid .odt (zip) file", ""
    return "", ""


def out_folder(value: str) -> Path | None:
    v = str(value or "").strip().strip('"')
    if not v:
        return None
    return need_folder(v, "folder for the PDFs")


def plan(docs: list[Path], out_dir: Path | None) -> list[Job]:
    """A Job per document with a PDF name that is free now and not given to another document of this batch
    (two report.docx from different folders become report.pdf and report (2).pdf)."""
    taken: set[str] = set()
    jobs = []
    for p in docs:
        problem, pages = check_document(p)
        job = Job(p, problem=problem, pages_hint=pages)
        if not problem:
            base = (out_dir or p.parent) / (p.stem + ".pdf")
            cand, n = base, 2
            while cand.exists() or os.path.normcase(str(cand)) in taken:
                cand = base.with_name(f"{base.stem} ({n}).pdf")
                n += 1
            taken.add(os.path.normcase(str(cand)))
            job.target = cand
        jobs.append(job)
    return jobs


# ---------- finding a converter and building its commands ----------

def find_soffice(which: Callable[[str], str | None], exists: Callable[[str], bool], env: dict) -> str | None:
    """Path to LibreOffice's soffice: on PATH, or in its usual Windows install folders."""
    for name in ("soffice", "soffice.exe", "libreoffice"):
        hit = which(name)
        if hit:
            return hit
    for var in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432"):
        base = env.get(var)
        if base:
            cand = os.path.join(base, "LibreOffice", "program", "soffice.exe")
            if exists(cand):
                return cand
    return None


def choose_engine(wanted: str, has_word: bool, soffice: str | None) -> str:
    if wanted not in ENGINES:
        fail("Choose which program converts the documents.")
    if wanted == WORD and not has_word:
        fail("Microsoft Word was not found on this PC. Choose LibreOffice, or Automatic.")
    if wanted == LIBRE and not soffice:
        fail("LibreOffice was not found on this PC (looked on PATH and in Program Files\\LibreOffice). Install it "
             "free from libreoffice.org, or choose Microsoft Word.")
    if wanted == AUTO:
        if has_word:
            return WORD
        if soffice:
            return LIBRE
        fail("This app needs Microsoft Word or LibreOffice to make the PDFs, and neither was found on this PC. "
             "Install LibreOffice (free, libreoffice.org) and run again.")
    return wanted


def soffice_command(soffice: str, src: Path, outdir: Path, profile: Path) -> list[str]:
    """Arguments (no shell) to convert one document. The separate profile (-env:UserInstallation) keeps an open
    LibreOffice window from taking the job and silently doing nothing."""
    return [soffice, f"-env:UserInstallation={profile.resolve().as_uri()}", "--headless", "--norestore",
            "--nolockcheck", "--nodefault", "--convert-to", "pdf", "--outdir", str(outdir), str(src)]


WORD_SCRIPT = r"""$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
# an object holding the list: Windows PowerShell 5.1 does not unroll a top-level JSON array
$job = ConvertFrom-Json ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('__JOBS__')))
try { $word = New-Object -ComObject Word.Application } catch { Write-Output ("NOWORD`t" + $_.Exception.Message); exit 3 }
try {
  $word.Visible = $false
  $word.DisplayAlerts = 0
  foreach ($j in $job.files) {
    $doc = $null
    try {
      # read-only, not in Recent files; a dummy password makes a protected file fail instead of asking
      $doc = $word.Documents.Open([string]$j.src, $false, $true, $false, 'smallapps-not-the-password')
      $doc.ExportAsFixedFormat([string]$j.dst, 17)
      Write-Output ("OK`t" + $j.i)
    } catch {
      Write-Output ("ERR`t" + $j.i + "`t" + ($_.Exception.Message -replace '\s+', ' '))
    } finally {
      if ($doc -ne $null) { try { $doc.Close(0) | Out-Null } catch { } }
    }
  }
} finally {
  # quit only the Word this script started, and only when it holds no other document
  try { if ($word.Documents.Count -eq 0) { $word.Quit(0) } } catch { }
  [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($word)
}
"""


def word_script(pairs: list[tuple[Path, Path]]) -> str:
    """PowerShell that converts every (document, pdf) pair in one Word session. The paths travel as base64 JSON,
    so no file name can break out of the script."""
    data = json.dumps({"files": [{"i": i, "src": str(s), "dst": str(d)} for i, (s, d) in enumerate(pairs)]},
                      ensure_ascii=True)
    return WORD_SCRIPT.replace("__JOBS__", base64.b64encode(data.encode("utf-8")).decode("ascii"))


def parse_word_output(text: str, count: int) -> dict[int, str]:
    """Word script output -> {pair index: '' when converted, else the reason}. A pair with no line (Word
    stopped or timed out first) gets a reason too."""
    out: dict[int, str] = {}
    for line in (text or "").replace("\r", "").split("\n"):
        parts = line.split("\t")
        if parts[0] == "NOWORD":
            fail("Microsoft Word could not be started for automation"
                 + (f" ({parts[1].strip()})" if len(parts) > 1 and parts[1].strip() else "")
                 + ". Choose LibreOffice, or repair Office.")
        if parts[0] in ("OK", "ERR") and len(parts) >= 2 and parts[1].strip().isdigit():
            i = int(parts[1])
            if 0 <= i < count:
                out[i] = "" if parts[0] == "OK" else word_reason(parts[2] if len(parts) > 2 else "")
    for i in range(count):
        out.setdefault(i, "Word stopped before this document (it may have hung or been closed)")
    return out


def word_reason(msg: str) -> str:
    m = " ".join(str(msg or "").split())
    low = m.lower()
    if "password" in low:
        return "password protected; remove the password in Word first"
    if "corrupt" in low or "unreadable content" in low:
        return "Word says the document is damaged"
    return ("Word could not convert it: " + m[:200]) if m else "Word could not convert it"


# ---------- doing the batch ----------

def pdf_pages(path: Path) -> int:
    """Pages in a finished PDF; 0 when it is not a readable PDF."""
    try:
        from pypdf import PdfReader
        return len(PdfReader(str(path)).pages)
    except Exception:  # noqa: BLE001 - any pypdf failure means the converter's output is not usable
        return 0


def convert(jobs: list[Job], engine: str, run_word: Callable[[list[tuple[Path, Path]]], dict[int, str]],
            run_soffice: Callable[[Path, Path], str]) -> None:
    """Convert every job without a problem. Each PDF is made in a temporary folder next to its target, checked,
    then moved to a free name (never replacing a file). The temporary folders are always removed.
    run_word(pairs) -> {index: reason or ''}; run_soffice(src, tmpdir) -> reason or '' (writes tmpdir/<stem>.pdf)."""
    todo = [j for j in jobs if not j.problem]
    temps: list[Path] = []
    try:
        made: list[tuple[Job, Path]] = []
        for j in todo:
            try:
                tmp = Path(tempfile.mkdtemp(prefix=".word-to-pdf-", dir=j.target.parent))
            except OSError as e:
                j.result = write_error_message(j.target, e)
                continue
            temps.append(tmp)
            made.append((j, tmp / (j.src.stem + ".pdf")))
        if engine == WORD and made:
            reasons = run_word([(j.src, pdf) for j, pdf in made])
            for k, (j, _) in enumerate(made):
                j.result = reasons.get(k, "no answer from Word")
        else:
            for j, pdf in made:
                j.result = run_soffice(j.src, pdf.parent)
        for j, pdf in made:
            if j.result:
                continue
            if not pdf.is_file():
                j.result = f"{engine} finished but wrote no PDF"
                continue
            j.pages = pdf_pages(pdf)
            if not j.pages:
                j.result = f"{engine} wrote a PDF that cannot be opened"
                continue
            final = unique_path(j.target)
            try:
                move_no_replace(pdf, final)
                j.out, j.result = final, "converted"
            except FileExistsError:
                j.result = f"{final.name} appeared meanwhile; nothing was replaced. Run again"
            except OSError as e:
                j.result = write_error_message(final, e)
    finally:
        for t in temps:
            for f in t.glob("*"):
                remove_partial(f)
            shutil.rmtree(t, ignore_errors=True)


def run(v: dict, *, has_word: bool = False, soffice: str | None = None,
        run_word: Callable | None = None, run_soffice: Callable | None = None) -> Result:
    action = v.get("action", CONVERT)
    if action not in ACTIONS:
        fail("Choose what to do.")
    docs, stats = collect(v.get("files", ""), v.get("folder", ""), bool(v.get("recursive")))
    out_dir = out_folder(v.get("out", ""))
    number(v.get("timeout", 120), "Time limit per document (seconds)", minimum=20, maximum=1800, integer=True)
    jobs = plan(docs, out_dir)
    ok = [j for j in jobs if not j.problem]
    items = [("Documents", str(len(jobs))), ("Ready to convert", str(len(ok))),
             ("Skipped (problems)", str(len(jobs) - len(ok))),
             ("PDFs go to", str(out_dir) if out_dir else "next to each document")]
    if stats.links or stats.unreadable:
        items.append(("Not searched", f"{stats.links} linked folders/junctions, {stats.unreadable} unreadable places"))
    if action == CHECK:
        rows = [[j.src.name, j.target.name if j.target else "", j.pages_hint, j.problem or "ready"] for j in jobs]
        return Result(items=items, columns=["Document", "Would become", "Pages (saved in file)", "Check"], rows=rows,
                      note="Nothing was converted. Page counts are the ones Word stored when the file was saved.")
    if not ok:
        fail("None of the chosen documents can be converted: " + "; ".join(f"{j.src.name}: {j.problem}"
                                                                       for j in jobs[:3]))
    engine = choose_engine(v.get("engine", AUTO), has_word, soffice)
    convert(jobs, engine, run_word, run_soffice)
    done = [j for j in jobs if j.result == "converted"]
    rows = [[j.src.name, str(j.out) if j.out else "", j.pages or "", j.result or j.problem] for j in jobs]
    items = [("Converted", f"{len(done)} of {len(jobs)}"), ("Converted with", engine),
             ("Pages made", str(sum(j.pages for j in done)))] + items[2:]
    failed = len(jobs) - len(done)
    note = ("Every document was converted; the originals were not changed." if not failed else
            f"{failed} document(s) were not converted; the table says why. The originals were not changed.")
    return Result(items=items, columns=["Document", "PDF", "Pages", "Result"], rows=rows, note=note)
