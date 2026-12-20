"""Mail Merge (Excel + Template) core: one personalised letter per row of an Excel sheet or CSV.

The template is a Word .docx or a plain .txt. Fields can be:
  * Word's own mail-merge fields (Mailings > Insert Merge Field, shown as «Name»), so a template made for
    Word's mail merge works as it is - with the usual switches: \\# "#,##0" (numbers), \\@ "d MMMM yyyy"
    (dates), \\* Upper / Lower / Caps / FirstCap, \\b "text before" and \\f "text after" (only when not empty);
  * typed placeholders such as {{Name}} or {{Fee \\# "#,##0"}}, which also work in .txt templates.
The letters go into one document (each starting on a new page, like Word's "Edit individual documents")
or into one file per row.
"""
from __future__ import annotations

import html as _html
import re
import zipfile as _zipfile
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from xml.sax.saxutils import escape as _escape

from smallapps_win.files import move_no_replace, remove_partial, unique_path, write_error_message
from smallapps_win.spec import InputError, Result, fail, number


# ---------- reading the list: CSV saved from Excel, or the .xlsx file itself ----------
TABLE_TYPES = [("Excel or CSV", "*.xlsx *.csv *.txt"), ("All files", "*.*")]
MAX_ROWS = 5000
MAX_XML = 50 * 1024 * 1024  # uncompressed size of one part of an .xlsx (zip bomb guard)


def _decode(raw: bytes) -> str:
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", errors="replace")
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")  # older Excel "CSV (Comma delimited)" on Windows


def _csv_rows(text: str) -> list[list[str]]:
    import csv
    import io

    sample = text[:8192]
    first = sample.splitlines()[0] if sample.strip() else ""
    delim = max(",;\t", key=first.count) if first else ","
    if first.count(delim) == 0:
        delim = ","
    return [list(r) for r in csv.reader(io.StringIO(text), delimiter=delim)]


def _col_index(ref: str) -> int:
    n = 0
    for ch in ref:
        if not ch.isalpha():
            break
        n = n * 26 + (ord(ch.upper()) - 64)
    return n - 1


def _xlsx_number(text: str, is_date: bool) -> str:
    try:
        v = float(text)
    except ValueError:
        return text
    if is_date and 0 < v < 2958466:
        from datetime import date, timedelta

        d = date(1899, 12, 30) + timedelta(days=int(v))
        return d.strftime("%d-%m-%Y")
    if v == int(v) and abs(v) < 1e15:
        return str(int(v))
    return f"{v:.10g}"


def _xlsx_rows(path: Path) -> list[list[str]]:
    import posixpath
    import re as _re
    import zipfile
    import xml.etree.ElementTree as ET

    def part(z, name):
        info = z.getinfo(name)
        if info.file_size > MAX_XML:
            fail(f"{path.name} is too large to read.")
        return ET.fromstring(z.read(name))

    def loc(tag):
        return tag.rsplit("}", 1)[-1]

    try:
        z = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError):
        fail(f"{path.name} is not a readable Excel file. Save it again as .xlsx or CSV.")
    with z:
        names = set(z.namelist())
        try:
            wb = part(z, "xl/workbook.xml")
            sheets = [el for el in wb.iter() if loc(el.tag) == "sheet"]
            rid = next(v for k, v in sheets[0].attrib.items() if k.endswith("}id"))
            rels = part(z, "xl/_rels/workbook.xml.rels")
            target = next(el.get("Target") for el in rels if el.get("Id") == rid)
            sheet_name = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("xl", target))
            shared = []
            if "xl/sharedStrings.xml" in names:
                for si in part(z, "xl/sharedStrings.xml"):
                    bits = []
                    for ch in si:  # plain <t>, or rich-text runs <r><t>; <rPh> phonetic hints are skipped
                        if loc(ch.tag) == "t":
                            bits.append(ch.text or "")
                        elif loc(ch.tag) == "r":
                            bits += [t.text or "" for t in ch if loc(t.tag) == "t"]
                    shared.append("".join(bits))
            date_styles = set()
            if "xl/styles.xml" in names:
                st = part(z, "xl/styles.xml")
                custom = {el.get("numFmtId"): el.get("formatCode", "") for el in st.iter() if loc(el.tag) == "numFmt"}
                xfs = next((el for el in st if loc(el.tag) == "cellXfs"), [])
                for i, xf in enumerate(xf for xf in xfs if loc(xf.tag) == "xf"):
                    fid = int(xf.get("numFmtId", "0"))
                    code = _re.sub(r'"[^"]*"|\[[^\]]*\]', "", custom.get(str(fid), "")).lower()
                    if 14 <= fid <= 22 or 45 <= fid <= 47 or ("d" in code or "y" in code):
                        date_styles.add(str(i))
            sheet = part(z, sheet_name)
        except (KeyError, StopIteration, IndexError, ET.ParseError, ValueError):
            fail(f"{path.name} is not a readable Excel file. Save it again as .xlsx or CSV.")
    rows: list[list[str]] = []
    for r in (el for el in sheet.iter() if loc(el.tag) == "row"):
        cells: dict[int, str] = {}
        for k, c in enumerate(el for el in r if loc(el.tag) == "c"):
            col = _col_index(c.get("r", "")) if c.get("r") else k
            t = c.get("t", "n")
            v = next((x.text or "" for x in c if loc(x.tag) == "v"), "")
            if t == "s":
                try:
                    val = shared[int(v)]
                except (ValueError, IndexError):
                    val = ""
            elif t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter() if loc(x.tag) == "t")
            elif t == "b":
                val = "TRUE" if v == "1" else "FALSE"
            elif t in ("str", "e"):
                val = v
            else:
                val = _xlsx_number(v, c.get("s", "0") in date_styles) if v else ""
            if 0 <= col < 1000:
                cells[col] = val
        if cells:
            rows.append([cells.get(i, "") for i in range(max(cells) + 1)])
        if len(rows) > MAX_ROWS + 1:
            break
    return rows


