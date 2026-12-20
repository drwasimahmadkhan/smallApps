"""CSV to Excel core: turn CSV files into real .xlsx workbooks without Excel's guessing.

Opening a CSV straight in Excel drops leading zeros (0300 1234567 becomes 3001234567), rounds long ID and
account numbers to 15 digits and turns codes like 1E5 or 3-4 into numbers or dates. This app writes each
cell itself: only plain numbers become numbers, only real dates in the order the user chose become dates,
and everything else (phone numbers, CNICs, codes, text that starts with =) is kept exactly as typed.

The .xlsx is written with the standard library (an .xlsx file is a zip of XML parts). Cells are never
written as formulas, so a CSV cell such as =HYPERLINK(...) stays harmless text.
"""
from __future__ import annotations

import csv
import io
import re
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from xml.sax.saxutils import escape

from smallapps_win.files import is_write_error, move_no_replace, remove_partial, unique_path, write_error_message
from smallapps_win.spec import fail

MAX_BYTES = 100 * 1024 * 1024       # one CSV; bigger files are better split first
MAX_ROWS = 1_048_576                # Excel's rows per sheet
MAX_COLS = 16_384                   # Excel's columns per sheet (A to XFD)
MAX_CELL = 32_767                   # Excel's characters per cell
MAX_FILES = 500
WIDTH_SAMPLE = 2000                 # rows looked at to size the columns
csv.field_size_limit(max(csv.field_size_limit(), 16 * 1024 * 1024))  # long cells are shortened, not refused

DELIMITERS = {"Auto": None, "Comma (,)": ",", "Semicolon (;)": ";", "Tab": "\t", "Pipe (|)": "|"}
ENCODINGS = {"Auto": None, "UTF-8": "utf-8", "Windows-1252 (older Excel CSV)": "cp1252", "UTF-16": "utf-16"}
VALUES_ALL, VALUES_NUM, VALUES_TEXT = ("Numbers and dates become values", "Numbers become values, dates stay text",
                                       "Keep every cell as text")
VALUE_MODES = [VALUES_ALL, VALUES_NUM, VALUES_TEXT]
DAY_FIRST, MONTH_FIRST = "Day first (16-12-2026)", "Month first (12/16/2026)"
DATE_ORDERS = [DAY_FIRST, MONTH_FIRST]
EACH, COMBINED = "A workbook for each CSV", "One workbook, a sheet for each CSV"
MODES = [EACH, COMBINED]

CSV_EXT = (".csv", ".txt", ".tsv")
CSV_TYPES = [("CSV files", "*.csv *.txt *.tsv"), ("All files", "*.*")]

# Plain numbers only: optional minus, digits (optionally grouped 1,234,567 or 1,23,45,678), optional decimals.
_NUMBER = re.compile(r"-?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3})(?:\.[0-9]+)?|-?\.[0-9]+")
_ISO = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T](\d{1,2}):(\d{2})(?::(\d{2}))?)?")
_DMY = re.compile(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})(?: (\d{1,2}):(\d{2})(?::(\d{2}))?)?")
_BAD_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")
_EPOCH = datetime(1899, 12, 30)     # Excel's day 0 (counts correctly from 1 March 1900 on)

STYLE_HEADER, STYLE_DATE, STYLE_DATETIME = 1, 2, 3


@dataclass
class Stats:
    rows: int = 0
    cols: int = 0
    numbers: int = 0
    dates: int = 0
    kept_text: int = 0        # looked like a date in the other order, or an invalid date: kept as typed
    cut: int = 0              # cells longer than Excel allows, shortened
    cleaned: int = 0          # cells with control characters Excel cannot store, removed
    sheets: list[str] = field(default_factory=list)


# ---------- reading the CSV ----------

