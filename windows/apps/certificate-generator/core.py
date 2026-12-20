"""Certificate Generator core: one certificate page per name, from a pasted list or an Excel/CSV sheet.

Pages are drawn with Pillow at 200 dpi (A4 landscape) and written into a PDF one page at a time,
with an invisible text layer so each name can be searched. Text can use {Column} placeholders
filled from the sheet, for example "for securing {Position} position in {Event}".
"""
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


# ---------- the certificate itself ----------
DPI = 200
PAGE_MM = (297.0, 210.0)  # A4 landscape
MAX_NAMES = 2000
MAX_NAME_LEN = 80
PLACEHOLDER = re.compile(r"\{([^{}]{1,60})\}")
NUMBERING = re.compile(r"^\s*\d{1,4}\s*[.)-]\s+")


def page_pixels(dpi: int = DPI) -> tuple[int, int]:
    return round(PAGE_MM[0] / 25.4 * dpi), round(PAGE_MM[1] / 25.4 * dpi)


def names_from_text(text: str) -> list[dict]:
    """One name per line; blank lines and list numbering ("1. ", "2) ") are dropped."""
    out = []
    for line in (text or "").splitlines():
        name = " ".join(NUMBERING.sub("", line).split())
        if name:
            out.append({"name": name})
    return out


def records_from_table(headers: list[str], rows: list[list[str]], name_col: str) -> list[dict]:
    i = find_column(headers, name_col or "Name", "the names")
    out = []
    for r in rows:
        if not r[i].strip():
            continue  # a row without a name (a total line, a gap) is not a person
        rec = {h.lower(): v for h, v in zip(headers, r)}
        rec["name"] = r[i].strip()
        out.append(rec)
    return out


def check_records(records: list[dict]) -> None:
    if not records:
        fail("No names found. Type one name per line, or choose a list with a Name column.")
    if len(records) > MAX_NAMES:
        fail(f"{len(records):,} names is more than {MAX_NAMES:,} in one go. Split the list.")
    for n, rec in enumerate(records, 1):
        if len(rec["name"]) > MAX_NAME_LEN:
            fail(f'Name {n} is longer than {MAX_NAME_LEN} characters: "{rec["name"][:40]}…". Is it really one name?')


def fill_in(template: str, rec: dict) -> str:
    """Replace {Column} placeholders (any case) with the person's values."""
    def sub(m: re.Match) -> str:
        key = " ".join(m.group(1).split()).lower()
        if key not in rec:
            cols = ", ".join("{" + k + "}" for k in rec if k) or "{name}"
            fail(f"The text uses {{{m.group(1)}}} but there is no such column. You can use: {cols}.")
        return rec[key]
    return PLACEHOLDER.sub(sub, template or "")


def safe_filename(name: str) -> str:
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", name)
    s = " ".join(s.split()).strip(". ")[:100]
    if not s or s.split(".")[0].upper() in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
                                             *(f"LPT{i}" for i in range(1, 10))}:
        s = f"certificate {s}".strip()
    return s


def body_lines(d, body: str, name_pos: float, has_slots: bool, who: str) -> list[str]:
    """The text under the name wrapped to the page, or a friendly error when it would run into the signatures."""
    W, H = page_pixels()
    lines = wrap(d, body, font(int(H * 0.036), serif=True), W * 0.72)
    lowest = 0.77 if has_slots else 0.90
    fits = int(round((lowest - name_pos / 100 - 0.11) / 0.05, 6)) + 1
    if len(lines) > fits:
        fail(f"For {who}, the text under the name needs {len(lines)} lines but only {fits} fit on the page. Shorten it.")
    return lines


def check_layout(records: list[dict], opts: dict) -> None:
    """Fill and measure every certificate's text before any file is written."""
    from PIL import Image, ImageDraw

    d = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    for rec in records:
        for key in ("org", "title", "above"):
            fill_in(opts[key], rec)
        has_slots = bool(fill_in(opts["date"], rec)) or bool(opts["signers"])
        body = fill_in(opts["body"], rec)
        if body:
            body_lines(d, body, opts["name_pos"], has_slots, rec["name"])


