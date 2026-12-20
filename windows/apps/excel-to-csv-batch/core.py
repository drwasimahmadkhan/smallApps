"""Excel to CSV (batch) core: export the sheets of many .xlsx workbooks to CSV files in one go.

An .xlsx file is a zip of XML parts. Each sheet is read twice as a stream (first to find how wide it is,
then to write it), so even a sheet with a million rows needs little memory. What goes into the CSV:
  * text exactly as stored; numbers as stored, as plain decimals with Excel's 15 significant digits
    (no thousands commas; 15% is written 0.15, the value behind it);
  * cells formatted as dates or times as dates/times in the chosen style (1900 and 1904 date systems);
  * TRUE/FALSE, and error values such as #DIV/0! as shown;
  * formulas as their last calculated result (Excel saves it in the file);
  * every row padded to the sheet's width and blank rows inside the data kept, so row 7 stays row 7.
"""
from __future__ import annotations

import csv
import io
import posixpath
import re
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

from smallapps_win.files import (WalkStats, csv_safe_cell, is_write_error, move_no_replace, remove_partial, split_paths,
                                 unique_path, walk_files, write_error_message)
from smallapps_win.spec import InputError, fail

EXCEL_EXT = (".xlsx", ".xlsm")
OLD_EXT = (".xls", ".xlsb", ".ods")
EXCEL_TYPES = [("Excel workbooks", "*.xlsx *.xlsm"), ("All files", "*.*")]
OUT_NAME = "CSV export"
MAX_FILES = 1000
MAX_PART = 2 * 1024 ** 3          # uncompressed bytes of one sheet (zip-bomb guard)
MAX_STRINGS = 300 * 1024 ** 2     # uncompressed bytes of the shared text table, which is held in memory
MAX_COL = 16_384

ALL, FIRST, NAMED = "Every sheet", "First sheet only", "Only the sheets named below"
WHICH = [ALL, FIRST, NAMED]
ENCODINGS = {"UTF-8 with BOM (Excel shows Urdu and other scripts)": "utf-8-sig", "UTF-8 (no BOM)": "utf-8",
             "Windows-1252 (old programs)": "cp1252"}
DELIMITERS = {"Comma (,)": ",", "Semicolon (;)": ";", "Tab": "\t"}
DATE_STYLES = {"16-12-2026": "%d-%m-%Y", "2026-12-16": "%Y-%m-%d", "12/16/2026": "%m/%d/%Y", "16/12/2026": "%d/%m/%Y"}

MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def loc(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


# ---------- which cells are dates: number formats ----------

_BUILTIN_DATE = {14, 15, 16, 17, 22, 27, 30, 36, 50, 57}
_BUILTIN_TIME = {18, 19, 20, 21, 45, 46, 47}
_BUILTIN_DATETIME = {22}


def format_kind(code: str | None, fid: int) -> str:
    """'date', 'datetime', 'time', 'duration' or '' for a number format."""
    if code is None:
        if fid in _BUILTIN_DATETIME:
            return "datetime"
        if fid in _BUILTIN_DATE or 27 <= fid <= 36 or 50 <= fid <= 58:
            return "date"
        if fid in _BUILTIN_TIME:
            return "duration" if fid == 46 else "time"
        return ""
    c = code.split(";")[0]
    c = re.sub(r'"[^"]*"|\\.|_.|\*.', "", c)            # quoted text, escaped and padding characters
    if re.match(r"\[(h+|m+|s+)\]", c.lower()):
        return "duration"
    c = re.sub(r"\[[^\]]*\]", "", c).lower()              # colours, locales
    has_date = bool(re.search(r"[dy]", c)) or bool(re.search(r"(^|[^h:])m{3,}", c))
    has_time = bool(re.search(r"[hs]", c))
    if has_date and has_time:
        return "datetime"
    if has_date:
        return "date"
    if has_time:
        return "time"
    return ""


# ---------- turning a stored value into CSV text ----------

def plain_number(text: str) -> str:
    """'0.30000000000000004' -> '0.3'; '1E-7' -> '0.0000001'; 15 significant digits, never scientific."""
    try:
        x = float(text)
    except ValueError:
        return text
    if x != x or x in (float("inf"), float("-inf")):
        return text
    if x == 0:
        return "0"
    d = Decimal(f"{x:.15g}")
    s = format(d, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def serial_to_datetime(serial: float, date1904: bool) -> datetime | None:
    """Excel day number -> datetime (seconds rounded). Excel's 1900 system counts a 29 Feb 1900 that never
    was (day 60), so days 1-59 start one day later."""
    if date1904:
        base = datetime(1904, 1, 1)
    elif serial < 60:
        base = datetime(1899, 12, 31)
    elif serial < 61:
        return None  # the fake 29-Feb-1900
    else:
        base = datetime(1899, 12, 30)
    if not -1 < serial < 2958466:
        return None
    days = int(serial // 1)
    secs = round((serial - days) * 86400)
    try:
        return base + timedelta(days=days, seconds=secs)
    except OverflowError:
        return None


def format_value(raw: str, kind: str, date_fmt: str, date1904: bool) -> str:
    if not kind:
        return plain_number(raw)
    try:
        serial = float(raw)
    except ValueError:
        return raw
    if kind == "duration":
        total = round(serial * 86400)
        sign = "-" if total < 0 else ""
        h, rest = divmod(abs(total), 3600)
        return f"{sign}{h}:{rest // 60:02d}:{rest % 60:02d}"
    dt = serial_to_datetime(serial, date1904)
    if dt is None:
        return plain_number(raw)
    if kind == "time":
        return dt.strftime("%H:%M:%S" if dt.second else "%H:%M")
    if kind == "datetime" and (dt.hour or dt.minute or dt.second):
        return dt.strftime(date_fmt) + dt.strftime(" %H:%M:%S" if dt.second else " %H:%M")
    return dt.strftime(date_fmt)


def col_index(ref: str) -> int:
    """'A1' -> 0, 'AB12' -> 27."""
    n = 0
    for ch in ref:
        if "A" <= ch <= "Z":
            n = n * 26 + ord(ch) - 64
        elif "a" <= ch <= "z":
            n = n * 26 + ord(ch) - 96
        else:
            break
    return n - 1


# ---------- the workbook ----------

@dataclass
class Sheet:
    name: str
    part: str | None          # zip member of the worksheet, None for a chart sheet
    hidden: bool = False


@dataclass
class Book:
    path: Path
    zip: zipfile.ZipFile
    sheets: list[Sheet]
    strings: list[str]
    kinds: list[str]          # number-format kind for each cell style index
    date1904: bool = False


def _parse(z: zipfile.ZipFile, name: str, limit: int, label: str):
    info = z.getinfo(name)
    if info.file_size > limit:
        fail(f"{label} is too large to read safely.")
    return ET.fromstring(z.read(name))


def open_book(path: Path) -> Book:
    try:
        z = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError) as e:
        if isinstance(e, PermissionError):
            fail(f"{path.name} is open in another program. Close it and try again.")
        fail(f"{path.name} is not a readable .xlsx workbook (it may be damaged, or an old .xls renamed).")
    try:
        names = set(z.namelist())
        wb_name = "xl/workbook.xml"
        if wb_name not in names:
            fail(f"{path.name} is not an Excel workbook (no workbook part inside).")
        wb = _parse(z, wb_name, 50 * 1024 ** 2, path.name)
        rels = _parse(z, "xl/_rels/workbook.xml.rels", 50 * 1024 ** 2, path.name)
        targets = {}
        for r in rels:
            t = r.get("Target", "")
            full = t.lstrip("/") if t.startswith("/") else posixpath.normpath(posixpath.join("xl", t))
            targets[r.get("Id")] = (full, r.get("Type", ""))
        date1904 = any(loc(el.tag) == "workbookPr" and el.get("date1904") in ("1", "true") for el in wb.iter())
        sheets = []
        for el in wb.iter():
            if loc(el.tag) != "sheet":
                continue
            rid = el.get(f"{{{REL}}}id") or next((v for k, v in el.attrib.items() if k.endswith("}id")), None)
            target, typ = targets.get(rid, (None, ""))
            part = target if target in names and typ.endswith("/worksheet") else None
            sheets.append(Sheet(el.get("name", "Sheet"), part, el.get("state", "visible") != "visible"))
        strings: list[str] = []
        if "xl/sharedStrings.xml" in names:
            for si in _parse(z, "xl/sharedStrings.xml", MAX_STRINGS, path.name):
                bits = []
                for ch in si:  # plain <t>, or rich-text runs <r><t>; phonetic hints <rPh> are left out
                    if loc(ch.tag) == "t":
                        bits.append(ch.text or "")
                    elif loc(ch.tag) == "r":
                        bits += [t.text or "" for t in ch if loc(t.tag) == "t"]
                strings.append("".join(bits))
        kinds: list[str] = []
        if "xl/styles.xml" in names:
            st = _parse(z, "xl/styles.xml", 50 * 1024 ** 2, path.name)
            custom = {int(el.get("numFmtId", "0")): el.get("formatCode", "") for el in st.iter() if loc(el.tag) == "numFmt"}
            xfs = next((el for el in st if loc(el.tag) == "cellXfs"), [])
            for xf in (x for x in xfs if loc(x.tag) == "xf"):
                fid = int(xf.get("numFmtId", "0") or 0)
                kinds.append(format_kind(custom.get(fid), fid))
    except InputError:
        z.close()
        raise
    except (KeyError, ET.ParseError, ValueError, zipfile.BadZipFile, OSError) as e:
        z.close()
        fail(f"{path.name} is damaged and could not be read ({e.__class__.__name__}).")
    return Book(path, z, sheets, strings, kinds, date1904)


@dataclass
class SheetStats:
    rows: int = 0
    cols: int = 0
    no_result: int = 0
    guarded: int = 0


def iter_rows(book: Book, sheet: Sheet, date_fmt: str, st: SheetStats):
    """(row number, {column index: text}) for every row with at least one value, in order."""
    info = book.zip.getinfo(sheet.part)
    if info.file_size > MAX_PART:
        fail(f"Sheet {sheet.name} is too large to read safely.")
    with book.zip.open(sheet.part) as f:
        row_no = 0
        next_ci = 0
        cells: dict[int, str] = {}
        sheet_data = None
        for event, el in ET.iterparse(f, events=("start", "end")):
            tag = loc(el.tag)
            if event == "start":
                if tag == "sheetData":
                    sheet_data = el
                continue
            if tag == "c":
                ref = el.get("r", "")
                ci = col_index(ref) if ref else next_ci
                next_ci = ci + 1
                t = el.get("t", "n")
                v = None
                has_formula = False
                for ch in el:
                    n = loc(ch.tag)
                    if n == "v":
                        v = ch.text or ""
                    elif n == "f":
                        has_formula = True
                if t == "inlineStr":
                    val = _inline_text(el)
                elif v is None or (has_formula and v == ""):
                    val = ""
                    if has_formula:
                        st.no_result += 1
                elif t == "s":
                    try:
                        val = book.strings[int(v)]
                    except (ValueError, IndexError):
                        val = ""
                elif t == "b":
                    val = "TRUE" if v.strip() == "1" else "FALSE"
                elif t in ("str", "e"):
                    val = v
                elif t == "d":
                    val = _iso_date(v, date_fmt)
                else:
                    try:
                        kind = book.kinds[int(el.get("s", "0") or 0)]
                    except (ValueError, IndexError):
                        kind = ""
                    val = format_value(v, kind, date_fmt, book.date1904)
                if 0 <= ci < MAX_COL and val != "":
                    cells[ci] = val
            elif tag == "row":
                r = el.get("r")
                row_no = int(r) if r and r.isdigit() else row_no + 1
                next_ci = 0
                if cells:
                    yield row_no, cells
                cells = {}
                if sheet_data is not None:
                    sheet_data.clear()  # rows already written are dropped, so memory stays small
                else:
                    el.clear()


def _inline_text(c) -> str:
    """Text of an inline-string cell: <is><t>, or rich-text runs <is><r><t>; phonetic hints are left out."""
    bits = []
    for is_ in (x for x in c if loc(x.tag) == "is"):
        for ch in is_:
            if loc(ch.tag) == "t":
                bits.append(ch.text or "")
            elif loc(ch.tag) == "r":
                bits += [t.text or "" for t in ch if loc(t.tag) == "t"]
    return "".join(bits)


def _iso_date(v: str, date_fmt: str) -> str:
    try:
        dt = datetime.fromisoformat(v.strip().rstrip("Z"))
    except ValueError:
        return v
    s = dt.strftime(date_fmt)
    return s + (dt.strftime(" %H:%M") if (dt.hour or dt.minute) else "")


def export_sheet(book: Book, sheet: Sheet, out: Path, opts: dict) -> SheetStats:
    """Write one sheet to `out` (a new file; never replaces one)."""
    st = SheetStats()
    width = 0
    last = 0
    for row_no, cells in iter_rows(book, sheet, opts["date_fmt"], SheetStats()):
        width = max(width, max(cells) + 1)
        last = row_no
    if not width:
        fail("the sheet is empty")
    tmp = unique_path(out.with_name(out.name + ".part"))
    try:
        with open(tmp, "w", encoding=opts["encoding"], newline="", errors="strict") as f:
            w = csv.writer(f, delimiter=opts["delimiter"], lineterminator="\r\n")
            expected = 1
            for row_no, cells in iter_rows(book, sheet, opts["date_fmt"], st):
                while expected < row_no:  # blank rows inside the data are kept
                    w.writerow([""] * width)
                    expected += 1
                line = [cells.get(i, "") for i in range(width)]
                if opts["guard"]:
                    safe = [csv_safe_cell(c) for c in line]
                    st.guarded += sum(1 for a, b in zip(line, safe) if a != b)
                    line = safe
                w.writerow(line)
                expected = row_no + 1
        st.rows, st.cols = last, width
        move_no_replace(tmp, out)
    except UnicodeEncodeError as e:
        remove_partial(tmp)
        fail(f"it has letters ({e.object[e.start:e.end]!r}) that Windows-1252 cannot hold; choose a UTF-8 encoding")
    except FileExistsError:
        remove_partial(tmp)
        fail(f"a file named {out.name} appeared meanwhile, so nothing was saved; run again")
    except BaseException as e:
        remove_partial(tmp)
        if is_write_error(e):
            fail(write_error_message(out, e))
        raise
    return st


# ---------- choosing files, sheets and names ----------

_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


def safe_name(text: str, limit: int = 120) -> str:
    """A Windows-safe file name part: no < > : " / \\ | ? * or control characters, no trailing dot or space,
    not a reserved device name such as CON or LPT1."""
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", text).strip()
    s = s[:limit].rstrip(" .") or "Sheet"
    if s.split(".")[0].lower() in _RESERVED:
        s = "_" + s
    return s


def find_books(files: str, folder: str, recursive: bool, out_dir: Path | None) -> tuple[list[Path], list[list], WalkStats]:
    """Workbooks to export, rows for files that cannot be (old .xls...), and what the folder walk left out."""
    stats = WalkStats()
    found: list[Path] = []
    picked: set[Path] = set()
    if (files or "").strip():
        found += split_paths(files, "workbooks")
        picked = set(found)
    f = (folder or "").strip().strip('"')
    if f:
        d = Path(f)
        if not d.is_dir():
            fail(f"Folder not found: {d}")
        skip = [out_dir] if out_dir else []
        found += sorted((p for p in walk_files(d, recursive, skip=skip, skip_names=[OUT_NAME], stats=stats)),
                        key=lambda p: str(p).lower())
    elif not (files or "").strip():
        fail("Choose some Excel workbooks or a folder of them.")
    books, problems, seen = [], [], set()
    for p in found:
        k = str(p.resolve()).lower()
        if k in seen:
            continue
        seen.add(k)
        ext = p.suffix.lower()
        if p.name.startswith("~$"):
            continue  # Excel's lock file for a workbook that is open
        if ext in EXCEL_EXT:
            books.append(p)
        elif ext in OLD_EXT:
            problems.append([p.name, "", "", "", "not exported",
                             "Old .xls/.xlsb or LibreOffice file: open it and save as .xlsx first."])
        elif p in picked:
            problems.append([p.name, "", "", "", "not exported", "Not an Excel .xlsx workbook."])
    if len(books) > MAX_FILES:
        fail(f"Found {len(books):,} workbooks. Export at most {MAX_FILES:,} at a time.")
    if not books and not problems:
        fail("No Excel workbooks (.xlsx or .xlsm) found.")
    return books, problems, stats


def pick_sheets(book: Book, which: str, names: list[str], hidden: bool) -> tuple[list[Sheet], list[str]]:
    """The sheets to export and notes about the ones left out."""
    notes = []
    chosen = []
    if which == FIRST:
        pool = [s for s in book.sheets if s.part and (hidden or not s.hidden)][:1]
    elif which == NAMED:
        want = {n.casefold() for n in names}
        pool = [s for s in book.sheets if s.name.casefold() in want]
        have = {s.name.casefold() for s in book.sheets}
        missing = [n for n in names if n.casefold() not in have]
        if missing:
            notes.append("no sheet named " + ", ".join(missing))
    else:
        pool = book.sheets
    for s in pool:
        if s.part is None:
            notes.append(f"{s.name} is a chart sheet (no cells)")
        elif s.hidden and not hidden and which != NAMED:
            notes.append(f"{s.name} is hidden (not exported)")
        else:
            chosen.append(s)
    return chosen, notes


def options(which: str, names_text: str, encoding: str, delimiter: str, date_style: str, guard: bool) -> dict:
    if which not in WHICH:
        fail("Choose which sheets to export.")
    names = [n.strip() for n in re.split(r"[,\n]", names_text or "") if n.strip()]
    if which == NAMED and not names:
        fail("Type the sheet names to export, separated by commas.")
    if encoding not in ENCODINGS:
        fail("Choose the text encoding.")
    if delimiter not in DELIMITERS:
        fail("Choose the separator.")
    if date_style not in DATE_STYLES:
        fail("Choose how dates are written.")
    return {"which": which, "names": names, "encoding": ENCODINGS[encoding], "delimiter": DELIMITERS[delimiter],
            "date_fmt": DATE_STYLES[date_style], "guard": bool(guard)}


def export_all(books: list[Path], out_dir: Path, opts: dict, hidden: bool) -> tuple[list[list], int, int]:
    """Export every chosen sheet; one bad workbook or sheet never stops the rest.
    Returns (table rows, CSV files written, problems)."""
    table: list[list] = []
    written = problems = 0
    for p in books:
        try:
            book = open_book(p)
        except InputError as e:
            table.append([p.name, "", "", "", "not exported", str(e)])
            problems += 1
            continue
        try:
            sheets, notes = pick_sheets(book, opts["which"], opts["names"], hidden)
            if notes:
                table.append([p.name, "", "", "", "left out", "; ".join(notes)])
            single = len(book.sheets) == 1
            for s in sheets:
                name = safe_name(p.stem) if single else safe_name(f"{p.stem} - {s.name}")
                out = unique_path(out_dir / f"{name}.csv")
                try:
                    st = export_sheet(book, s, out, opts)
                except InputError as e:
                    table.append([p.name, s.name, "", "", "not exported", str(e)])
                    problems += 1
                    continue
                except (ET.ParseError, zipfile.BadZipFile, OSError, KeyError, ValueError) as e:
                    table.append([p.name, s.name, "", "", "not exported", f"the sheet is damaged ({e.__class__.__name__})"])
                    problems += 1
                    continue
                bits = []
                if st.no_result:
                    bits.append(f"{st.no_result:,} formula cell(s) had no saved result (open and save the workbook "
                                "in Excel to calculate them)")
                if st.guarded:
                    bits.append(f"{st.guarded:,} cell(s) starting with = + - @ got a ' in front")
                table.append([p.name, s.name, st.rows, st.cols, out.name, "; ".join(bits)])
                written += 1
        finally:
            book.zip.close()
    return table, written, problems
