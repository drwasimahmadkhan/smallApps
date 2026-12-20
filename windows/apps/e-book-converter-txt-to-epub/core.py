"""E-book Converter (TXT to EPUB) core: a valid EPUB 3 book (with an EPUB 2 table of contents for
older readers) from plain text files.

- Chapters: headings on their own line after a blank line ("Chapter 1", "CHAPTER ONE", "Part II",
  "Prologue", "# Heading", Urdu "باب"), or one chapter per file, or none.
- Paragraphs: text wrapped at a fixed width (as Project Gutenberg books are) is joined back into
  paragraphs separated by blank lines; text without blank lines gets a paragraph per line.
- Urdu and Arabic books are marked right-to-left, so readers turn pages the right way.
"""
from __future__ import annotations

import hashlib
import re
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

from smallapps_win.spec import fail

LANGUAGES = {"English": ("en", False), "Urdu (right to left)": ("ur", True), "Arabic (right to left)": ("ar", True),
             "Hindi": ("hi", False), "Other (left to right)": ("und", False)}
CHAPTERS = ["Find chapter headings (Chapter 1, # Heading)", "Each file is a chapter", "No chapters (one section)"]
PARAGRAPHS = ["Auto", "A blank line between paragraphs", "Every line is a paragraph"]
MAX_BYTES = 50 * 1024 * 1024
SPLIT_AT = 200_000  # characters: a book with no headings is cut into parts of about this size
NUM_WORDS = ("one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|"
             "seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred")
MD_HEADING = re.compile(r"^#{1,3}\s+(\S.{0,78})$")
# "Chapter 1", "CHAPTER XII. The Storm", "Part Two: Home", "Book III", "Prologue", "Epilogue: Later", "باب 3".
# A number (digits, Roman numerals or a number word) must follow, so "Part of me wanted..." is not a heading.
WORD_HEADING = re.compile(
    rf"^(?:(?:chapter|chap\.|part|book)\s+(?:\d+|[ivxlcdm]+|(?:{NUM_WORDS})(?:-(?:{NUM_WORDS}))?)\b(?:\s*[:.\-—–]?\s*.{{0,60}})"
    r"|(?:prologue|epilogue|preface|introduction|foreword|afterword|appendix(?:\s+[a-z0-9]+)?)(?:\s*[:.\-—–]\s*.{0,60})?"
    r"|(?:باب|فصل|حصہ)\s+.{1,60})$", re.IGNORECASE)
WORDY = re.compile(r"[^\W_]")  # a word has a letter or digit, so a lone "&" or "—" is not counted
BAD_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")


def read_text(path: Path, rtl: bool) -> tuple[str, str]:
    """(text, encoding). Unicode with or without a byte-order mark; otherwise the old Windows code page
    (Arabic-script 1256 for Urdu/Arabic books, Western 1252 for others)."""
    try:
        size = path.stat().st_size
        if size > MAX_BYTES:
            fail(f"{path.name} is larger than {MAX_BYTES // (1024 * 1024)} MB.")
        raw = path.read_bytes()
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    if raw.startswith(b"\xef\xbb\xbf"):
        text, enc = raw[3:].decode("utf-8", errors="replace"), "UTF-8"
    elif raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        text, enc = raw.decode("utf-16", errors="replace"), "UTF-16"
    else:
        if b"\x00" in raw[:8192]:  # a program file, a picture, or UTF-16 saved without its marker
            fail(f"{path.name} is not a text file this app can read. Save it as plain text (UTF-8) first.")
        try:
            text, enc = raw.decode("utf-8"), "UTF-8"
        except UnicodeDecodeError:
            enc = "cp1256" if rtl else "cp1252"
            text = raw.decode(enc, errors="replace")
            enc = "Windows-1256 (Arabic script)" if rtl else "Windows-1252"
    text = BAD_XML.sub("", text.replace("\r\n", "\n").replace("\r", "\n"))
    return text, enc


