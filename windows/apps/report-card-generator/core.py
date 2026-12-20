"""Report Card Generator core: results and one-page report cards from a marks sheet.

Each subject's percentage, grade and pass/fail are worked out from its total marks; the overall
percentage is marks obtained over total marks; a student fails overall when any subject is failed
(or marked absent). Positions use standard competition ranking: equal totals share a position and
the next position is skipped (1, 1, 3). The grade scale and pass mark are inputs, with the scale
used by Pakistani boards as the example default.
"""
from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from smallapps_win.spec import fail, number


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


# ---------- drawing and saving pages ----------
MM = 72 / 25.4  # PDF points per millimetre
FONT_FILES = {
    (False, False): ("arial.ttf", "segoeui.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"),
    (True, False): ("arialbd.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"),
    (False, True): ("times.ttf", "georgia.ttf", "DejaVuSerif.ttf", "LiberationSerif-Regular.ttf"),
    (True, True): ("timesbd.ttf", "georgiab.ttf", "DejaVuSerif-Bold.ttf", "LiberationSerif-Bold.ttf"),
}
_FONTS: dict = {}


def font(size: int, bold: bool = False, serif: bool = False):
    """A Windows font (Arial / Times New Roman), or DejaVu elsewhere, or Pillow's own font."""
    from PIL import ImageFont

    key = (max(4, int(size)), bold, serif)
    if key not in _FONTS:
        for name in FONT_FILES[(bold, serif)] + FONT_FILES[(bold, False)]:
            try:
                _FONTS[key] = ImageFont.truetype(name, key[0])
                break
            except OSError:
                continue
        else:
            _FONTS[key] = ImageFont.load_default(key[0])
    return _FONTS[key]


def fit_font(draw, text: str, width: float, size: int, bold: bool = False, serif: bool = False, smallest: int = 6):
    """The largest font up to `size` px in which `text` fits `width` px."""
    size = int(size)
    while size > smallest and draw.textlength(text, font=font(size, bold, serif)) > width:
        size = max(smallest, int(size * 0.92))
    return font(size, bold, serif)


def wrap(draw, text: str, fnt, width: float) -> list[str]:
    """Split text into lines no wider than `width` px (a single over-long word is kept whole)."""
    lines: list[str] = []
    for para in str(text).split("\n"):
        cur = ""
        for word in para.split():
            cand = f"{cur} {word}".strip()
            if cur and draw.textlength(cand, font=fnt) > width:
                lines.append(cur)
                cur = word
            else:
                cur = cand
        lines.append(cur)
    return lines


def parse_color(text: str, label: str = "Colour") -> tuple[int, int, int]:
    from PIL import ImageColor

    t = (text or "").strip()
    if not t:
        fail(f"Enter a {label.lower()}, for example navy or #1F3A93.")
    try:
        return ImageColor.getrgb(t)[:3]
    except ValueError:
        fail(f'"{t}" is not a colour. Use a name like navy or a code like #1F3A93.')


