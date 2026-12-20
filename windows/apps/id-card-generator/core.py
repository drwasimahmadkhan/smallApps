"""ID Card Generator core: staff or student ID cards from an Excel/CSV sheet and a folder of photos.

Cards are the standard bank-card size (ISO/IEC 7810 ID-1, 85.6 x 54 mm), drawn at 300 dpi and laid out
on A4 sheets with thin cutting outlines: 10 per page across (landscape cards) or 9 per page upright.
"""
from __future__ import annotations

import re
from pathlib import Path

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


# ---------- the cards ----------
DPI = 300
CARD_MM = (85.6, 54.0)
A4_MM = (210.0, 297.0)
ORIENTATIONS = ["Landscape (wide)", "Portrait (upright)"]
PHOTO_EXT = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
MAX_FIELDS = 5
PLACEHOLDER = re.compile(r"\{([^{}]{1,60})\}")


def px(mm: float) -> int:
    return round(mm / 25.4 * DPI)


def sheet_grid(orientation: str) -> tuple[tuple[float, float], list[tuple[float, float]]]:
    """Card size and the top-left corner of every card on an A4 page, in millimetres."""
    if orientation == ORIENTATIONS[0]:
        (w, h), cols, rows, gx, gy = CARD_MM, 2, 5, 5.0, 2.0
    else:
        (h, w), cols, rows, gx, gy = CARD_MM, 3, 3, 4.0, 4.0
    left = (A4_MM[0] - cols * w - (cols - 1) * gx) / 2
    top = (A4_MM[1] - rows * h - (rows - 1) * gy) / 2
    spots = [(left + c * (w + gx), top + r * (h + gy)) for r in range(rows) for c in range(cols)]
    return (w, h), spots


def fill_in(template: str, rec: dict) -> str:
    def sub(m: re.Match) -> str:
        key = " ".join(m.group(1).split()).lower()
        if key not in rec:
            fail(f"The footer uses {{{m.group(1)}}} but the sheet has no such column.")
        return rec[key]
    return PLACEHOLDER.sub(sub, template or "")


def build_records(headers, rows, name_col, id_col, fields_text, photo_col) -> tuple[list[dict], list[str], bool]:
    """(people, extra field names, has a photo column). Each person: name, id, fields [(label, value)], photo, row."""
    ni = find_column(headers, name_col or "Name", "the name")
    ii = find_column(headers, id_col, "the ID or roll number", required=False) if (id_col or "").strip() else None
    if (id_col or "").strip() and ii is None:
        fail(f'No column named "{id_col.strip()}" in the sheet. Columns found: {", ".join(headers)}.')
    wanted = [f.strip() for f in re.split(r"[,;]", fields_text or "") if f.strip()]
    if len(wanted) > MAX_FIELDS:
        fail(f"Choose at most {MAX_FIELDS} other columns to print; a card has room for that many lines.")
    fidx = [find_column(headers, f, f) for f in wanted]
    pi = find_column(headers, photo_col, "photos", required=False) if (photo_col or "").strip() else None
    people = []
    for n, r in enumerate(rows, 2):
        if not r[ni].strip():
            continue
        rec = {h.lower(): v for h, v in zip(headers, r)}
        people.append({"name": r[ni].strip(), "id": r[ii].strip() if ii is not None else "",
                       "fields": [(headers[i], r[i]) for i in fidx], "photo": r[pi].strip() if pi is not None else "",
                       "row": n, "rec": rec})
    if not people:
        fail("The sheet has no rows with a name.")
    return people, [headers[i] for i in fidx], pi is not None


def photo_index(folder_text: str) -> dict[str, Path]:
    """Photos in the folder by lower-case file name and by name without extension."""
    f = (folder_text or "").strip().strip('"')
    if not f:
        return {}
    d = Path(f)
    if not d.is_dir():
        fail(f"Photo folder not found: {d}")
    idx: dict[str, Path] = {}
    for p in sorted(d.iterdir(), key=lambda p: p.name.lower()):
        if p.is_file() and p.suffix.lower() in PHOTO_EXT:
            idx.setdefault(p.name.lower(), p)
            idx.setdefault(p.stem.lower(), p)
    return idx


def find_photo(person: dict, idx: dict[str, Path], has_photo_col: bool) -> Path | None:
    """By the Photo column (file name with or without extension), else by the ID (e.g. 1023.jpg)."""
    key = person["photo"] if has_photo_col else person["id"]
    if not key:
        return None
    k = key.replace("\\", "/").rsplit("/", 1)[-1].strip().lower()
    return idx.get(k) or idx.get(Path(k).stem.lower() if Path(k).suffix.lower() in PHOTO_EXT else k)


def open_photo(path: Path):
    from PIL import Image, ImageOps, UnidentifiedImageError

    try:
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im)
            if im.mode in ("I;16", "I;16L", "I;16B", "I;16N", "I"):
                im = im.convert("I").point(lambda v: v * (255 / 65535)).convert("L")
            if im.mode in ("RGBA", "LA", "P"):
                rgba = im.convert("RGBA")
                bg = Image.new("RGB", rgba.size, "white")
                bg.paste(rgba, mask=rgba.getchannel("A"))
                im = bg
            return im.convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        return None


def shorten(d, text: str, fnt, width: float) -> tuple[str, bool]:
    if d.textlength(text, font=fnt) <= width:
        return text, False
    while text and d.textlength(text + "…", font=fnt) > width:
        text = text[:-1]
    return text.rstrip() + "…", True