def heading(line: str, after_blank: bool) -> str:
    """The chapter title if the line is a heading: a '# Markdown' heading anywhere, or a chapter word
    with a number on its own line after a blank line."""
    m = MD_HEADING.match(line)
    if m:
        return m.group(1).strip(" #")
    if after_blank and len(line) <= 80 and WORD_HEADING.match(line):
        return line
    return ""


def split_chapters(text: str, fallback: str) -> list[tuple[str, str]]:
    """[(title, body)] at heading lines that stand after a blank line (or at the start)."""
    lines = text.split("\n")
    out, title, body, prev_blank = [], None, [], True
    for line in lines:
        s = line.strip()
        head = heading(s, prev_blank)
        if head:
            if title is not None or "".join(body).strip():
                out.append((title or fallback, "\n".join(body)))
            title, body = head, []
        else:
            body.append(line)
        prev_blank = not s
    if title is not None or "".join(body).strip():
        out.append((title or fallback, "\n".join(body)))
    return out


def split_size(title: str, body: str) -> list[tuple[str, str]]:
    """A long section with no headings cut into parts at paragraph breaks, so readers open it quickly."""
    if len(body) <= SPLIT_AT:
        return [(title, body)]
    parts, cur, size = [], [], 0
    for block in re.split(r"(\n\s*\n)", body):
        cur.append(block)
        size += len(block)
        if size >= SPLIT_AT:
            parts.append("".join(cur))
            cur, size = [], 0
    if "".join(cur).strip():
        parts.append("".join(cur))
    return [(f"{title} — part {i}", p) for i, p in enumerate(parts, 1)]


def detect_mode(bodies: list[str]) -> str:
    """Blank-line paragraphs when the text has blank lines between groups of lines (wrapped text);
    a paragraph per line when it has (almost) no blank lines. Decided once for the whole book."""
    filled = blanks = 0
    for body in bodies:
        lines = body.strip("\n").split("\n")
        filled += sum(1 for ln in lines if ln.strip())
        blanks += sum(1 for i in range(1, len(lines)) if not lines[i].strip() and lines[i - 1].strip())
    return PARAGRAPHS[1] if blanks and filled / blanks >= 1.5 else PARAGRAPHS[2]


def paragraphs(body: str, mode: str) -> list[str]:
    lines = body.strip("\n").split("\n")
    if mode == PARAGRAPHS[0]:
        mode = detect_mode([body])
    if mode == PARAGRAPHS[2]:
        return [" ".join(ln.split()) for ln in lines if ln.strip()]
    return [" ".join(b.split()) for b in re.split(r"\n\s*\n", body) if b.strip()]


def file_chapter(name: str, text: str) -> tuple[str, str]:
    """A whole file as one chapter, titled by its first line when that is a heading, else by the file name."""
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if line.strip():
            head = heading(line.strip(), True)
            if head:
                return head, "\n".join(lines[i + 1:])
            break
    return name, text


def build_chapters(files: list[tuple[str, str]], mode: str, title: str) -> list[tuple[str, str]]:
    """files: [(file title, text)] -> [(chapter title, text)]."""
    if mode == CHAPTERS[1]:
        return [file_chapter(name, text) for name, text in files]
    text = "\n\n".join(t for _, t in files)
    if mode == CHAPTERS[0]:
        found = split_chapters(text, title)
        if found:
            return [part for t, b in found for part in split_size(t, b)]
    return split_size(title, text)


def cover_page(title: str, src: str, lang: str) -> str:
    return ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
            f'<html xmlns="http://www.w3.org/1999/xhtml" lang="{lang}" xml:lang="{lang}">\n<head><meta charset="utf-8"/>'
            f'<title>{escape(title)}</title><link rel="stylesheet" type="text/css" href="style.css"/></head>\n'
            f'<body class="cover"><img src="{src}" alt="{escape(title)}"/></body>\n</html>\n')