def decode(raw: bytes, encoding: str | None) -> str:
    """The file's text. Auto: a byte-order mark decides, else UTF-8, else Windows-1252 (Excel's old CSV)."""
    if encoding:
        if encoding == "utf-8" and raw.startswith(b"\xef\xbb\xbf"):
            raw = raw[3:]
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError as e:
            fail(f"The file is not valid {encoding.upper()} text (byte {e.start + 1:,}). Choose Auto or another encoding.")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", errors="replace")
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def sniff_delimiter(text: str) -> str:
    """The separator used most on the first non-empty line, counting only outside quotes."""
    first = next((ln for ln in text.splitlines() if ln.strip()), "")
    outside = re.sub(r'"[^"]*"', "", first)
    best = max(",;\t|", key=outside.count)
    return best if outside.count(best) else ","


def read_rows(path: Path, delimiter: str | None, encoding: str | None):
    """(delimiter used, iterator of rows) for one CSV file, with friendly errors."""
    try:
        size = path.stat().st_size
    except OSError as e:
        fail(f"{path.name} could not be opened ({e.strerror or e}).")
    if size > MAX_BYTES:
        fail(f"{path.name} is larger than {MAX_BYTES // (1024 * 1024)} MB. Split it first (for example with CSV Splitter).")
    try:
        raw = path.read_bytes()
    except PermissionError:
        fail(f"{path.name} is open in another program. Close it and try again.")
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    if raw[:2] == b"PK":
        fail(f"{path.name} is already an Excel (or zip) file, not a CSV.")
    text = decode(raw, encoding)
    if not text.strip():
        fail(f"{path.name} is empty.")
    delim = delimiter or sniff_delimiter(text)
    return delim, csv.reader(io.StringIO(text, newline=""), delimiter=delim)


# ---------- deciding what each cell becomes ----------

def as_number(s: str) -> str | None:
    """'1,234.50' -> '1234.50'. None for anything Excel would mangle: leading zeros (phone numbers, codes),
    more than 15 digits (CNIC and account numbers lose digits), a leading +, exponents, currency or %."""
    if not _NUMBER.fullmatch(s):
        return None
    plain = s.replace(",", "")
    body = plain.lstrip("-")
    whole = body.split(".")[0]
    if len(whole) > 1 and whole.startswith("0"):
        return None
    if len(body.replace(".", "").lstrip("0")) > 15:
        return None
    try:
        d = Decimal(plain)
    except InvalidOperation:
        return None
    if d == 0:
        return "0"
    return plain.replace("-.", "-0.") if not plain.startswith(".") else "0" + plain


def as_date(s: str, month_first: bool) -> tuple[float, bool] | None | str:
    """(Excel serial, has time) for a date; 'other' when it is a date only in the other day/month order or
    an impossible date; None when it does not look like a date at all."""
    m = _ISO.fullmatch(s)
    if m:
        y, mo, d = int(m[1]), int(m[2]), int(m[3])
        hh, mm, ss = m[4], m[5], m[6]
    else:
        m = _DMY.fullmatch(s)
        if not m:
            return None
        a, b, y = int(m[1]), int(m[2]), int(m[3])
        d, mo = (b, a) if month_first else (a, b)
        hh, mm, ss = m[4], m[5], m[6]
    try:
        dt = datetime(y, mo, d, int(hh or 0), int(mm or 0), int(ss or 0))
    except ValueError:
        return "other"
    if dt.year < 1901:
        return "other"
    delta = dt - _EPOCH
    return delta.days + delta.seconds / 86400, hh is not None


def clean_text(s: str, st: Stats) -> str:
    if _BAD_XML.search(s):
        s = _BAD_XML.sub("", s)
        st.cleaned += 1
    if len(s) > MAX_CELL:
        s = s[:MAX_CELL]
        st.cut += 1
    return s


def column_letter(n: int) -> str:
    """1 -> A, 26 -> Z, 27 -> AA, 16384 -> XFD."""
    out = ""
    while n:
        n, r = divmod(n - 1, 26)
        out = chr(65 + r) + out
    return out