def _clean_cell(c) -> str:
    """Spaces tidied, but the line breaks inside a cell (Alt+Enter, e.g. an address) are kept."""
    lines = [" ".join(x.split()) for x in str(c).replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    return "\n".join(x for x in lines if x)


def read_table(path_text: str, label: str = "list") -> tuple[list[str], list[list[str]]]:
    """(headers, rows) from an .xlsx (first sheet) or a CSV/TXT file. Blank rows are skipped,
    every row is padded to the header width and cells are trimmed."""
    p = Path((path_text or "").strip().strip('"'))
    if not str(p) or str(p) == ".":
        fail(f"Choose the {label} file (Excel .xlsx or CSV).")
    if not p.is_file():
        fail(f"File not found: {p}")
    ext = p.suffix.lower()
    if ext in (".xls", ".ods"):
        fail(f"{p.name} is an old Excel or LibreOffice file. Save it as .xlsx or CSV first.")
    if ext == ".xlsx" or ext == ".xlsm":
        raw_rows = _xlsx_rows(p)
    else:
        try:
            raw = p.read_bytes()
        except OSError as e:
            fail(f"{p.name} could not be read ({e.strerror or e}).")
        if raw[:2] == b"PK":
            fail(f"{p.name} looks like an Excel file. Give it the .xlsx extension or save it as CSV.")
        raw_rows = _csv_rows(_decode(raw))
    rows = [[_clean_cell(c) for c in r] for r in raw_rows]
    rows = [r for r in rows if any(r)]
    if not rows:
        fail(f"{p.name} is empty. The first row should hold column names such as Name.")
    headers = [" ".join(h.split()) for h in rows[0]]
    while headers and not headers[-1]:
        headers.pop()
    seen: dict[str, int] = {}
    for i, h in enumerate(headers):
        h = h or f"Column {i + 1}"
        k = h.lower()
        seen[k] = seen.get(k, 0) + 1
        headers[i] = h if seen[k] == 1 else f"{h} {seen[k]}"
    body = [(r + [""] * len(headers))[:len(headers)] for r in rows[1:]]
    if len(body) > MAX_ROWS:
        fail(f"{p.name} has more than {MAX_ROWS:,} rows. Split it into smaller lists.")
    return headers, body


def find_column(headers: list[str], wanted: str, label: str, required: bool = True) -> int | None:
    """Index of the column named `wanted` (case and spaces ignored), or a friendly error."""
    key = " ".join((wanted or "").split()).lower()
    if not key:
        if required:
            fail(f"Enter the column name for {label}.")
        return None
    for i, h in enumerate(headers):
        if h.lower() == key:
            return i
    if required:
        fail(f'No column named "{wanted.strip()}" in the list. Columns found: {", ".join(headers)}.')
    return None




# ---------- choosing rows ----------
MAX_DOCS = 2000
OPS = ("!=", ">=", "<=", "=", ">", "<")


def key(name: str) -> str:
    """Column and field names match whatever the case, and Word's First_Name matches a First Name column."""
    return " ".join(str(name or "").replace("_", " ").split()).casefold()


def as_number(text: str) -> Decimal | None:
    s = re.sub(r"^(rs\.?|pkr)\s*", "", " ".join(str(text or "").split()), flags=re.IGNORECASE).replace(",", "")
    s = s.removesuffix("/-").strip()
    if not re.fullmatch(r"[-+]?(\d+\.?\d*|\.\d+)", s):
        return None
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def parse_filter(text: str, headers: list[str]):
    """'City = Lahore', 'Fee Due > 0', 'Status != Paid' -> a test for a row (dict by key). Empty = every row."""
    s = " ".join(str(text or "").split())
    if not s:
        return None, ""
    m = re.fullmatch(r"(.+?)\s*(!=|>=|<=|=|>|<)\s*(.*)", s)
    if not m or not m.group(1).strip():
        fail(f'"{s}" is not a row filter. Write a column, a sign and a value, e.g. City = Lahore or Fee Due > 0.')
    col, op, want = m.group(1).strip(), m.group(2), m.group(3).strip()
    if key(col) not in {key(h) for h in headers}:
        fail(f'No column named "{col}" for the row filter. Columns: {", ".join(headers)}.')
    k = key(col)
    want_n = as_number(want)
    if op in (">", "<", ">=", "<=") and want_n is None:
        fail(f'"{want}" is not a number, so it cannot be compared with {op}. Use = or != for text.')

    def test(rec: dict) -> bool:
        have = rec.get(k, "")
        if op in ("=", "!="):
            hn = as_number(have)
            same = (hn == want_n) if (hn is not None and want_n is not None) else have.casefold() == want.casefold()
            return same if op == "=" else not same
        hn = as_number(have)
        if hn is None:
            return False
        return {">": hn > want_n, "<": hn < want_n, ">=": hn >= want_n, "<=": hn <= want_n}[op]
    return test, f"{col} {op} {want}"


def pick_rows(headers: list[str], rows: list[list[str]], filter_text: str) -> tuple[list[dict], str]:
    records = [{key(h): c for h, c in zip(headers, r)} for r in rows]
    test, label = parse_filter(filter_text, headers)
    if test:
        records = [r for r in records if test(r)]
        if not records:
            fail(f"No rows match the filter {label}.")
    if not records:
        fail("The sheet has column names but no rows.")
    if len(records) > MAX_DOCS:
        fail(f"{len(records):,} letters is more than {MAX_DOCS:,} in one go. Use the row filter or split the sheet.")
    return records, label


# ---------- formatting a value as a field's switches ask ----------
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def parse_date(text: str) -> date | None:
    """Dates as an Excel date cell gives them (17-12-2026), ISO 2026-12-17, 17/12/2026 (day first, as in
    Pakistan), 17.12.2026, 17 Dec 2026 or December 17, 2026."""
    s = " ".join(str(text or "").split()).rstrip(".")
    s = re.sub(r"\s+00:00(:00)?$", "", s)
    for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y", "%d.%m.%Y", "%d %b %Y", "%d %B %Y", "%d-%b-%Y", "%b %d, %Y",
                "%B %d, %Y", "%d %b, %Y", "%d %B, %Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def format_date(d: date, picture: str) -> str:
    out = []
    for tok in re.findall(r"dddd|ddd|dd|d|MMMM|MMM|MM|M|yyyy|yy|'[^']*'|.", picture):
        out.append({"dddd": DAYS[d.weekday()], "ddd": DAYS[d.weekday()][:3], "dd": f"{d.day:02d}", "d": str(d.day),
                    "MMMM": MONTHS[d.month - 1], "MMM": MONTHS[d.month - 1][:3], "MM": f"{d.month:02d}",
                    "M": str(d.month), "yyyy": f"{d.year:04d}", "yy": f"{d.year % 100:02d}"}
                   .get(tok, tok[1:-1] if len(tok) > 1 and tok[0] == "'" else tok))
    return "".join(out)


def format_number(n: Decimal, picture: str) -> str:
    """Word's numeric picture: #,##0 / #,##0.00 / 0.0 / Rs #,##0 /- ; the part before ';' is used."""
    pic = picture.split(";")[0].replace("'", "")
    m = re.search(r"[#0][#0,]*(?:\.[#0]*)?|\.[#0]+", pic)
    if not m:
        return pic
    core_pic = m.group(0)
    whole, _, frac = core_pic.partition(".")
    places = len(frac)
    q = abs(n).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    digits = f"{q:,.{places}f}" if "," in whole else f"{q:.{places}f}"
    zeros = whole.count("0")
    int_part, dot, rest = digits.partition(".")
    if zeros > len(int_part.replace(",", "")):
        int_part = int_part.replace(",", "").rjust(zeros, "0")
    if whole and "0" not in whole and int_part == "0" and places:
        int_part = ""
    sign = "-" if n < 0 and q != 0 else ""
    return pic[:m.start()] + sign + int_part + dot + rest + pic[m.end():]


def split_switches(instr: str) -> tuple[str, list[tuple[str, str]]]:
    """'MERGEFIELD "First Name" \\* Upper \\# "#,##0"' -> name and [(switch, argument)]."""
    s = instr.replace("\u201c", '"').replace("\u201d", '"').strip()
    m = re.match(r'"([^"]*)"|(\S+)', s)
    if not m:
        return "", []
    name = (m.group(1) if m.group(1) is not None else m.group(2)).strip()
    rest = s[m.end():]
    switches = [(sw, a or b)
                for sw, a, b in re.findall(r'\\([#@*bfmv])\s*(?:"([^"]*)"|([^\s\\"]+))?', rest)]
    return name, switches


def apply_switches(value: str, switches: list[tuple[str, str]]) -> tuple[str, str | None]:
    """The value as the switches ask. Returns (text, problem or None)."""
    v, problem = value, None
    for sw, arg in switches:
        if sw == "#" and v.strip():
            n = as_number(v)
            if n is None:
                problem = f'"{v}" is not a number'
            else:
                v = format_number(n, arg)
        elif sw == "@" and v.strip():
            d = parse_date(v)
            if d is None:
                problem = f'"{v}" is not a date'
            else:
                v = format_date(d, arg)
    for sw, arg in switches:
        if sw == "*":
            a = arg.lower()
            if a == "upper":
                v = v.upper()
            elif a == "lower":
                v = v.lower()
            elif a == "caps":
                v = re.sub(r"[^\W\d_]+", lambda m: m.group(0)[:1].upper() + m.group(0)[1:].lower(), v)
            elif a == "firstcap":
                v = v[:1].upper() + v[1:]
    if v:
        before = next((a for s, a in switches if s == "b"), "")
        after = next((a for s, a in switches if s == "f"), "")
        v = before + v + after
    return v, problem


# ---------- the fields in a template ----------
UNSUPPORTED = {"IF", "NEXT", "NEXTIF", "SKIPIF", "ASK", "FILLIN", "SET", "DATABASE", "MERGESEQ"}
PLACEHOLDER = re.compile(r"\{\{\s*([^{}\n]{1,120}?)\s*\}\}")


class Field:
    def __init__(self, kind: str, instr: str):
        self.kind = kind          # MERGEFIELD, MERGEREC or PLACEHOLDER
        if kind == "PLACEHOLDER":  # {{Fee Due \# "#,##0"}}: the name is everything before the first switch
            name, _, rest = instr.partition("\\")
            self.name, self.switches = name.strip(), split_switches('"x" \\' + rest)[1] if rest else []
            if key(self.name) == "mergerec":
                self.kind = "MERGEREC"
        else:
            self.name, self.switches = split_switches(instr) if kind != "MERGEREC" else ("", [])

    def value(self, rec: dict, recno: int, problems: list) -> str:
        raw = str(recno) if self.kind == "MERGEREC" else rec.get(key(self.name), "")
        text, problem = apply_switches(raw, self.switches)
        if problem:
            problems.append(f"{self.name}: {problem}")
        return text


def field_from_instr(instr: str) -> Field | None | str:
    """A Field for MERGEFIELD/MERGEREC, None for other fields (PAGE, DATE... kept as they are), or the
    name of a merge field kind this app does not do."""
    s = " ".join(_html.unescape(instr).split())
    word = s.split(" ", 1)[0].upper() if s else ""
    if word == "MERGEFIELD":
        return Field("MERGEFIELD", s[len("MERGEFIELD"):])
    if word == "MERGEREC":
        return Field("MERGEREC", "")
    if word in UNSUPPORTED:
        return word
    return None


# ---------- editing the text of a .docx without disturbing its layout ----------
# (Word splits text into runs; a {{placeholder}} may be stored as "{{", "Na", "me}}". Each paragraph's pieces
# are joined, matches are found in the joined text and the new text is written back into the pieces.)
W_MAIN = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
TEXT_PARTS = ("document.main", "document.macroEnabled.main", "template.main", "header", "footer", "footnotes",
              "endnotes")
MAX_PART = 100 * 1024 * 1024
MAX_OUT = 300 * 1024 * 1024
BAD_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def prefix_of(xml: str) -> str | None:
    m = re.search(r'xmlns:(\w+)="' + re.escape(W_MAIN) + '"', xml)
    return m.group(1) if m else None


def _tokens(xml: str, p: str):
    return re.finditer(
        rf"<{p}:p(?=[\s>/])[^>]*?(?P<pself>/)?>|</{p}:p>"
        rf"|<{p}:t(?=[\s>/])(?P<tattr>[^>]*?)(?:/>|>(?P<text>[^<]*)</{p}:t>)"
        rf"|<{p}:(?P<brk>tab|br|cr)(?=[\s>/])[^>]*/>", xml)


def _paragraphs(xml: str, p: str):
    group: list = []
    for m in _tokens(xml, p):
        if m.group(0).startswith(f"<{p}:p") or m.group(0).startswith(f"</{p}:p"):
            if group:
                yield group
            group = []
        elif m.group("brk"):
            group.append((m.start(), m.end(), None, None, "\t" if m.group("brk") == "tab" else "\n"))
        else:
            group.append((m.start(), m.end(), m.group("tattr") or "", _html.unescape(m.group("text") or ""), None))
    if group:
        yield group


def _piece_xml(p: str, attrs: str, text: str) -> str:
    if not re.search(r'xml:space="preserve"', attrs) and (text != text.strip() or "  " in text or "\n" in text):
        attrs = re.sub(r'\s*xml:space="[^"]*"', "", attrs) + ' xml:space="preserve"'
    lines = BAD_XML.sub("", text).split("\n")
    return f"</{p}:t><{p}:br/><{p}:t{attrs}>".join(_escape(x) for x in lines).join((f"<{p}:t{attrs}>", f"</{p}:t>"))


def edit_text(xml: str, p: str, finder) -> tuple[str, int]:
    """Apply finder(paragraph text) -> [(start, end, new text)] to every paragraph."""
    edits: list[tuple[int, int, str]] = []
    done = 0
    for group in _paragraphs(xml, p):
        full = "".join(t if t is not None else ch for _, _, _, t, ch in group)
        found = finder(full)
        if not found:
            continue
        owner = []
        for k, (_, _, _, t, ch) in enumerate(group):
            owner += [k] * len(t if t is not None else ch)
        fixed = {k for k, g in enumerate(group) if g[3] is None}
        new = [[] for _ in group]
        pos = 0
        for s, e, rep in sorted(found):
            if s < pos or e <= s or any(owner[i] in fixed for i in range(s, e)):
                continue
            for i in range(pos, s):
                new[owner[i]].append(full[i])
            new[owner[s]].append(rep)
            pos = e
            done += 1
        for i in range(pos, len(full)):
            new[owner[i]].append(full[i])
        for k, (start, end, attrs, t, _) in enumerate(group):
            if t is None:
                continue
            text = "".join(new[k])
            if text != t:
                edits.append((start, end, _piece_xml(p, attrs, text)))
    for start, end, piece in sorted(edits, reverse=True):
        xml = xml[:start] + piece + xml[end:]
    return xml, done


def _run_xml(p: str, rpr: str, text: str) -> str:
    return f"<{p}:r>{rpr}{_piece_xml(p, '', text)}</{p}:r>"


def find_fields(xml: str, p: str) -> list[tuple[int, int, str, str]]:
    """Word fields at the top level of a part: (start, end, instruction, formatting of the shown result).
    Both kinds are found: <w:fldSimple w:instr="..."> and the begin/instrText/separate/end runs."""
    found = []
    for m in re.finditer(rf'<{p}:fldSimple\b([^>]*?)(?:/>|>(.*?)</{p}:fldSimple>)', xml, flags=re.S):
        instr = re.search(rf'{p}:instr="([^"]*)"', m.group(1))
        rpr = re.search(rf"<{p}:rPr>.*?</{p}:rPr>|<{p}:rPr/>", m.group(2) or "", flags=re.S)
        found.append((m.start(), m.end(), _html.unescape(instr.group(1)) if instr else "", rpr.group(0) if rpr else ""))
    stack: list[dict] = []
    for r in re.finditer(rf"<{p}:r(?=[\s>/])(?:[^>]*/>|[^>]*>.*?</{p}:r>)", xml, flags=re.S):
        run = r.group(0)
        rpr = re.search(rf"<{p}:rPr>.*?</{p}:rPr>", run, flags=re.S)
        for ev in re.finditer(rf'<{p}:fldChar\b[^>]*{p}:fldCharType="(\w+)"|<{p}:instrText\b[^>]*>([^<]*)</{p}:instrText>'
                              rf'|<{p}:t\b', run):
            kind, instr = ev.group(1), ev.group(2)
            if kind == "begin":
                stack.append({"start": r.start(), "instr": "", "sep": False, "rpr": rpr.group(0) if rpr else None,
                              "res_rpr": None})
            elif not stack:
                continue
            elif kind == "separate":
                stack[-1]["sep"] = True
            elif kind == "end":
                f = stack.pop()
                if not stack:
                    found.append((f["start"], r.end(), _html.unescape(f["instr"]),
                                  f["res_rpr"] if f["res_rpr"] is not None else (f["rpr"] or "")))
            elif instr is not None:
                if not stack[-1]["sep"]:
                    stack[-1]["instr"] += instr
            elif len(stack) == 1 and stack[0]["sep"] and stack[0]["res_rpr"] is None:
                stack[0]["res_rpr"] = rpr.group(0) if rpr else ""
    found.sort()
    out, last = [], -1
    for f in found:  # a fldSimple inside a complex field's result: the outer one wins
        if f[0] >= last:
            out.append(f)
            last = f[1]
    return out


def scan_part(xml: str) -> tuple[list[Field], list[str]]:
    """Merge fields and {{placeholders}} in one part, and any merge field kinds the app cannot do."""
    p = prefix_of(xml)
    if p is None:
        return [], []
    fields, bad = [], []
    for s, e, instr, _ in find_fields(xml, p):
        f = field_from_instr(instr)
        if isinstance(f, str):
            bad.append(f)
        elif f is not None:
            if "</" + p + ":p>" in xml[s:e]:
                fail(f"The merge field {f.name or 'MERGEREC'} runs over two paragraphs. Insert it again in Word.")
            fields.append(f)

    def finder(text):
        for m in PLACEHOLDER.finditer(text):
            fields.append(Field("PLACEHOLDER", m.group(1)))
        return []
    edit_text(xml, p, finder)
    return fields, bad


def fill_part(xml: str, rec: dict, recno: int, problems: list, p: str | None = None) -> tuple[str, int]:
    """Every merge field and {{placeholder}} of a part (or of a piece of one, with its prefix p), filled."""
    p = p or prefix_of(xml)
    if p is None:
        return xml, 0
    done = 0
    for s, e, instr, rpr in reversed(find_fields(xml, p)):
        f = field_from_instr(instr)
        if isinstance(f, Field):
            xml = xml[:s] + _run_xml(p, rpr, f.value(rec, recno, problems)) + xml[e:]
            done += 1

    def finder(text):
        return [(m.start(), m.end(), Field("PLACEHOLDER", m.group(1)).value(rec, recno, problems))
                for m in PLACEHOLDER.finditer(text)]
    xml, n = edit_text(xml, p, finder)
    return xml, done + n


def text_parts(z: _zipfile.ZipFile) -> list[str]:
    try:
        types = z.read("[Content_Types].xml").decode("utf-8", errors="replace")
    except KeyError:
        return []
    out = []
    for m in re.finditer(r"<Override\b[^>]*>", types):
        name = re.search(r'PartName="([^"]+)"', m.group(0))
        ctype = re.search(r'ContentType="([^"]+)"', m.group(0))
        if name and ctype and "wordprocessingml" in ctype.group(1) and \
                any(ctype.group(1).endswith(f".{k}+xml") for k in TEXT_PARTS):
            out.append(name.group(1).lstrip("/"))
    return out


def read_xml(z: _zipfile.ZipFile, name: str) -> str:
    raw = z.read(name)
    for enc in ("utf-8-sig", "utf-16"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    fail(f"Part {name} of the template could not be read.")


class Template:
    """A .docx or .txt template, read once."""

    def __init__(self, path_text: str):
        t = " ".join(str(path_text or "").split()).strip('"')
        if not t:
            fail("Choose the template (.docx or .txt).")
        self.path = Path(t)
        if not self.path.is_file():
            fail(f"File not found: {self.path}")
        self.kind = self.path.suffix.lower()
        if self.kind == ".doc":
            fail(f"{self.path.name} is an old Word .doc file. Open it in Word and save it as .docx.")
        if self.kind not in (".docx", ".txt"):
            fail(f"{self.path.name} is not a .docx or .txt template.")
        self.parts: dict[str, str] = {}
        if self.kind == ".txt":
            raw = self.path.read_bytes()
            if len(raw) > 5 * 1024 * 1024:
                fail(f"{self.path.name} is too big for a text template (over 5 MB).")
            for enc in ("utf-8-sig", "cp1252"):
                try:
                    self.text = raw.decode(enc).replace("\r\n", "\n")
                    break
                except UnicodeDecodeError:
                    continue
            return
        try:
            with _zipfile.ZipFile(self.path) as z:
                names = text_parts(z)
                if not names:
                    fail(f"{self.path.name} is not a Word document (no document text inside).")
                for n in names:
                    if z.getinfo(n).file_size > MAX_PART:
                        fail(f"{self.path.name} is too large to merge safely.")
                    self.parts[n] = read_xml(z, n)
        except (_zipfile.BadZipFile, OSError) as e:
            if isinstance(e, PermissionError):
                fail(f"{self.path.name} could not be opened. Close it in Word and try again.")
            fail(f"{self.path.name} is not a Word .docx file (or it is password protected).")
        self.main = next((n for n in self.parts if re.search(r"(document|template)[^/]*\.xml$", n)
                          and "header" not in n and "footer" not in n), None)
        if self.main is None:
            fail(f"{self.path.name} has no main document part.")

    def fields(self) -> tuple[list[Field], dict[str, list[Field]]]:
        """All fields, and the fields by part (to tell body from headers/footers/footnotes)."""
        if self.kind == ".txt":
            fs = [Field("PLACEHOLDER", m.group(1)) for m in PLACEHOLDER.finditer(self.text)]
            return fs, {"text": fs}
        by_part, bad = {}, []
        for n, xml in self.parts.items():
            fs, b = scan_part(xml)
            by_part[n] = fs
            bad += b
        if bad:
            fail(f"The template uses Word {', '.join(sorted(set(bad)))} field(s), which this app does not do. "
                 "Take them out, or finish this merge in Word.")
        return [f for fs in by_part.values() for f in fs], by_part


def check_columns(fields: list[Field], headers: list[str]) -> list[str]:
    have = {key(h) for h in headers}
    names: dict[str, str] = {}
    for f in fields:
        if f.kind != "MERGEREC":
            names.setdefault(key(f.name), f.name)
    missing = [n for k, n in names.items() if k not in have]
    if missing:
        fail(f"The template has {', '.join(missing)} but the sheet has no such column. "
             f"Columns: {', '.join(headers)}. Fix the names in the template or the sheet.")
    return list(names.values())


# ---------- writing the letters ----------
def _write_zip(template: Template, dest: Path, new_parts: dict[str, str]) -> None:
    """Copy the template to dest with some parts replaced; Word's link to the old data source is taken out
    of the settings so the letters open without asking for it. Written to a .part file first."""
    tmp = dest.with_name(dest.name + ".part")
    try:
        with _zipfile.ZipFile(template.path) as zin, _zipfile.ZipFile(tmp, "w", _zipfile.ZIP_DEFLATED) as zout:
            for info in zin.infolist():
                if info.filename in new_parts:
                    data = new_parts[info.filename].encode("utf-8")
                elif info.filename.endswith("settings.xml") and info.filename.startswith("word/"):
                    xml = read_xml(zin, info.filename)
                    p = prefix_of(xml) or "w"
                    data = re.sub(rf"<{p}:mailMerge\b.*?</{p}:mailMerge>|<{p}:mailMerge\b[^>]*/>", "", xml,
                                  flags=re.S).encode("utf-8")
                else:
                    data = zin.read(info)
                zout.writestr(info, data, compress_type=_zipfile.ZIP_DEFLATED)
        move_no_replace(tmp, dest)
    except FileExistsError:
        remove_partial(tmp)
        fail(f"{dest.name} appeared while the letters were being made. Nothing was replaced; try again.")
    except OSError as e:
        remove_partial(tmp)
        fail(write_error_message(dest, e))
    except BaseException:
        remove_partial(tmp)
        raise


def _copy_ids(body: str, p: str, k: int, next_id: list) -> str:
    """Make a second, third... copy of the letter body safe to sit in one document: bookmarks dropped (their
    names would clash), picture ids renumbered (Word calls a file damaged if two are the same)."""
    if k == 0:
        return body
    body = re.sub(rf"<{p}:bookmark(Start|End)\b[^>]*/>", "", body)
    body = re.sub(r'\s+w14:(paraId|textId)="[^"]*"', "", body)
    body = re.sub(rf"<{p}:id {p}:val=\"[^\"]*\"\s*/>", "", body)

    def renum(m):
        next_id[0] += 1
        return f'{m.group(1)}"{next_id[0]}"'
    return re.sub(r'(<wp:docPr\b[^>]*?\bid=)"\d+"', renum, body)


def combined_docx(template: Template, by_part: dict, records: list[dict], dest: Path) -> list[list]:
    main = template.parts[template.main]
    p = prefix_of(main)
    others = [n for n, fs in by_part.items() if n != template.main and fs]
    if others:
        fail("The template has fields in a header, footer or footnote. Those are shared by every page of one "
             "document, so choose 'One file per row'.")
    if re.search(rf"<{p}:(footnoteReference|endnoteReference|commentReference)\b", main):
        fail("The template has footnotes, endnotes or comments, which cannot be repeated in one document. "
             "Choose 'One file per row'.")
    m = re.search(rf"(<{p}:body\b[^>]*>)(.*)(</{p}:body>)", main, flags=re.S)
    if not m:
        fail("The template's main text could not be found.")
    inner = m.group(2)
    sect = re.search(rf"<{p}:sectPr\b(?:[^>]*/>|.*?</{p}:sectPr>)\s*$", inner, flags=re.S)
    content, last_sect = (inner[:sect.start()], sect.group(0)) if sect else (inner, "")
    if len(content) * len(records) > MAX_OUT:
        fail(f"{len(records):,} copies of this template would make a document of over "
             f"{MAX_OUT // (1024 * 1024)} MB. Use the row filter, or choose 'One file per row'.")
    ids = [int(x) for x in re.findall(r'<wp:docPr\b[^>]*?\bid="(\d+)"', main)]
    next_id = [max(ids, default=0) + 1000]
    brk = f"<{p}:p><{p}:pPr>{last_sect}</{p}:pPr></{p}:p>" if last_sect else \
        f'<{p}:p><{p}:r><{p}:br {p}:type="page"/></{p}:r></{p}:p>'
    pieces, table = [], []
    for k, rec in enumerate(records):
        problems: list[str] = []
        body, n = fill_part(content, rec, k + 1, problems, p)
        pieces.append(_copy_ids(body, p, k, next_id))
        table.append([k + 1, f"page group {k + 1}", n, "; ".join(problems)])
    joined = brk.join(pieces)
    new_main = main[:m.start(2)] + joined + last_sect + main[m.end(2):]
    _write_zip(template, dest, {template.main: new_main})
    return table


RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def file_label(value: str, fallback: str) -> str:
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", " ".join((value or "").split())).strip(". ")[:60]
    if not s or s.split(".")[0].upper() in RESERVED:
        return fallback
    return s


def separate_files(template: Template, records: list[dict], folder: Path, name_key: str) -> list[list]:
    try:
        folder.mkdir(parents=False, exist_ok=False)
    except OSError as e:
        fail(write_error_message(folder, e))
    table = []
    for k, rec in enumerate(records, 1):
        label = file_label(rec.get(name_key, ""), f"{k:03d}")
        dest = unique_path(folder / f"{k:03d} {label}{template.kind}" if label != f"{k:03d}"
                           else folder / f"{k:03d}{template.kind}")
        problems: list[str] = []
        if template.kind == ".txt":
            text, n = fill_text(template.text, rec, k, problems)
            write_text(dest, text)
        else:
            new, n = {}, 0
            for name, xml in template.parts.items():
                filled, c = fill_part(xml, rec, k, problems)
                if c:
                    new[name] = filled
                    n += c
            _write_zip(template, dest, new)
        table.append([k, dest.name, n, "; ".join(problems)])
    return table


def fill_text(text: str, rec: dict, recno: int, problems: list) -> tuple[str, int]:
    count = [0]

    def rep(m):
        count[0] += 1
        return Field("PLACEHOLDER", m.group(1)).value(rec, recno, problems)
    return PLACEHOLDER.sub(rep, text), count[0]


def write_text(dest: Path, text: str) -> None:
    tmp = dest.with_name(dest.name + ".part")
    try:
        tmp.write_bytes(("\ufeff" + text.replace("\n", "\r\n")).encode("utf-8"))
        move_no_replace(tmp, dest)
    except FileExistsError:
        remove_partial(tmp)
        fail(f"{dest.name} appeared while the letters were being made. Nothing was replaced; try again.")
    except OSError as e:
        remove_partial(tmp)
        fail(write_error_message(dest, e))


def combined_text(template: Template, records: list[dict], dest: Path, separator: str) -> list[list]:
    out, table = [], []
    for k, rec in enumerate(records, 1):
        problems: list[str] = []
        text, n = fill_text(template.text, rec, k, problems)
        out.append(text.strip("\n"))
        table.append([k, f"message {k}", n, "; ".join(problems)])
    write_text(dest, ("\n" + separator + "\n").join(out) + "\n")
    return table


# ---------- the whole merge ----------
ONE, EACH = "One document with every letter", "One file per row"
MODES = [ONE, EACH]
SEPARATOR = "-" * 40


def run(v: dict) -> Result:
    template = Template(v.get("template"))
    headers, rows = read_table(v.get("sheet"), "sheet")
    fields, by_part = template.fields()
    if not fields:
        fail(f"No merge fields found in {template.path.name}. In Word use Mailings > Insert Merge Field, or type "
             "placeholders such as {{Name}}.")
    used = check_columns(fields, headers)
    records, label = pick_rows(headers, rows, v.get("filter"))
    mode = v.get("mode") or ONE
    if mode not in MODES:
        fail("Choose how to save the letters.")
    out_text = " ".join(str(v.get("out") or "").split()).strip('"')
    folder = Path(out_text) if out_text else template.path.parent
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    stem = template.path.stem
    if mode == ONE:
        dest = unique_path(folder / f"{stem} - merged{template.kind}")
        table = (combined_text(template, records, dest, SEPARATOR) if template.kind == ".txt"
                 else combined_docx(template, by_part, records, dest))
        saved = ("Saved as", str(dest))
    else:
        name_col = " ".join(str(v.get("name_col") or "").split())
        if name_col and key(name_col) not in {key(h) for h in headers}:
            fail(f'No column named "{name_col}" to name the files. Columns: {", ".join(headers)}.')
        name_key = key(name_col or headers[0])
        dest = unique_path(folder / f"{stem} - merged")
        table = separate_files(template, records, dest, name_key)
        saved = ("Saved in folder", str(dest))
    problems = sum(1 for r in table if r[3])
    empty = []
    for k, rec in enumerate(records):
        blanks = [n for n in used if not rec.get(key(n), "").strip()]
        if blanks:
            empty.append(f"{k + 1}: {', '.join(blanks)}")
    notes = [f"Fields used: {', '.join(used) or 'record number only'}."]
    if label:
        notes.append(f"Only rows where {label}.")
    if empty:
        notes.append("Empty cells (filled with nothing) in letter " + "; ".join(empty[:10])
                     + (f" and {len(empty) - 10} more." if len(empty) > 10 else "."))
    if problems:
        notes.append(f"{problems} letter(s) had a value that did not fit its number or date format; "
                     "it was put in as typed (see the Note column).")
    unused = [h for h in headers if key(h) not in {key(n) for n in used}]
    if unused:
        notes.append(f"Columns not used: {', '.join(unused)}.")
    return Result(items=[("Letters made", f"{len(records):,}"), ("Rows in the sheet", f"{len(rows):,}"), saved,
                         ("Fields in the template", str(len(fields)))],
                  columns=["#", "Letter", "Fields filled", "Note"], rows=table, note=" ".join(notes))