def xhtml(title: str, paras: list[str], lang: str, rtl: bool) -> str:
    d = ' dir="rtl"' if rtl else ""
    body = f"<h2>{escape(title)}</h2>\n" + "\n".join(f"<p>{escape(p)}</p>" for p in paras)
    return ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
            f'<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="{lang}" '
            f'xml:lang="{lang}"{d}>\n<head><meta charset="utf-8"/><title>{escape(title)}</title>'
            '<link rel="stylesheet" type="text/css" href="style.css"/></head>\n'
            f"<body{d}>\n{body}\n</body>\n</html>\n")


CSS = ("body { margin: 0 5%; line-height: 1.5; }\nh2 { text-align: center; margin: 2em 0 1em; page-break-before: always; }\n"
       "p { margin: 0; text-indent: 1.5em; text-align: justify; }\nh2 + p { text-indent: 0; }\n"
       ".cover { text-align: center; margin: 0; padding: 0; }\n.cover img { max-width: 100%; max-height: 100%; }\n")


def write_epub(out: Path, title: str, author: str, lang_name: str, chapters: list[tuple[str, str]], para_mode: str,
               cover: Path | None = None, now: datetime | None = None) -> list[list]:
    """Write the book; returns table rows: #, chapter title, paragraphs, words."""
    lang, rtl = LANGUAGES[lang_name]
    now = now or datetime.now(timezone.utc)
    digest = hashlib.sha1("\n".join(b for _, b in chapters).encode("utf-8")).hexdigest()
    book_id = f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, f'smallapps-epub:{title}|{author}|{digest}')}"
    rows, files = [], []
    if para_mode == PARAGRAPHS[0]:
        para_mode = detect_mode([b for _, b in chapters])
    for i, (ch_title, body) in enumerate(chapters, 1):
        paras = paragraphs(body, para_mode)
        if not paras and not ch_title:
            continue
        name = f"ch{i:03d}.xhtml"
        files.append((name, ch_title, xhtml(ch_title, paras, lang, rtl)))
        rows.append([i, ch_title, len(paras), sum(1 for p in paras for w in p.split() if WORDY.search(w))])
    if not rows or not sum(r[2] for r in rows):
        fail("The text is empty, so there is nothing to put in the book.")
    manifest = ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
                '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
                '<item id="css" href="style.css" media-type="text/css"/>']
    spine = []
    cover_data = None
    if cover is not None:
        cover_data, cover_ext = cover_image(cover)
        media = "image/jpeg" if cover_ext == ".jpg" else "image/png"
        manifest += [f'<item id="cover-image" href="cover{cover_ext}" media-type="{media}" properties="cover-image"/>',
                     '<item id="cover" href="cover.xhtml" media-type="application/xhtml+xml"/>']
        spine.append('<itemref idref="cover" linear="yes"/>')
    for n, (name, _, _) in enumerate(files, 1):
        manifest.append(f'<item id="c{n}" href="{name}" media-type="application/xhtml+xml"/>')
        spine.append(f'<itemref idref="c{n}"/>')
    ppd = ' page-progression-direction="rtl"' if rtl else ""
    meta_cover = '<meta name="cover" content="cover-image"/>' if cover is not None else ""
    opf = ('<?xml version="1.0" encoding="utf-8"?>\n<package xmlns="http://www.idpf.org/2007/opf" version="3.0" '
           f'unique-identifier="bookid" xml:lang="{lang}">\n<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
           f'<dc:identifier id="bookid">{book_id}</dc:identifier>\n<dc:title>{escape(title)}</dc:title>\n'
           f'<dc:language>{lang}</dc:language>\n' + (f"<dc:creator>{escape(author)}</dc:creator>\n" if author else "")
           + f'<meta property="dcterms:modified">{now.strftime("%Y-%m-%dT%H:%M:%SZ")}</meta>\n{meta_cover}\n</metadata>\n'
           f'<manifest>\n{chr(10).join(manifest)}\n</manifest>\n<spine toc="ncx"{ppd}>\n{chr(10).join(spine)}\n</spine>\n</package>\n')
    nav_items = "\n".join(f'<li><a href="{n}">{escape(t)}</a></li>' for n, t, _ in files)
    d = ' dir="rtl"' if rtl else ""
    nav = ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n<html xmlns="http://www.w3.org/1999/xhtml" '
           f'xmlns:epub="http://www.idpf.org/2007/ops" lang="{lang}" xml:lang="{lang}"{d}>\n<head><meta charset="utf-8"/>'
           f'<title>Contents</title></head>\n<body{d}>\n<nav epub:type="toc" id="toc"><h1>Contents</h1>\n<ol>\n{nav_items}\n'
           "</ol>\n</nav>\n</body>\n</html>\n")
    points = "\n".join(f'<navPoint id="p{i}" playOrder="{i}"><navLabel><text>{escape(t)}</text></navLabel>'
                       f'<content src="{n}"/></navPoint>' for i, (n, t, _) in enumerate(files, 1))
    ncx = ('<?xml version="1.0" encoding="utf-8"?>\n<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">\n'
           f'<head><meta name="dtb:uid" content="{book_id}"/><meta name="dtb:depth" content="1"/>'
           '<meta name="dtb:totalPageCount" content="0"/><meta name="dtb:maxPageNumber" content="0"/></head>\n'
           f"<docTitle><text>{escape(title)}</text></docTitle>\n<navMap>\n{points}\n</navMap>\n</ncx>\n")
    container = ('<?xml version="1.0" encoding="utf-8"?>\n<container version="1.0" '
                 'xmlns="urn:oasis:names:tc:opendocument:xmlns:container">\n<rootfiles>\n'
                 '<rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>\n'
                 "</rootfiles>\n</container>\n")
    tmp = out.with_name(out.name + ".part")
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(zipfile.ZipInfo("mimetype", (1980, 1, 1, 0, 0, 0)), "application/epub+zip",
                       compress_type=zipfile.ZIP_STORED)  # must be first and uncompressed
            z.writestr("META-INF/container.xml", container)
            z.writestr("OEBPS/content.opf", opf)
            z.writestr("OEBPS/nav.xhtml", nav)
            z.writestr("OEBPS/toc.ncx", ncx)
            z.writestr("OEBPS/style.css", CSS)
            if cover_data is not None:
                z.writestr(f"OEBPS/cover{cover_ext}", cover_data)
                z.writestr("OEBPS/cover.xhtml", cover_page(title, f"cover{cover_ext}", lang))
            for name, _, page in files:
                z.writestr(f"OEBPS/{name}", page)
        tmp.replace(out)
    except OSError as e:
        tmp.unlink(missing_ok=True)
        fail(f"Could not save {out.name}: {e.strerror or e}")
    return rows


