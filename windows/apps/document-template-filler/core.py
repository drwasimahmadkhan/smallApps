"""Document Template Filler core: fill {{placeholders}} in a Word .docx template, once from typed
values or once per row of an Excel/CSV sheet (a simple mail merge without Word)."""
from __future__ import annotations

import re
from pathlib import Path

from smallapps_win.files import unique_path
from smallapps_win.spec import fail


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
    rows = [[" ".join(str(c).split()) for c in r] for r in raw_rows]
    rows = [r for r in rows if any(r)]
    if not rows:
        fail(f"{p.name} is empty. The first row should hold column names such as Name.")
    headers = rows[0]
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


# ---------- editing the text of a .docx without disturbing its layout ----------
# A .docx is a zip of XML parts. Word often splits one visible word over several "runs" (w:r) with
# their own w:t text pieces (after spell-check, an edit, a font change), so "{{Name}}" may be stored as
# "{{", "Na", "me}}". Each paragraph's pieces are joined, matches are found in the joined text and the
# new text is written back into the pieces: it takes the formatting of the run where the match starts.
# Only the text inside w:t elements is changed; every other byte of the file is kept as it was, so
# styles, tables, pictures and Word's compatibility settings survive.
import html as _html
import zipfile as _zipfile
from xml.sax.saxutils import escape as _escape

W_MAIN = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
TEXT_PARTS = ("document.main", "document.macroEnabled.main", "template.main", "header", "footer", "footnotes", "endnotes")
MAX_PART = 200 * 1024 * 1024  # uncompressed size of one XML part (zip bomb guard)
BAD_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")  # not allowed in XML: Word would call the file corrupt


def text_parts(z: _zipfile.ZipFile) -> list[str]:
    """Names of the parts that hold document text: body, headers, footers, footnotes, endnotes."""
    try:
        types = z.read("[Content_Types].xml").decode("utf-8", errors="replace")
    except KeyError:
        return []
    out = []
    for m in re.finditer(r'<Override\b[^>]*>', types):
        tag = m.group(0)
        name = re.search(r'PartName="([^"]+)"', tag)
        ctype = re.search(r'ContentType="([^"]+)"', tag)
        if name and ctype and "wordprocessingml" in ctype.group(1) and \
                any(ctype.group(1).endswith(f".{k}+xml") for k in TEXT_PARTS):
            out.append(name.group(1).lstrip("/"))
    return out


def _tokens(xml: str, p: str):
    """Paragraph starts/ends, text pieces and tabs/breaks, in order."""
    return re.finditer(
        rf"<{p}:p(?=[\s>/])[^>]*?(?P<pself>/)?>|</{p}:p>"
        rf"|<{p}:t(?=[\s>/])(?P<tattr>[^>]*?)(?:/>|>(?P<text>[^<]*)</{p}:t>)"
        rf"|<{p}:(?P<brk>tab|br|cr)(?=[\s>/])[^>]*/>", xml)


def _paragraphs(xml: str, p: str):
    """Groups of pieces: (start, end, attributes, text or None for a tab/break, char)."""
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
    """A w:t element for new text; spaces at the ends are kept and new lines become line breaks."""
    if not re.search(r'xml:space="preserve"', attrs) and (text != text.strip() or "  " in text or "\n" in text):
        attrs = re.sub(r'\s*xml:space="[^"]*"', "", attrs) + ' xml:space="preserve"'
    lines = BAD_XML.sub("", text).split("\n")
    return f"</{p}:t><{p}:br/><{p}:t{attrs}>".join(_escape(x) for x in lines).join((f"<{p}:t{attrs}>", f"</{p}:t>"))


def edit_xml(xml: str, finder) -> tuple[str, int]:
    """Apply finder(paragraph text) -> [(start, end, new text)] to every paragraph. Returns (xml, matches done)."""
    m = re.search(r'xmlns:(\w+)="' + re.escape(W_MAIN) + '"', xml)
    if not m:
        return xml, 0
    p = m.group(1)
    edits: list[tuple[int, int, str]] = []
    done = 0
    for group in _paragraphs(xml, p):
        full = "".join(t if t is not None else ch for _, _, _, t, ch in group)
        found = finder(full)
        if not found:
            continue
        owner = []  # piece index of every character
        for k, (_, _, _, t, ch) in enumerate(group):
            owner += [k] * len(t if t is not None else ch)
        fixed = {k for k, g in enumerate(group) if g[3] is None}
        new = [[] for _ in group]
        pos = 0
        for s, e, rep in sorted(found):
            if s < pos or e <= s or any(owner[i] in fixed for i in range(s, e)):
                continue  # overlaps an earlier match, or spans a tab or line break: left as it is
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


def open_docx(path: Path) -> _zipfile.ZipFile:
    try:
        z = _zipfile.ZipFile(path)
    except (_zipfile.BadZipFile, OSError) as e:
        if isinstance(e, PermissionError):
            fail(f"{path.name} could not be opened. Close it in Word and try again.")
        fail(f"{path.name} is not a Word .docx file (or it is password protected). Old .doc files must be saved as .docx in Word first.")
    parts = text_parts(z)
    if not parts:
        z.close()
        fail(f"{path.name} is not a Word document (no document text inside).")
    for name in parts:
        if z.getinfo(name).file_size > MAX_PART:
            z.close()
            fail(f"{path.name} is too large to edit safely.")
    return z


