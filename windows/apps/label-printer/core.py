"""Label Printer core: address labels on standard sticker sheets, from typed addresses or an Excel/CSV list.

Each sheet layout is a grid of labels centred on the page (as Avery-style sheets are). Pages are drawn
at 300 dpi and saved as a PDF to print at 100% (actual size). A test print on plain paper held against
a label sheet shows whether the layout matches before using stickers.
"""
from __future__ import annotations

import re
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


# ---------- sheets and labels ----------
DPI = 300
A4, LETTER = (210.0, 297.0), (215.9, 279.4)
# name: (page, columns, rows, label width, label height, gap across, gap down), all in mm
SHEETS = {
    "A4, 21 labels (3 × 7, 63.5 × 38.1 mm, like Avery L7160)": (A4, 3, 7, 63.5, 38.1, 2.54, 0.0),
    "A4, 14 labels (2 × 7, 99.1 × 38.1 mm, like Avery L7163)": (A4, 2, 7, 99.1, 38.1, 2.5, 0.0),
    "A4, 24 labels (3 × 8, 63.5 × 33.9 mm, like Avery L7159)": (A4, 3, 8, 63.5, 33.9, 2.54, 0.0),
    "A4, 8 labels (2 × 4, 99.1 × 67.7 mm, like Avery L7165)": (A4, 2, 4, 99.1, 67.7, 2.5, 0.0),
    "A4, 65 labels (5 × 13, 38.1 × 21.2 mm, like Avery L7651)": (A4, 5, 13, 38.1, 21.2, 2.5, 0.0),
    "US Letter, 30 labels (3 × 10, 1 × 2⅝ in, like Avery 5160)": (LETTER, 3, 10, 66.675, 25.4, 3.175, 0.0),
    "Custom (A4, sizes below)": None,
}
MAX_LABELS = 10000
MAX_LINES = 8


def parse_custom(text: str) -> tuple:
    """'3, 7, 63.5, 38.1, 2.54, 0' = columns, rows, width, height, gap across, gap down (mm) on A4."""
    parts = [p for p in re.split(r"[,;\s]+", (text or "").strip()) if p]
    if len(parts) != 6:
        fail("For a custom sheet enter 6 numbers: columns, rows, label width, label height, gap across, gap down "
             "(mm), e.g. 3, 7, 63.5, 38.1, 2.54, 0")
    cols = number(parts[0], "Custom columns", integer=True, minimum=1, maximum=10)
    rows = number(parts[1], "Custom rows", integer=True, minimum=1, maximum=40)
    w = number(parts[2], "Custom label width", minimum=10, maximum=A4[0])
    h = number(parts[3], "Custom label height", minimum=8, maximum=A4[1])
    gx = number(parts[4], "Custom gap across", minimum=0, maximum=50)
    gy = number(parts[5], "Custom gap down", minimum=0, maximum=50)
    if cols * w + (cols - 1) * gx > A4[0] or rows * h + (rows - 1) * gy > A4[1]:
        fail(f"{cols} × {rows} labels of {w:g} × {h:g} mm do not fit on an A4 page (210 × 297 mm).")
    return (A4, cols, rows, w, h, gx, gy)


def positions(sheet: tuple) -> list[tuple[float, float]]:
    """Top-left corner of every label in mm, row by row, with the grid centred on the page."""
    (pw, ph), cols, rows, w, h, gx, gy = sheet
    left = (pw - cols * w - (cols - 1) * gx) / 2
    top = (ph - rows * h - (rows - 1) * gy) / 2
    return [(left + c * (w + gx), top + r * (h + gy)) for r in range(rows) for c in range(cols)]


def addresses_from_text(text: str) -> list[list[str]]:
    """Addresses separated by one or more blank lines; each line of an address is a line on the label."""
    out, cur = [], []
    for line in (text or "").splitlines() + [""]:
        clean = " ".join(line.split())
        if clean:
            cur.append(clean)
        elif cur:
            out.append(cur)
            cur = []
    return out


def addresses_from_table(headers: list[str], rows: list[list[str]], columns: str) -> list[list[str]]:
    """Each chosen column is a line; 'City + Postcode' puts two columns on one line. Blank cells are left out."""
    spec = [p.strip() for p in re.split(r"[,;\n]", columns or "") if p.strip()]
    if not spec:
        plan = [[i] for i in range(len(headers))]
    else:
        plan = [[find_column(headers, part.strip(), part.strip()) for part in item.split("+") if part.strip()] for item in spec]
    out = []
    for r in rows:
        lines = [" ".join(r[i] for i in group if r[i]) for group in plan]
        lines = [x for x in lines if x]
        if lines:
            out.append(lines)
    return out