def cover_image(path: Path) -> tuple[bytes, str]:
    """JPG or PNG bytes for the cover; other pictures are converted to JPG, huge ones made smaller."""
    import io

    from PIL import Image, ImageOps, UnidentifiedImageError

    try:
        with Image.open(path) as im:
            fmt = im.format
            im = ImageOps.exif_transpose(im)
            if fmt in ("JPEG", "PNG") and max(im.size) <= 2400 and path.stat().st_size < 5 * 1024 * 1024 \
                    and not (fmt == "JPEG" and im.getexif().get(0x0112, 1) != 1):
                return path.read_bytes(), ".jpg" if fmt == "JPEG" else ".png"
            if im.mode in ("I;16", "I;16L", "I;16B", "I;16N", "I"):
                im = im.convert("I").point(lambda v: v * (255 / 65535)).convert("L")
            if im.mode in ("RGBA", "LA", "P"):
                rgba = im.convert("RGBA")
                bg = Image.new("RGB", rgba.size, "white")
                bg.paste(rgba, mask=rgba.getchannel("A"))
                im = bg
            im = im.convert("RGB")
            im.thumbnail((1600, 2400), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=88)
            return buf.getvalue(), ".jpg"
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        fail(f"{path.name} is not a picture this app can use as a cover (use JPG or PNG).")