def cell_xml(ref: str, value: str, mode: str, month_first: bool, st: Stats, header: bool) -> str:
    if value == "":
        return ""
    if header:
        return f'<c r="{ref}" s="{STYLE_HEADER}" t="inlineStr"><is><t xml:space="preserve">{escape(clean_text(value, st))}</t></is></c>'
    v = value.strip()
    if mode != VALUES_TEXT:
        num = as_number(v)
        if num is not None:
            st.numbers += 1
            return f'<c r="{ref}"><v>{num}</v></c>'
        if mode == VALUES_ALL:
            d = as_date(v, month_first)
            if isinstance(d, tuple):
                st.dates += 1
                serial, has_time = d
                return f'<c r="{ref}" s="{STYLE_DATETIME if has_time else STYLE_DATE}"><v>{serial:.15g}</v></c>'
            if d == "other":
                st.kept_text += 1
    return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{escape(clean_text(value, st))}</t></is></c>'


# ---------- writing the workbook ----------

def sheet_name(stem: str, taken: set[str]) -> str:
    """A valid, unique Excel sheet name: at most 31 characters, none of [ ] : * ? / \\, not blank."""
    base = re.sub(r"[\[\]:*?/\\]", "_", stem).strip().strip("'") or "Sheet"
    if base.lower() == "history":  # reserved by Excel
        base = "History_"
    name, n = base[:31], 2
    while name.lower() in taken:
        tail = f" ({n})"
        name, n = base[:31 - len(tail)] + tail, n + 1
    taken.add(name.lower())
    return name


STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<numFmts count="2"><numFmt numFmtId="164" formatCode="dd\\-mmm\\-yyyy"/><numFmt numFmtId="165" formatCode="dd\\-mmm\\-yyyy hh:mm"/></numFmts>
<fonts count="2"><font><sz val="11"/><name val="Calibri"/><family val="2"/></font><font><b/><sz val="11"/><name val="Calibri"/><family val="2"/></font></fonts>
<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>
<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="4"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/><xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/><xf numFmtId="165" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""
NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" ' \
     'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'