def read_part(z: _zipfile.ZipFile, name: str) -> str | None:
    raw = z.read(name)
    for enc in ("utf-8-sig", "utf-16"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return None


def write_docx(src: Path, dest: Path, finder) -> int:
    """Copy src to dest with finder applied to every text part. Written to a temporary file first,
    so a failure never leaves a half-written document. Returns the number of matches replaced."""
    tmp = dest.with_name(dest.name + ".part")
    total = 0
    try:
        with open_docx(src) as zin, _zipfile.ZipFile(tmp, "w") as zout:
            parts = set(text_parts(zin))
            for info in zin.infolist():
                data = zin.read(info)
                if info.filename in parts:
                    xml = read_part(zin, info.filename)
                    if xml is not None:
                        new, n = edit_xml(xml, finder)
                        if n:
                            data = new.encode("utf-8")
                            total += n
                zout.writestr(info, data)
        tmp.replace(dest)
    except OSError as e:
        tmp.unlink(missing_ok=True)
        fail(f"Could not save {dest.name}: {e.strerror or e}. Close it in Word, or choose another folder.")
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return total


def count_docx(src: Path, finder) -> int:
    """How many matches a replacement would make, without writing anything."""
    total = 0
    with open_docx(src) as z:
        for name in text_parts(z):
            xml = read_part(z, name)
            if xml is not None:
                total += edit_xml(xml, finder)[1]
    return total


def docx_text(src: Path) -> str:
    """All paragraph text of the text parts (for checks and tests)."""
    out = []
    with open_docx(src) as z:
        for name in text_parts(z):
            xml = read_part(z, name) or ""
            m = re.search(r'xmlns:(\w+)="' + re.escape(W_MAIN) + '"', xml)
            if m:
                out += ["".join(t if t is not None else ch for _, _, _, t, ch in g) for g in _paragraphs(xml, m.group(1))]
    return "\n".join(out)


# ---------- placeholders ----------
SYNTAXES = {
    "{{Name}}": r"\{\{\s*([^{}\n]{1,60}?)\s*\}\}",
    "<<Name>>": r"<<\s*([^<>\n]{1,60}?)\s*>>",
    "«Name»": r"«\s*([^«»\n]{1,60}?)\s*»",
    "[Name]": r"\[\s*([^\[\]\n]{1,60}?)\s*\]",
}
MAX_DOCS = 2000
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def key(name: str) -> str:
    return " ".join(name.split()).lower()


def placeholders(template: Path, syntax: str) -> list[str]:
    """Placeholder names used in the template, in order of first use (as written)."""
    rx = re.compile(SYNTAXES[syntax])
    seen: dict[str, str] = {}

    def finder(text):
        for m in rx.finditer(text):
            seen.setdefault(key(m.group(1)), m.group(1).strip())
        return []

    with open_docx(template) as z:
        for name in text_parts(z):
            xml = read_part(z, name)
            if xml is not None:
                edit_xml(xml, finder)
    return list(seen.values())


def parse_values(text: str) -> dict[str, str]:
    """'Name = Ali Khan' lines (':' works too) for filling one document."""
    out: dict[str, str] = {}
    for n, line in enumerate((text or "").splitlines(), 1):
        if not line.strip():
            continue
        m = re.match(r"\s*([^=:]{1,60}?)\s*[=:]\s?(.*)$", line)
        if not m or not m.group(1).strip():
            fail(f'Line {n} "{line.strip()[:40]}" is not a value. Write one per line as Name = Ali Khan.')
        out[key(m.group(1))] = m.group(2).rstrip().replace("\\n", "\n")
    if not out:
        fail("Type the values (one per line, like Name = Ali Khan) or choose a sheet.")
    return out


def check_fields(used: list[str], available: list[str], leave_unknown: bool) -> list[str]:
    """Placeholders with no value. Refused unless the user chose to leave them as they are."""
    have = {key(a) for a in available}
    missing = [u for u in used if key(u) not in have]
    if missing and not leave_unknown:
        fail(f"The template has {', '.join(missing)} but there is no value or column for "
             f"{'it' if len(missing) == 1 else 'them'}. Available: {', '.join(available) or 'none'}. "
             "Fix the names, or tick 'Leave unknown placeholders as they are'.")
    return missing


def make_finder(syntax: str, values: dict[str, str]):
    rx = re.compile(SYNTAXES[syntax])

    def finder(text):
        return [(m.start(), m.end(), values[key(m.group(1))]) for m in rx.finditer(text) if key(m.group(1)) in values]
    return finder


def file_label(value: str, fallback: str) -> str:
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", " ".join((value or "").split())).strip(". ")[:80]
    if not s or s.split(".")[0].upper() in RESERVED:
        return fallback
    return s


def fill_all(template: Path, records: list[dict[str, str]], syntax: str, out_dir: Path, name_key: str | None,
             used: list[str]) -> list[list]:
    """One filled copy per record. Returns table rows: #, file name, placeholders filled, empty values used."""
    if len(records) > MAX_DOCS:
        fail(f"{len(records):,} documents is more than {MAX_DOCS:,} in one go. Split the sheet.")
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for n, rec in enumerate(records, 1):
        label = file_label(rec.get(name_key, "") if name_key else "", f"{n:03d}") if len(records) > 1 else ""
        dest = unique_path(out_dir / (f"{template.stem} - {label}.docx" if label else f"{template.stem} filled.docx"))
        done = write_docx(template, dest, make_finder(syntax, rec))
        blanks = [u for u in used if key(u) in rec and not rec[key(u)].strip()]
        rows.append([n, dest.name, done, ("empty: " + ", ".join(blanks)) if blanks else ""])
    return rows