def draw_certificate(rec: dict, opts: dict, background=None):
    """(image, text-layer items) for one person. opts: org, title, above, body, date, signers, color, name_pos."""
    from PIL import Image, ImageDraw

    W, H = page_pixels()
    k = 72 / DPI  # points per pixel
    if background is not None:
        img = background.copy()
    else:
        img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    color = opts["color"]
    texts = []

    def line(text: str, y: float, size: float, bold=False, serif=True, fill=(40, 40, 40), max_w=0.80):
        if not text:
            return
        fnt = fit_font(d, text, W * max_w, int(H * size), bold, serif)
        d.text((W / 2, y), text, font=fnt, fill=fill, anchor="ms")
        w = d.textlength(text, font=fnt)
        texts.append((text, (W / 2 - w / 2) * k, (H - y) * k, fnt.size * k, w * k))
        return w

    if background is None:
        m1, m2 = round(H * 0.035), round(H * 0.055)
        d.rectangle([m1, m1, W - m1, H - m1], outline=color, width=max(4, H // 120))
        d.rectangle([m2, m2, W - m2, H - m2], outline=color, width=max(1, H // 500))
    ny = H * opts["name_pos"] / 100  # the other lines keep their distance from the name
    line(fill_in(opts["org"], rec), ny - H * 0.34, 0.045, bold=True, serif=False, fill=(60, 60, 60))
    line(fill_in(opts["title"], rec), ny - H * 0.23, 0.085, bold=True, fill=color)
    line(fill_in(opts["above"], rec), ny - H * 0.12, 0.036, fill=(70, 70, 70))
    w = line(rec["name"], ny, 0.095, bold=True, fill=(20, 20, 20), max_w=0.78)
    if w:
        half = max(w / 2 + H * 0.03, W * 0.2)
        d.line([W / 2 - half, ny + H * 0.025, W / 2 + half, ny + H * 0.025], fill=color, width=max(2, H // 400))
    body = fill_in(opts["body"], rec)
    date = fill_in(opts["date"], rec)
    signers = opts["signers"]
    slots = ([f"Date: {date}"] if date else []) + signers
    if body:
        for j, text in enumerate(body_lines(d, body, opts["name_pos"], bool(slots), rec["name"])):
            line(text, ny + H * (0.11 + 0.05 * j), 0.036, fill=(50, 50, 50), max_w=0.80)
    if slots:
        y = H * 0.85
        n = len(slots)
        for j, label in enumerate(slots):
            cx = W * (j + 1) / (n + 1)
            half = W * min(0.11, 0.4 / n)
            fnt = fit_font(d, label, half * 2, int(H * 0.03), serif=False)
            if j == 0 and date:
                d.text((cx, y), label, font=fnt, fill=(50, 50, 50), anchor="ms")
            else:
                d.line([cx - half, y - H * 0.045, cx + half, y - H * 0.045], fill=(90, 90, 90), width=max(1, H // 600))
                d.text((cx, y), label, font=fnt, fill=(50, 50, 50), anchor="ms")
            tw = d.textlength(label, font=fnt)
            texts.append((label, (cx - tw / 2) * k, (H - y) * k, fnt.size * k, tw * k))
    return img, texts


def load_background(path_text: str):
    """The user's own certificate design, scaled to fill A4 landscape without changing its shape."""
    from PIL import Image, ImageOps, UnidentifiedImageError

    p = Path((path_text or "").strip().strip('"'))
    if not p.is_file():
        fail(f"Background image not found: {p}")
    try:
        with Image.open(p) as im:
            im = ImageOps.exif_transpose(im)
            if im.mode in ("I;16", "I;16L", "I;16B", "I;16N", "I"):
                im = im.convert("I").point(lambda v: v * (255 / 65535)).convert("L")
            if im.mode in ("RGBA", "LA", "P"):
                rgba = im.convert("RGBA")
                bg = Image.new("RGB", rgba.size, "white")
                bg.paste(rgba, mask=rgba.getchannel("A"))
                im = bg
            im = im.convert("RGB")
            if im.height > im.width:
                fail(f"{p.name} is a portrait (upright) picture. Certificates are A4 landscape; use a wide picture.")
            # the design keeps its shape: one that is not A4-shaped gets white bands instead of being stretched
            return ImageOps.pad(im, page_pixels(), Image.Resampling.LANCZOS, color="white")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        fail(f"{p.name} is not a picture this app can read (use JPG or PNG).")


def make(records: list[dict], opts: dict, out: Path, separate: bool, background=None) -> list[list]:
    """Write the certificates. Returns table rows: number, name, where it was saved."""
    W, H = page_pixels()
    wpt, hpt = PAGE_MM[0] * MM, PAGE_MM[1] * MM
    rows = []
    if separate:
        out.mkdir(parents=True, exist_ok=True)
        for n, rec in enumerate(records, 1):
            img, texts = draw_certificate(rec, opts, background)
            dest = unique_path(out / (safe_filename(rec["name"]) + ".pdf"))
            pdf = PdfPages(dest, f"Certificate - {rec['name']}")
            try:
                pdf.add(img, wpt, hpt, texts, jpeg=background is not None)
                pdf.close()
            except BaseException:
                pdf.abort()
                raise
            rows.append([n, rec["name"], dest.name])
        return rows
    pdf = PdfPages(out, opts["title"] or "Certificates")
    try:
        for n, rec in enumerate(records, 1):
            img, texts = draw_certificate(rec, opts, background)
            pdf.add(img, wpt, hpt, texts, jpeg=background is not None)
            rows.append([n, rec["name"], f"page {n}"])
        pdf.close()
    except BaseException:
        pdf.abort()
        raise
    return rows