class Workbook:
    """Sheets are streamed into the zip one at a time; finish() adds the workbook parts."""

    def __init__(self, path: Path):
        self.zip = zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED)
        self.sheets: list[tuple[str, str | None]] = []   # (name, autofilter range)
        self.taken: set[str] = set()

    def add_sheet(self, stem: str, rows, opts: dict, st: Stats) -> None:
        """Write rows (an iterator of lists) as one sheet, or more when there are more rows than a sheet holds
        (each continuation sheet starts with the header row again)."""
        rows, part, header_row = iter(rows), 1, None
        while rows is not None:
            name = sheet_name(stem if part == 1 else f"{stem} ({part})", self.taken)
            rows, header_row = self._one_sheet(name, rows, opts, st, header_row if part > 1 else None)
            st.sheets.append(name)
            part += 1

    def _one_sheet(self, name, rows, opts, st, repeat_header):
        """Write one sheet; returns (iterator of the rows that did not fit or None, the header row)."""
        idx = len(self.sheets) + 1
        has_header = opts["header"]
        buffer: list[list[str]] = [repeat_header] if repeat_header is not None else []
        for r in rows:
            buffer.append(r)
            if len(buffer) >= WIDTH_SAMPLE:
                break
        header_row = buffer[0] if has_header and buffer else None
        widths: dict[int, int] = {}
        for r in buffer:
            for i, c in enumerate(r[:MAX_COLS]):
                widths[i] = max(widths.get(i, 0), min(len(c), 60))
        ncols = max(widths) + 1 if widths else 1
        overflow = None
        max_col = 0
        with self.zip.open(f"xl/worksheets/sheet{idx}.xml", "w", force_zip64=True) as f:
            def w(s: str):
                f.write(s.encode("utf-8"))
            w(f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<worksheet {NS}><sheetViews>'
              f'<sheetView workbookViewId="0"{" tabSelected=\"1\"" if idx == 1 else ""}>')
            if has_header:
                w('<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
                  '<selection pane="bottomLeft" activeCell="A2" sqref="A2"/>')
            w('</sheetView></sheetViews><sheetFormatPr defaultRowHeight="15"/><cols>')
            for i in range(ncols):
                wid = max(8, min(60, widths.get(i, 0) + 2))
                w(f'<col min="{i + 1}" max="{i + 1}" width="{wid}" customWidth="1"/>')
            w("</cols><sheetData>")
            n = 0
            chained = _chain(buffer, rows)
            for r in chained:
                if n >= MAX_ROWS:
                    overflow = _chain([r], chained)
                    break
                n += 1
                if len(r) > MAX_COLS:
                    fail(f"A row has {len(r):,} columns; Excel allows at most {MAX_COLS:,}.")
                max_col = max(max_col, len(r))
                head = has_header and n == 1
                cells = "".join(cell_xml(f"{column_letter(i + 1)}{n}", c, opts["values"], opts["month_first"], st, head)
                                for i, c in enumerate(r))
                w(f'<row r="{n}">{cells}</row>')
            w("</sheetData>")
            filt = None
            if has_header and n >= 1 and max_col:
                filt = f"A1:{column_letter(max_col)}{n}"
                w(f'<autoFilter ref="{filt}"/>')
            w('<pageMargins left="0.7" right="0.7" top="0.75" bottom="0.75" header="0.3" footer="0.3"/></worksheet>')
        st.rows += n - (1 if has_header and n else 0)
        st.cols = max(st.cols, max_col)
        self.sheets.append((name, filt))
        return overflow, header_row

    def finish(self) -> None:
        z, n = self.zip, len(self.sheets)
        over = "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
                       'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                       for i in range(1, n + 1))
        z.writestr("[Content_Types].xml",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                   '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                   '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
                   + over + "</Types>")
        z.writestr("_rels/.rels",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
                   "</Relationships>")
        sheets = "".join(f'<sheet name="{escape(nm, {chr(34): "&quot;"})}" sheetId="{i}" r:id="rId{i}"/>'
                         for i, (nm, _) in enumerate(self.sheets, 1))
        names = "".join(
            f'<definedName name="_xlnm._FilterDatabase" localSheetId="{i}" hidden="1">'
            f"{escape(_quoted(nm))}!{_absolute(filt)}</definedName>"
            for i, (nm, filt) in enumerate(self.sheets) if filt)
        z.writestr("xl/workbook.xml",
                   f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<workbook {NS}>'
                   f"<bookViews><workbookView/></bookViews><sheets>{sheets}</sheets>"
                   + (f"<definedNames>{names}</definedNames>" if names else "") + "</workbook>")
        rels = "".join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                       f'relationships/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1, n + 1))
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + rels +
                   f'<Relationship Id="rId{n + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                   'relationships/styles" Target="styles.xml"/></Relationships>')
        z.writestr("xl/styles.xml", STYLES)
        z.close()

    def abort(self) -> None:
        try:
            self.zip.close()
        except Exception:  # noqa: BLE001 - the half-written file is removed anyway
            pass


def _chain(first, rest):
    yield from first
    yield from rest


def _quoted(name: str) -> str:
    return "'" + name.replace("'", "''") + "'"


def _absolute(ref: str) -> str:
    a, b = ref.split(":")
    return "$" + re.sub(r"(\d)", r"$\1", a, count=1) + ":$" + re.sub(r"(\d)", r"$\1", b, count=1)


def write_workbook(out: Path, sources: list[tuple[str, object]], opts: dict, stats: list[Stats]) -> Path:
    """Write sources [(sheet stem, rows iterator)] into `out` through a temporary file, never replacing a file."""
    tmp = unique_path(out.with_name(out.name + ".part"))
    wb = None
    try:
        wb = Workbook(tmp)
        for (stem, rows), st in zip(sources, stats):
            try:
                wb.add_sheet(stem, rows, opts, st)
            except csv.Error as e:
                fail(f"{stem}: the CSV is damaged near line {getattr(rows, 'line_num', '?')} ({e}).")
        wb.finish()
        move_no_replace(tmp, out)
    except FileExistsError:
        remove_partial(tmp)
        fail(f"A file named {out.name} appeared while this one was being made, so nothing was saved. Run again.")
    except BaseException as e:
        if wb is not None:
            wb.abort()
        remove_partial(tmp)
        if is_write_error(e):
            fail(write_error_message(out, e))
        raise
    return out