class PdfPages:
    """Write a PDF one page at a time, so hundreds of pages never sit in memory together.

    Each page is a picture (JPEG for photos, lossless Flate for text-only pages) with an invisible
    text layer, so names can still be searched and copied in a PDF reader."""

    def __init__(self, path: Path, title: str = ""):
        self.path = path
        self.tmp = path.with_name(path.name + ".part")
        self.title = title
        self.kids: list[int] = []
        self.offsets: dict[int, int] = {}
        self.next = 4  # 1 catalog, 2 page tree, 3 font
        try:
            self.f = open(self.tmp, "wb")
        except OSError as e:
            fail(f"Cannot write {path}: {e.strerror or e}. Choose another folder.")
        self.f.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        self._obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>", 3)

    def _obj(self, body: bytes, num: int | None = None) -> int:
        if num is None:
            num, self.next = self.next, self.next + 1
        self.offsets[num] = self.f.tell()
        self.f.write(b"%d 0 obj\n" % num + body + b"\nendobj\n")
        return num

    def add(self, img, width_pt: float, height_pt: float, texts=(), jpeg: bool = False) -> None:
        """texts: (text, x, y, size, width) in points from the bottom left; drawn invisibly."""
        import io
        import zlib

        from smallapps_win.pdf import text_width

        rgb = img.convert("RGB")
        if jpeg:
            buf = io.BytesIO()
            rgb.save(buf, "JPEG", quality=90)
            data, filt = buf.getvalue(), b"/DCTDecode"
        else:
            data, filt = zlib.compress(rgb.tobytes(), 6), b"/FlateDecode"
        im = self._obj(b"<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace /DeviceRGB "
                       b"/BitsPerComponent 8 /Filter %s /Length %d >>\nstream\n" % (rgb.width, rgb.height, filt, len(data))
                       + data + b"\nendstream")
        ops = [b"q %.2f 0 0 %.2f 0 0 cm /Im0 Do Q" % (width_pt, height_pt)]
        for text, x, y, size, width in texts:
            try:
                raw = str(text).encode("cp1252")
            except UnicodeEncodeError:
                continue  # Urdu and other scripts stay in the picture only
            if not raw.strip() or size <= 0:
                continue
            natural = text_width(str(text), size)
            scale = max(10.0, min(500.0, 100 * width / natural)) if natural and width else 100.0
            safe = raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
            ops.append(b"BT 3 Tr /F1 %.2f Tf %.1f Tz 1 0 0 1 %.2f %.2f Tm (" % (size, scale, x, y) + safe + b") Tj ET")
        stream = b"\n".join(ops)
        content = self._obj(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
        page = self._obj(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.2f %.2f] /Resources << /XObject << /Im0 %d 0 R >> "
                         b"/Font << /F1 3 0 R >> >> /Contents %d 0 R >>" % (width_pt, height_pt, im, content))
        self.kids.append(page)

    def close(self) -> Path:
        kids = b" ".join(b"%d 0 R" % k for k in self.kids)
        self._obj(b"<< /Type /Pages /Kids [" + kids + b"] /Count %d >>" % len(self.kids), 2)
        self._obj(b"<< /Type /Catalog /Pages 2 0 R >>", 1)
        title = "".join(ch for ch in self.title if ord(ch) >= 32)
        info = self._obj(b"<< /Title <feff" + title.encode("utf-16-be").hex().encode() + b"> /Producer (smallApps) >>")
        xref = self.f.tell()
        size = max(self.offsets) + 1
        self.f.write(b"xref\n0 %d\n0000000000 65535 f \n" % size)
        for n in range(1, size):
            self.f.write(b"%010d 00000 n \n" % self.offsets[n])
        self.f.write(b"trailer\n<< /Size %d /Root 1 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (size, info, xref))
        self.f.close()
        try:
            self.tmp.replace(self.path)
        except OSError as e:
            self.tmp.unlink(missing_ok=True)
            fail(f"Cannot write {self.path}: {e.strerror or e}. Close it if it is open, or choose another folder.")
        return self.path

    def abort(self) -> None:
        try:
            self.f.close()
        finally:
            self.tmp.unlink(missing_ok=True)


# ---------- results ----------
ABSENT = {"a", "ab", "abs", "absent"}
MAX_SUBJECTS = 15
DEFAULT_SCALE = "A1 80, A 70, B 60, C 50, D 40, E 33"
NOT_SUBJECT = re.compile(r"\b(roll|reg(istration)?|id|sr|s\.?no|serial|no\.?|class|section|father|mother|guardian|"
                         r"admission|gr|cnic|b-?form|phone|mobile|contact|address|date|dob|birth|gender|remarks?|"
                         r"total|percentage|grade|result|position|rank)\b", re.IGNORECASE)


def pct(got: float, out_of: float) -> Decimal:
    """Percentage rounded half up to 2 decimals (51.666… -> 51.67), as it is printed and graded."""
    return (Decimal(repr(got)) * 100 / Decimal(repr(out_of))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def show(x: float) -> str:
    return f"{x:g}" if x == int(x) else f"{x:.2f}".rstrip("0")


def parse_scale(text: str) -> list[tuple[str, Decimal]]:
    """'A1 80, A 70, ...' -> [(grade, lowest %)] from the highest; below the last one is F."""
    out = []
    for part in [p.strip() for p in re.split(r"[,;\n]", text or "") if p.strip()]:
        m = re.fullmatch(r"(.{1,6}?)\s*[:=]?\s*(\d+(?:\.\d+)?)\s*%?", part)
        if not m:
            fail(f'"{part}" is not a grade and its lowest percentage. Use forms like A1 80, A 70, B 60.')
        g, low = m.group(1).strip(), Decimal(m.group(2))
        if not g or low > 100:
            fail(f'"{part}": the lowest percentage must be between 0 and 100.')
        out.append((g, low))
    if not out:
        fail("Enter the grade scale, e.g. " + DEFAULT_SCALE)
    lows = [low for _, low in out]
    if lows != sorted(lows, reverse=True) or len(set(lows)) != len(lows):
        fail("List the grades from the highest to the lowest percentage, each with a different percentage.")
    if len({g.lower() for g, _ in out}) != len(out) or "f" in {g.lower() for g, _ in out}:
        fail("Each grade name must be different (F is used for below the lowest grade).")
    return out


def grade(p: Decimal, scale) -> str:
    return next((g for g, low in scale if p >= low), "F")


def parse_totals(text: str, subjects: list[str]) -> dict[str, float]:
    """'100' for every subject, or '100, Urdu 75, Islamiat 50' to set some subjects apart."""
    default, per = None, {}
    for part in [p.strip() for p in re.split(r"[,;\n]", text or "") if p.strip()]:
        m = re.fullmatch(r"(?:(.+?)\s*[:=]?\s+|(.+?)\s*[:=]\s*)?(\S+)", part)
        name = ((m.group(1) or m.group(2) or "") if m else "").strip()
        val = number(m.group(3) if m else part, f"total marks{' for ' + name if name else ''}", positive=True, maximum=10000)
        if name:
            key = next((s for s in subjects if s.lower() == name.lower()), None)
            if key is None:
                fail(f'Total marks are given for "{name}", but there is no such subject. Subjects: {", ".join(subjects)}.')
            per[key] = val
        else:
            default = val
    missing = [s for s in subjects if s not in per]
    if missing and default is None:
        fail(f"Enter the total marks for {', '.join(missing)} (or one number for every subject).")
    return {s: per.get(s, default) for s in subjects}


def pick_columns(headers, name_col, info_text, subjects_text) -> tuple[int, list[int], list[int]]:
    ni = find_column(headers, name_col or "Name", "the student name")
    info = [find_column(headers, c.strip(), c.strip()) for c in re.split(r"[,;]", info_text or "") if c.strip()]
    if (subjects_text or "").strip():
        subs = [find_column(headers, c.strip(), c.strip()) for c in re.split(r"[,;]", subjects_text) if c.strip()]
    else:
        # columns that are plainly about the student, not a subject, are never taken as subjects by themselves
        subs = [i for i in range(len(headers)) if i != ni and i not in info and not NOT_SUBJECT.search(headers[i])]
    if not subs:
        fail("No subject columns found. The sheet needs a column of marks for each subject.")
    if len(subs) > MAX_SUBJECTS:
        fail(f"{len(subs)} subjects is more than fit on one report card ({MAX_SUBJECTS}). "
             "List the info columns (like Roll No, Father Name) under 'Other columns', or list the subjects.")
    if ni in subs or set(info) & set(subs):
        fail("A column cannot be both a subject and the name or an info column.")
    return ni, info, subs


def results(headers, rows, ni, info, subs, totals: dict, pass_pct: float, scale) -> list[dict]:
    """One result per student, in sheet order, with positions filled in."""
    names = [headers[i] for i in subs]
    out = []
    for rn, r in enumerate(rows, 2):
        name = r[ni].strip()
        if not name:
            if any(r[i].strip() for i in subs):
                fail(f"Row {rn} has marks but no name.")
            continue
        lines, got, out_of, failed = [], 0.0, 0.0, []
        for i, subj in zip(subs, names):
            cell, total = r[i].strip(), totals[subj]
            if cell.lower() in ABSENT:
                lines.append({"subject": subj, "total": total, "marks": None, "pct": Decimal(0), "grade": "F",
                              "status": "Absent"})
                failed.append(subj)
                out_of += total
                continue
            if not cell:
                fail(f"{subj} mark for {name} (row {rn}) is blank. Enter the mark, or A for absent.")
            m = number(cell, f"{subj} mark for {name} (row {rn})", minimum=0, maximum=total)
            p = pct(m, total)
            ok = p >= Decimal(repr(pass_pct))
            lines.append({"subject": subj, "total": total, "marks": m, "pct": p, "grade": grade(p, scale),
                          "status": "Pass" if ok else "Fail"})
            if not ok:
                failed.append(subj)
            got += m
            out_of += total
        p = pct(got, out_of)
        out.append({"name": name, "row": rn, "info": [(headers[i], r[i]) for i in info], "lines": lines,
                    "got": round(got, 2), "out_of": out_of, "pct": p, "grade": grade(p, scale),
                    "result": "Pass" if not failed else "Fail", "failed": failed})
    if not out:
        fail("The sheet has no students (no rows with a name).")
    order = sorted(out, key=lambda s: -s["got"])
    for k, s in enumerate(order):
        s["position"] = k + 1 if k == 0 or s["got"] != order[k - 1]["got"] else order[k - 1]["position"]
    return out


# ---------- the printed card ----------
DPI = 200
A4_MM = (210.0, 297.0)


def draw_card(s: dict, opts: dict, class_size: int):
    """(page image, text layer) for one student, A4 portrait."""
    from PIL import Image, ImageDraw

    W, H = round(A4_MM[0] / 25.4 * DPI), round(A4_MM[1] / 25.4 * DPI)
    k = 72 / DPI
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    color = opts["color"]
    layer = []
    M = round(W * 0.07)

    def put(t, x, y, size, bold=False, fill=(30, 30, 30), anchor="ls", width=None):
        t = str(t)
        if not t:
            return
        f = fit_font(d, t, width, int(size), bold) if width else font(int(size), bold)
        d.text((x, y), t, font=f, fill=fill, anchor=anchor)
        w = d.textlength(t, font=f)
        x0 = x - w / 2 if anchor[0] == "m" else (x - w if anchor[0] == "r" else x)
        layer.append((t, x0 * k, (H - y) * k, f.size * k, w * k))

    d.rectangle([0, 0, W, round(H * 0.012)], fill=color)
    y = round(H * 0.06)
    put(opts["school"], W / 2, y, H * 0.026, True, color, "ms", W - 2 * M)
    y += round(H * 0.035)
    put(opts["exam"], W / 2, y, H * 0.018, False, (60, 60, 60), "ms", W - 2 * M)
    y += round(H * 0.04)
    put("REPORT CARD", W / 2, y, H * 0.02, True, (30, 30, 30), "ms")
    y += round(H * 0.035)
    info = [("Name", s["name"])] + [(h, v) for h, v in s["info"] if v]
    col_w = (W - 2 * M) / 2
    for j, (h, v) in enumerate(info):
        x = M + (j % 2) * col_w
        yy = y + (j // 2) * round(H * 0.028)
        put(f"{h}:", x, yy, H * 0.015, True, (60, 60, 60))
        lw = d.textlength(f"{h}: ", font=font(int(H * 0.015), True))
        put(v, x + lw, yy, H * 0.015, False, (20, 20, 20), width=col_w - lw - 10)
    y += ((len(info) + 1) // 2) * round(H * 0.028) + round(H * 0.01)
    # marks table
    heads = ["Subject", "Total", "Obtained", "%", "Grade", "Status"]
    widths = [0.34, 0.12, 0.14, 0.14, 0.11, 0.15]
    xs = [M]
    for w in widths:
        xs.append(xs[-1] + w * (W - 2 * M))
    rh = round(H * 0.03)
    d.rectangle([M, y, W - M, y + rh], fill=color)
    for j, h in enumerate(heads):
        put(h, (xs[j] + xs[j + 1]) / 2, y + rh * 0.68, H * 0.014, True, (255, 255, 255), "ms")
    y += rh
    body = [[ln["subject"], show(ln["total"]), "Absent" if ln["marks"] is None else show(ln["marks"]),
             f"{ln['pct']:.2f}", ln["grade"], ln["status"]] for ln in s["lines"]]
    body.append(["Total", show(s["out_of"]), show(s["got"]), f"{s['pct']:.2f}", s["grade"], s["result"]])
    for n, row in enumerate(body):
        last = n == len(body) - 1
        if n % 2 or last:
            d.rectangle([M, y, W - M, y + rh], fill=(236, 240, 245) if not last else (220, 228, 238))
        for j, t in enumerate(row):
            bad = j == 5 and t in ("Fail", "Absent") or (j == 2 and t == "Absent")
            put(t, (xs[j] + xs[j + 1]) / 2 if j else xs[0] + 12, y + rh * 0.68, H * 0.014, last,
                (180, 0, 0) if bad else (25, 25, 25), "ms" if j else "ls", xs[j + 1] - xs[j] - 16)
        y += rh
    for x in xs:
        d.line([x, y - rh * len(body) - rh, x, y], fill=(170, 170, 170), width=1)
    d.rectangle([M, y - rh * len(body) - rh, W - M, y], outline=(120, 120, 120), width=2)
    y += round(H * 0.045)
    summary = [("Percentage", f"{s['pct']:.2f}%"), ("Grade", s["grade"]),
               ("Position", f"{ordinal(s['position'])} of {class_size}"), ("Result", s["result"])]
    for j, (h, v) in enumerate(summary):
        cx = M + (j + 0.5) * (W - 2 * M) / 4
        put(h, cx, y, H * 0.013, False, (90, 90, 90), "ms")
        put(v, cx, y + round(H * 0.03), H * 0.022, True, (180, 0, 0) if v == "Fail" else color, "ms")
    y += round(H * 0.06)
    if s["failed"]:
        put("Failed or absent in: " + ", ".join(s["failed"]), M, y, H * 0.014, False, (180, 0, 0), width=W - 2 * M)
        y += round(H * 0.03)
    put("Remarks:", M, y + round(H * 0.01), H * 0.014, True, (60, 60, 60))
    d.line([M + round(W * 0.12), y + round(H * 0.012), W - M, y + round(H * 0.012)], fill=(160, 160, 160), width=1)
    sy = H - round(H * 0.08)
    for j, label in enumerate(opts["signers"]):
        n = len(opts["signers"])
        cx = W * (j + 1) / (n + 1)
        d.line([cx - W * 0.11, sy - H * 0.025, cx + W * 0.11, sy - H * 0.025], fill=(90, 90, 90), width=2)
        put(label, cx, sy, H * 0.014, False, (50, 50, 50), "ms")
    return img, layer


def make_pdf(students: list[dict], opts: dict, out: Path) -> Path:
    pdf = PdfPages(out, opts["exam"] or "Report cards")
    try:
        for s in students:
            img, layer = draw_card(s, opts, len(students))
            pdf.add(img, A4_MM[0] * MM, A4_MM[1] * MM, layer)
        return pdf.close()
    except BaseException:
        pdf.abort()
        raise