def draw_card(person: dict, opts: dict, photo) -> tuple[object, list, bool]:
    """(card image, text items in card pixels (text, x, baseline y, size, width), any text shortened)."""
    from PIL import Image, ImageDraw, ImageOps

    landscape = opts["orientation"] == ORIENTATIONS[0]
    W, H = (px(CARD_MM[0]), px(CARD_MM[1])) if landscape else (px(CARD_MM[1]), px(CARD_MM[0]))
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    color = opts["color"]
    items, cut = [], False
    short = min(W, H)

    def text(t, x, y, size, bold=False, fill=(30, 30, 30), width=0.0, anchor="ls", least=0.6):
        nonlocal cut
        if not t:
            return
        fnt = fit_font(d, t, width, size, bold, smallest=max(10, int(size * least)))
        t, was_cut = shorten(d, t, fnt, width)
        cut = cut or was_cut
        d.text((x, y), t, font=fnt, fill=fill, anchor=anchor)
        w = d.textlength(t, font=fnt)
        items.append((t, x - (w / 2 if anchor == "ms" else 0), y, fnt.size, w))

    band = round(H * (0.22 if landscape else 0.15))
    d.rectangle([0, 0, W, band], fill=color)
    text(opts["org"], W / 2, band * 0.52, int(short * 0.085), True, (255, 255, 255), W * 0.92, "ms", least=0.4)
    text(opts["title"], W / 2, band * 0.86, int(short * 0.05), False, (255, 255, 255), W * 0.92, "ms")
    foot = round(H * (0.10 if landscape else 0.07))
    footer = fill_in(opts["footer"], person["rec"])
    if footer:
        d.rectangle([0, H - foot, W, H], fill=color)
        text(footer, W / 2, H - foot * 0.3, int(foot * 0.55), False, (255, 255, 255), W * 0.92, "ms")
    # passport-style photo box, 4:5
    if landscape:
        bw = round(W * 0.27)
        bx, by = round(W * 0.04), band + round(H * 0.06)
    else:
        bw = round(W * 0.42)
        bx, by = (W - bw) // 2, band + round(H * 0.04)
    bh = round(bw * 1.25)
    if photo is not None:
        img.paste(ImageOps.fit(photo, (bw, bh), Image.Resampling.LANCZOS, centering=(0.5, 0.4)), (bx, by))
    else:
        d.rectangle([bx, by, bx + bw, by + bh], fill=(225, 225, 225))
        initials = "".join(w[0] for w in person["name"].split()[:2]).upper()
        d.text((bx + bw / 2, by + bh / 2), initials, font=font(int(bw * 0.35), True), fill=(140, 140, 140), anchor="mm")
    d.rectangle([bx, by, bx + bw, by + bh], outline=(160, 160, 160), width=2)
    lines = [(person["name"], int(short * 0.085), True, (20, 20, 20))]
    if person["id"]:
        lines.append((f"{opts['id_label']}: {person['id']}" if opts["id_label"] else person["id"], int(short * 0.065), True, color))
    lines += [(f"{k}: {v}", int(short * 0.058), False, (50, 50, 50)) for k, v in person["fields"] if v]
    if landscape:
        x0, y, width, anchor = bx + bw + round(W * 0.04), by + int(short * 0.085), W - (bx + bw + round(W * 0.04)) - round(W * 0.03), "ls"
    else:
        x0, y, width, anchor = W / 2, by + bh + int(short * 0.12), W * 0.9, "ms"
    room = (H - foot - round(H * 0.03)) - (y - lines[0][1])  # from the top of the first line to above the footer
    need = lines[0][1] + sum(size * 1.45 for _, size, _, _ in lines[:-1]) + lines[-1][1] * 0.3  # 0.3: letters below the line
    scale = min(1.0, room / need)  # many lines: make them all a little smaller rather than run into the footer
    y = y - lines[0][1] * (1 - scale)
    for t, size, bold, fill in lines:
        text(t, x0, y, int(size * scale), bold, fill, width, anchor)
        y += size * scale * 1.45
    d.rectangle([0, 0, W - 1, H - 1], outline=(150, 150, 150), width=1)  # cutting outline
    return img, items, cut


def make(people: list[dict], opts: dict, photos: dict[str, Path], has_photo_col: bool, out: Path) -> list[list]:
    """Write the A4 sheets. Returns table rows: #, name, ID, photo status, page."""
    from PIL import Image

    (cw, ch), spots = sheet_grid(opts["orientation"])
    PW, PH = px(A4_MM[0]), px(A4_MM[1])
    k = 72 / DPI
    rows = []
    pdf = PdfPages(out, opts["title"] or "ID cards")
    try:
        for start in range(0, len(people), len(spots)):
            page = Image.new("RGB", (PW, PH), "white")
            layer = []
            for (x_mm, y_mm), person in zip(spots, people[start:start + len(spots)]):
                path = find_photo(person, photos, has_photo_col) if photos else None
                photo = open_photo(path) if path else None
                card, items, cut = draw_card(person, opts, photo)
                ox, oy = px(x_mm), px(y_mm)
                page.paste(card, (ox, oy))
                layer += [(t, (ox + x) * k, (PH - oy - y) * k, s * k, w * k) for t, x, y, s, w in items]
                status = "photo" if photo else ("photo unreadable" if path else ("no photo found" if photos else "no photo folder"))
                if cut:
                    status += "; text shortened to fit"
                rows.append([len(rows) + 1, person["name"], person["id"], status, start // len(spots) + 1])
            pdf.add(page, A4_MM[0] * MM, A4_MM[1] * MM, layer, jpeg=True)
        pdf.close()
    except BaseException:
        pdf.abort()
        raise
    return rows