def check_files(paths: list[Path]) -> None:
    if len(paths) > MAX_FILES:
        fail(f"Choose at most {MAX_FILES} files at a time.")
    for p in paths:
        if p.suffix.lower() in (".xlsx", ".xlsm", ".xls", ".ods"):
            fail(f"{p.name} is already a spreadsheet. Choose CSV files.")
        if p.suffix.lower() not in CSV_EXT:
            fail(f"{p.name} is not a CSV file (.csv, .txt or .tsv).")


def options(values: str, date_order: str, header: bool) -> dict:
    if values not in VALUE_MODES:
        fail("Choose what happens to numbers and dates.")
    if date_order not in DATE_ORDERS:
        fail("Choose how dates are written in the CSV.")
    return {"values": values, "month_first": date_order == MONTH_FIRST, "header": bool(header)}


def describe(st: Stats) -> str:
    bits = []
    if len(st.sheets) > 1:
        bits.append(f"more than {MAX_ROWS:,} rows, so continued on {len(st.sheets) - 1} more sheet(s)")
    if st.kept_text:
        bits.append(f"{st.kept_text:,} date-like cell(s) kept as text (not a real date in the chosen day/month order)")
    if st.cut:
        bits.append(f"{st.cut:,} cell(s) longer than {MAX_CELL:,} characters were shortened")
    if st.cleaned:
        bits.append(f"{st.cleaned:,} cell(s) had control characters removed")
    return "; ".join(bits)


def convert(paths: list[Path], out_dir: Path | None, mode: str, delimiter: str | None, encoding: str | None,
            opts: dict) -> tuple[list[list], int, int]:
    """Convert every file; one bad file never stops the others. Returns (table rows, done, failed)."""
    if mode not in MODES:
        fail("Choose whether to make one workbook or one per CSV.")
    table: list[list] = []
    done = failed = 0
    if mode == EACH:
        for p in paths:
            st = Stats()
            try:
                delim, rows = read_rows(p, delimiter, encoding)
                out = unique_path((out_dir or p.parent) / (p.stem + ".xlsx"))
                write_workbook(out, [(p.stem, rows)], opts, [st])
                table.append([p.name, st.rows, st.cols, st.numbers, st.dates, out.name, _delim_name(delim), describe(st)])
                done += 1
            except Exception as e:  # noqa: BLE001 - reported in the table, the batch goes on
                failed += 1
                table.append([p.name, "", "", "", "", "not converted", "", _message(e)])
        return table, done, failed
    readable, stats = [], []
    for p in paths:
        try:
            delim, rows = read_rows(p, delimiter, encoding)
            readable.append((p, delim, rows))
            stats.append(Stats())
        except Exception as e:  # noqa: BLE001
            failed += 1
            table.append([p.name, "", "", "", "", "not added", "", _message(e)])
    if not readable:
        return table, 0, failed
    first = readable[0][0]
    out = unique_path((out_dir or first.parent) / ("Combined.xlsx" if len(readable) > 1 else first.stem + ".xlsx"))
    write_workbook(out, [(p.stem, rows) for p, _, rows in readable], opts, stats)
    for (p, delim, _), st in zip(readable, stats):
        table.append([p.name, st.rows, st.cols, st.numbers, st.dates, f"{out.name} (sheet {', '.join(st.sheets)})",
                      _delim_name(delim), describe(st)])
        done += 1
    return table, done, failed


def _delim_name(d: str) -> str:
    return {",": "comma", ";": "semicolon", "\t": "tab", "|": "pipe"}.get(d, repr(d))


def _message(e: Exception) -> str:
    from smallapps_win.spec import InputError

    if isinstance(e, InputError):
        return str(e)
    if isinstance(e, csv.Error):
        return f"The CSV is damaged ({e})."
    return f"Could not convert ({e.__class__.__name__}: {e})."