def check_addresses(addresses: list[list[str]]) -> None:
    if not addresses:
        fail("No addresses found. Type addresses with a blank line between them, or choose a list file.")
    for n, a in enumerate(addresses, 1):
        if len(a) > MAX_LINES:
            fail(f'Address {n} ("{a[0][:30]}") has {len(a)} lines; a label holds at most {MAX_LINES}. '
                 "Check that addresses are separated by a blank line.")


def px(mm: float) -> int:
    return round(mm / 25.4 * DPI)


def layout_text(d, lines: list[str], box_w: float, box_h: float, size_pt: float, first_bold: bool):
    """Fit an address in a label box: long lines are wrapped first, then the text is made smaller if
    it still does not fit, down to 5 pt; anything still too wide is cut with "…".
    Returns ([(text, font)], px size, line height, shortened?)."""
    size = size_pt / 72 * DPI
    smallest = 5 / 72 * DPI  # 5 pt is about the smallest that prints readably
    while True:
        out = []
        for i, line in enumerate(lines):
            f = font(int(size), first_bold and i == 0)
            out += [(t, f) for t in wrap(d, line, f, box_w)]
        lh = size * 1.2
        wide = max(d.textlength(t, font=f) for t, f in out)
        if (wide <= box_w and lh * len(out) <= box_h) or size <= smallest:
            break
        size = max(smallest, size * 0.93)
    cut = False
    if lh * len(out) > box_h:  # even at 5 pt: keep the lines that fit, as the original lines unwrapped
        out = [(t, font(int(size), first_bold and i == 0)) for i, t in enumerate(lines)][:max(1, int(box_h // lh))]
        cut = True
    for i, (t, f) in enumerate(out):
        if d.textlength(t, font=f) > box_w:
            while t and d.textlength(t + "…", font=f) > box_w:
                t = t[:-1]
            out[i] = (t + "…", f)
            cut = True
    return out, int(size), lh, cut


def make(addresses: list[list[str]], sheet: tuple, out: Path, start: int, copies: int, size_pt: float,
         first_bold: bool, outlines: bool) -> tuple[list[list], int]:
    """Write the PDF. Returns (table rows: #, first line, page, row, column, note; number of pages)."""
    from PIL import Image, ImageDraw

    (pw, ph), cols, nrows, w, h, gx, gy = sheet
    spots = positions(sheet)
    PW, PH = px(pw), px(ph)
    k = 72 / DPI
    pad = min(3.0, min(w, h) * 0.08)
    queue = [a for a in addresses for _ in range(copies)]
    if start - 1 + len(queue) > MAX_LABELS:
        fail(f"That is more than {MAX_LABELS:,} labels. Print the list in parts.")
    table, pages = [], 0
    pdf = PdfPages(out, "Labels")
    try:
        slot, i = start - 1, 0
        while i < len(queue):
            page = Image.new("RGB", (PW, PH), "white")
            d = ImageDraw.Draw(page)
            layer = []
            if outlines:
                for x, y in spots:
                    d.rounded_rectangle([px(x), px(y), px(x + w), px(y + h)], radius=px(1.5), outline=(170, 170, 170), width=2)
            while slot < len(spots) and i < len(queue):
                x, y = spots[slot]
                bw, bh = px(w - 2 * pad), px(h - 2 * pad)
                placed, size, lh, cut = layout_text(d, list(queue[i]), bw, bh, size_pt, first_bold)
                top = px(y) + (px(h) - lh * len(placed)) / 2
                for j, (t, f) in enumerate(placed):
                    base = top + lh * j + size * 0.95
                    d.text((px(x + pad), base), t, font=f, fill=(0, 0, 0), anchor="ls")
                    layer.append((t, px(x + pad) * k, (PH - base) * k, size * k, d.textlength(t, font=f) * k))
                note = "shortened to fit" if cut else ("smaller text" if size < int(size_pt / 72 * DPI) else "")
                table.append([len(table) + 1, queue[i][0], pages + 1, slot // cols + 1, slot % cols + 1, note])
                slot += 1
                i += 1
            pdf.add(page, pw * MM, ph * MM, layer)
            pages += 1
            slot = 0
        pdf.close()
    except BaseException:
        pdf.abort()
        raise
    return table, pages
