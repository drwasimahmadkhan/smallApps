"""Question Paper Generator core: papers drawn at random from a teacher's question bank, as PDF or Word.

The question bank is a text or CSV file (it can be kept in Excel), one question per line:
    Chapter | Type | Marks | Question | option | option | ...
Type is the teacher's own label (MCQ, Short, Long, Fill in the blank...). An MCQ needs 2 to 6 options;
mark the right one with a * in front (*Lahore). If none is marked, the first option is taken as right.

The paper's plan has one line per section:
    Section heading | Type | Marks each | How many | Chapters (optional)
How many is a number (8) or "5 of 8" for "attempt any 5 of these 8". Each section takes questions of that
type and mark value, spread over the chapters in turn (so one chapter does not crowd the paper), never
repeating a question within a paper. MCQ options are shuffled and an answer key is made.

The paper number seeds the random choice, so the same paper number always gives the same paper; several
sets (A, B, C...) get different questions where the bank has enough. PDF uses the built-in Western font
(English letters only); choose Word (.docx) for Urdu or other scripts.
"""
from __future__ import annotations

import csv
import difflib
import io
import random
import re
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from smallapps_win.files import output_file, remove_partial, write_error_message
from smallapps_win.pdf import text_width
from smallapps_win.spec import Result, fail, number

FORMATS = ["PDF", "Word (.docx)"]
MAX_BANK_BYTES = 10 * 1024 * 1024
MAX_QUESTIONS = 10000
MAX_SETS = 6
PAGE_W, PAGE_H, MARGIN = 595.28, 841.89, 50
BANK_TYPES = [("Question bank", "*.txt *.csv *.tsv"), ("All files", "*.*")]


def clean(value) -> str:
    return " ".join(str(value if value is not None else "").split())


def _esc(s: str) -> bytes:
    return s.encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


class Page:
    def __init__(self):
        self.ops: list[bytes] = []

    def text(self, x: float, y: float, s: str, size: float = 10, bold: bool = False, align: str = "left",
             gray: float = 0.0) -> None:
        if not s:
            return
        w = text_width(s, size) * (1.04 if bold else 1)
        x = x - w if align == "right" else x - w / 2 if align == "center" else x
        self.ops.append(f"{gray:.2f} g BT /{'F2' if bold else 'F1'} {size:.1f} Tf {x:.2f} {y:.2f} Td (".encode()
                        + _esc(s) + b") Tj ET")

    def line(self, x1, y1, x2, y2, width: float = 0.6, gray: float = 0.6) -> None:
        self.ops.append(f"{gray:.2f} G {width:.2f} w {x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S".encode())

    def box(self, x, y, w, h, gray: float = 0.93) -> None:
        self.ops.append(f"{gray:.2f} g {x:.2f} {y:.2f} {w:.2f} {h:.2f} re f".encode())


def wrap(s: str, width: float, size: float) -> list[str]:
    out, cur = [], ""
    for word in s.split(" "):
        while text_width(word, size) > width:   # a very long word is cut
            cut = len(word)
            while cut > 1 and text_width(word[:cut], size) > width:
                cut -= 1
            if cur:
                out.append(cur)
                cur = ""
            out.append(word[:cut])
            word = word[cut:]
        trial = f"{cur} {word}".strip()
        if text_width(trial, size) <= width:
            cur = trial
        else:
            out.append(cur)
            cur = word
    if cur:
        out.append(cur)
    return out or [""]


def write_pdf(pages: list[Page], out: Path, title: str) -> None:
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
            b"<< /Title (" + _esc(title) + b") /Producer (smallApps Question Paper Generator) >>"]
    kids = []
    for p in pages:
        stream = b"\n".join(p.ops)
        objs.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
        objs.append((f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_W} {PAGE_H}] /Resources << /Font << "
                     f"/F1 3 0 R /F2 4 0 R >> >> /Contents {len(objs)} 0 R >>").encode())
        kids.append(len(objs))
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>".encode()
    data = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, body in enumerate(objs, 1):
        offsets.append(len(data))
        data += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(data)
    data += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    data += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    data += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R /Info 5 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    tmp = out.with_name(out.name + ".part")
    try:
        with open(tmp, "xb") as f:
            f.write(bytes(data))
        tmp.replace(out)
    except FileExistsError:
        fail(f"{tmp.name} is in the way (left from an earlier try). Delete it or choose another name.")
    except OSError as e:
        remove_partial(tmp)
        fail(write_error_message(out, e))



# ---------- the question bank ----------

def read_text(p: Path) -> str:
    try:
        if p.stat().st_size > MAX_BANK_BYTES:
            fail(f"{p.name} is larger than {MAX_BANK_BYTES // (1024 * 1024)} MB, which is too big for a question bank.")
        raw = p.read_bytes()
    except PermissionError:
        fail(f"{p.name} is open in another program (such as Excel). Close it and try again.")
    except OSError as e:
        fail(f"{p.name} could not be read ({e.strerror or e}).")
    if raw[:2] == b"PK":
        fail(f"{p.name} is an Excel or Word file. Save the bank from Excel as CSV UTF-8, or as a text file.")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", errors="replace")
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def bank_rows(p: Path) -> list[tuple[int, list[str]]]:
    text = read_text(p)
    out = []
    if p.suffix.lower() == ".csv":
        first = next((ln for ln in text.splitlines() if ln.strip()), "")
        delim = max(",;\t|", key=first.count)
        for n, row in enumerate(csv.reader(io.StringIO(text), delimiter=delim), 1):
            out.append((n, [c.strip() for c in row]))
    else:
        for n, ln in enumerate(text.splitlines(), 1):
            out.append((n, [c.strip() for c in re.split(r"\s*[|\t]\s*", ln.strip())]))
    return out


def load_bank(p: Path) -> list[dict]:
    qs, seen = [], {}
    for n, row in bank_rows(p):
        row = [c for c in row]
        while row and not row[-1]:
            row.pop()
        if not row or not any(row) or row[0].startswith("#"):
            continue
        if len(row) < 4:
            fail(f"Line {n} of the bank should be Chapter | Type | Marks | Question (and options for an MCQ).")
        chapter, kind, marks_t, question = clean(row[0]), clean(row[1]), clean(row[2]), clean(row[3])
        if not qs and not re.fullmatch(r"[\d.]+", marks_t) and "mark" in marks_t.lower():
            continue   # a header row
        if not chapter or not kind or not question:
            fail(f"Line {n} of the bank has an empty chapter, type or question.")
        marks = number(marks_t, f"Marks on line {n} of the bank", minimum=0.5, maximum=100)
        if marks * 2 != int(marks * 2):
            fail(f"Marks on line {n} of the bank should be whole or half marks.")
        opts = [clean(o) for o in row[4:] if clean(o)]
        right = None
        if opts:
            stars = [i for i, o in enumerate(opts) if o.startswith("*")]
            if len(stars) > 1:
                fail(f"Line {n} of the bank marks {len(stars)} options as right with *. Mark only one.")
            if len(opts) < 2 or len(opts) > 6:
                fail(f"Line {n} of the bank has {len(opts)} option(s). An MCQ needs 2 to 6 options.")
            right = stars[0] if stars else 0
            opts = [o.lstrip("*").strip() for o in opts]
            if any(not o for o in opts):
                fail(f"Line {n} of the bank has an empty option.")
        elif kind.casefold() in ("mcq", "mcqs", "multiple choice"):
            fail(f"Line {n} of the bank is an MCQ without options. Add them after the question: | option | option.")
        k = question.casefold()
        if k in seen:
            fail(f"The question on line {n} is the same as line {seen[k]}. Remove one so it cannot come twice.")
        seen[k] = n
        qs.append({"n": n, "chapter": chapter, "type": kind, "marks": marks, "text": question, "options": opts,
                   "right": right})
        if len(qs) > MAX_QUESTIONS:
            fail(f"The bank has more than {MAX_QUESTIONS:,} questions. Split it by subject.")
    if not qs:
        fail(f"{p.name} has no questions. Each line should be Chapter | Type | Marks | Question.")
    return qs


def fmt_marks(m: float) -> str:
    return f"{m:g}"


def plan(value, bank: list[dict]) -> list[dict]:
    lines = [ln for ln in str(value or "").splitlines() if ln.strip()]
    if not lines:
        fail("Type the paper plan, one section per line: Heading | Type | Marks each | How many, "
             "e.g. Q1. Choose the correct answer | MCQ | 1 | 10.")
    chapters = {q["chapter"].casefold(): q["chapter"] for q in bank}
    types = {q["type"].casefold(): q["type"] for q in bank}
    out = []
    for n, ln in enumerate(lines, 1):
        parts = [p.strip() for p in re.split(r"\s*[|\t]\s*", ln.strip())]
        if len(parts) not in (4, 5):
            fail(f'Plan line {n} "{clean(ln)}" should be Heading | Type | Marks each | How many (and optional '
                 "| Chapters).")
        heading, kind = clean(parts[0]), clean(parts[1])
        if not heading:
            fail(f"Plan line {n} has no heading.")
        if kind.casefold() not in types:
            close = difflib.get_close_matches(kind.casefold(), list(types), n=1, cutoff=0.6)
            fail(f'Plan line {n}: the bank has no questions of type "{kind}".'
                 + (f" Did you mean {types[close[0]]}?" if close else f" Types in the bank: {', '.join(sorted(types.values()))}."))
        marks = number(parts[2], f"Marks each on plan line {n}", minimum=0.5, maximum=100)
        m = re.fullmatch(r"(\d+)\s*(?:of|/|out of)\s*(\d+)", parts[3].strip(), re.IGNORECASE)
        if m:
            attempt, show = int(m[1]), int(m[2])
            if not 1 <= attempt <= show:
                fail(f"Plan line {n}: \"{parts[3]}\" should be like 5 of 8 (attempt 5 of 8 printed).")
        else:
            show = attempt = int(number(parts[3], f"How many on plan line {n}", minimum=1, integer=True))
        if show > 200:
            fail(f"Plan line {n} asks for {show} questions. A section can have up to 200.")
        chs = None
        if len(parts) == 5 and parts[4]:
            chs = []
            for c in re.split(r"\s*[,;]\s*", parts[4]):
                if not c:
                    continue
                if c.casefold() not in chapters:
                    close = difflib.get_close_matches(c.casefold(), list(chapters), n=1, cutoff=0.6)
                    fail(f'Plan line {n}: the bank has no chapter "{c}".' + (f" Did you mean {chapters[close[0]]}?" if close else ""))
                chs.append(c.casefold())
        out.append({"heading": heading, "type": kind.casefold(), "type_name": types[kind.casefold()], "marks": marks,
                    "show": show, "attempt": attempt, "chapters": chs, "line": n})
    return out


def pick(sections: list[dict], bank: list[dict], rng: random.Random, shuffle_options: bool) -> list[dict]:
    """The questions of one paper: each section's choice spread over its chapters in turn."""
    used: set[int] = set()
    paper = []
    for s in sections:
        pool = [q for q in bank if q["type"].casefold() == s["type"] and q["marks"] == s["marks"]
                and (s["chapters"] is None or q["chapter"].casefold() in s["chapters"]) and q["n"] not in used]
        if len(pool) < s["show"]:
            where = f" from chapters {', '.join(s['chapters'])}" if s["chapters"] else ""
            fail(f"\"{s['heading']}\" needs {s['show']} {s['type_name']} questions of {fmt_marks(s['marks'])} "
                 f"mark{'s' if s['marks'] != 1 else ''}{where}, but the bank has only {len(pool)} left for it.")
        by_ch: dict[str, list[dict]] = {}
        for q in pool:
            by_ch.setdefault(q["chapter"].casefold(), []).append(q)
        order = sorted(by_ch)
        rng.shuffle(order)
        for c in order:
            rng.shuffle(by_ch[c])
        chosen = []
        while len(chosen) < s["show"]:
            for c in order:
                if by_ch[c] and len(chosen) < s["show"]:
                    chosen.append(by_ch[c].pop())
        rng.shuffle(chosen)
        items = []
        for q in chosen:
            used.add(q["n"])
            opts = list(range(len(q["options"])))
            if shuffle_options and opts:
                rng.shuffle(opts)
            items.append({"q": q, "options": [q["options"][i] for i in opts],
                          "answer": opts.index(q["right"]) if q["options"] else None})
        paper.append({"section": s, "items": items})
    return paper


def roman(n: int) -> str:
    vals = [(100, "c"), (90, "xc"), (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")]
    out = ""
    for v, s in vals:
        while n >= v:
            out += s
            n -= v
    return out


def section_marks(s: dict) -> str:
    total = s["attempt"] * s["marks"]
    part = f"{s['attempt']} x {fmt_marks(s['marks'])} = {fmt_marks(total)}"
    return f"Attempt any {s['attempt']} ({part})" if s["attempt"] < s["show"] else f"({part})"


# ---------- PDF ----------

def check_pdf_text(paper_texts: list[str]) -> None:
    for t in paper_texts:
        try:
            t.encode("cp1252")
        except UnicodeEncodeError:
            fail(f'"{t[:40]}" has letters the PDF\'s built-in font cannot show (such as Urdu). Choose Word (.docx) '
                 "as the format; Word shows every script.")


def pdf_pages(head: dict, paper: list[dict]) -> list[Page]:
    L, R = MARGIN, PAGE_W - MARGIN
    pages = [Page()]
    y = PAGE_H - MARGIN - 6

    def need(h: float) -> None:
        nonlocal y
        if y - h < MARGIN + 10:
            pages.append(Page())
            y = PAGE_H - MARGIN - 6

    p = pages[0]
    if head["school"]:
        p.text(PAGE_W / 2, y, head["school"], 15, bold=True, align="center")
        y -= 20
    p.text(PAGE_W / 2, y, head["title"], 12, bold=True, align="center")
    y -= 18
    p.text(L, y, f"Time allowed: {head['time']}" if head["time"] else "", 10)
    p.text(PAGE_W / 2, y, f"Set {head['set']}", 10, bold=True, align="center")
    p.text(R, y, f"Total marks: {head['total']}", 10, align="right")
    y -= 18
    p.text(L, y, "Name: ____________________________", 10)
    p.text(R, y, "Roll No: ____________", 10, align="right")
    y -= 10
    p.line(L, y, R, y, 0.8, 0.4)
    y -= 22
    for sec in paper:
        s = sec["section"]
        hl = wrap(s["heading"], R - L - 170, 11)
        need(14 * len(hl) + 40)
        p = pages[-1]
        p.text(R, y, section_marks(s), 9, align="right", gray=0.25)
        for ln in hl:
            p.text(L, y, ln, 11, bold=True)
            y -= 14
        y -= 4
        for k, it in enumerate(sec["items"], 1):
            label = f"({roman(k)})"
            lines = wrap(it["q"]["text"], R - L - 30, 10.5)
            opts = it["options"]
            letters = "abcdef"
            opt_text = [f"({letters[i]}) {o}" for i, o in enumerate(opts)]
            col = (R - L - 30) / 2
            two = opts and all(text_width(o, 10) < col - 10 for o in opt_text)
            opt_rows = ((len(opts) + 1) // 2 if two else sum(len(wrap(o, R - L - 40, 10)) for o in opt_text)) if opts else 0
            need(14 * len(lines) + 14 * opt_rows + 8)
            p = pages[-1]
            p.text(L + 2, y, label, 10.5, gray=0.2)
            for ln in lines:
                p.text(L + 30, y, ln, 10.5)
                y -= 14
            if opts:
                if two:
                    for i in range(0, len(opt_text), 2):
                        p.text(L + 34, y, opt_text[i], 10)
                        if i + 1 < len(opt_text):
                            p.text(L + 34 + col, y, opt_text[i + 1], 10)
                        y -= 14
                else:
                    for o in opt_text:
                        for ln in wrap(o, R - L - 40, 10):
                            p.text(L + 34, y, ln, 10)
                            y -= 14
            y -= 6
        y -= 10
    for i, pg in enumerate(pages, 1):
        pg.text(PAGE_W / 2, MARGIN / 2, f"Set {head['set']} - page {i} of {len(pages)}", 8, align="center", gray=0.5)
    return pages


# ---------- Word (.docx) ----------

_ARABIC = re.compile("[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]")


def _para(text: str, *, bold: bool = False, size: float = 11, align: str = "left", indent: int = 0,
          hanging: int = 0, tabs: list[int] | None = None, space_after: int = 80) -> str:
    rtl = bool(_ARABIC.search(text))
    ppr = []
    if rtl:
        ppr.append("<w:bidi/>")
    if tabs:
        ppr.append("<w:tabs>" + "".join(f'<w:tab w:val="left" w:pos="{t}"/>' for t in tabs) + "</w:tabs>")
    ppr.append(f'<w:spacing w:after="{space_after}"/>')
    if indent or hanging:
        ppr.append(f'<w:ind w:left="{indent}" w:hanging="{hanging}"/>')
    if align != "left":
        ppr.append(f'<w:jc w:val="{align}"/>')
    rpr = '<w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:cs="Arial"/>' + ("<w:b/><w:bCs/>" if bold else "") \
        + (f'<w:rtl/>' if rtl else "") + f'<w:sz w:val="{int(size * 2)}"/><w:szCs w:val="{int(size * 2)}"/>'
    runs = []
    for k, piece in enumerate(text.split("\t")):
        if k:
            runs.append(f"<w:r><w:rPr>{rpr}</w:rPr><w:tab/></w:r>")
        if piece:
            runs.append(f'<w:r><w:rPr>{rpr}</w:rPr><w:t xml:space="preserve">{escape(piece)}</w:t></w:r>')
    return f"<w:p><w:pPr>{''.join(ppr)}</w:pPr>{''.join(runs)}</w:p>"


def docx_bytes(head: dict, paper: list[dict], title: str) -> bytes:
    body = []
    if head["school"]:
        body.append(_para(head["school"], bold=True, size=15, align="center"))
    body.append(_para(head["title"], bold=True, size=12, align="center"))
    body.append(_para(f"Time allowed: {head['time'] or '-'}\tSet {head['set']}\tTotal marks: {head['total']}",
                      tabs=[4500, 8000]))
    body.append(_para("Name: ____________________________\tRoll No: ____________", tabs=[6500], space_after=240))
    for sec in paper:
        s = sec["section"]
        body.append(_para(f"{s['heading']}    {section_marks(s)}", bold=True, size=11.5, space_after=120))
        for k, it in enumerate(sec["items"], 1):
            body.append(_para(f"({roman(k)})\t{it['q']['text']}", indent=720, hanging=720, tabs=[720]))
            letters = "abcdef"
            opts = [f"({letters[i]}) {o}" for i, o in enumerate(it["options"])]
            for i in range(0, len(opts), 2):
                body.append(_para("\t".join(opts[i:i + 2]), indent=1080, tabs=[5040], space_after=40))
        body.append(_para("", space_after=120))
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
           + "".join(body) +
           '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1000" w:right="1000" w:bottom="1000" '
           'w:left="1000" w:header="500" w:footer="500" w:gutter="0"/></w:sectPr></w:body></w:document>')
    types = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="xml" ContentType="application/xml"/>'
             '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.'
             'wordprocessingml.document.main+xml"/>'
             '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
             '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
            'officeDocument" Target="word/document.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/'
            'core-properties" Target="docProps/core.xml"/></Relationships>')
    core_xml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
                'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>' + escape(title) + '</dc:title>'
                '<dc:creator>smallApps Question Paper Generator</dc:creator></cp:coreProperties>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", types)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", doc)
        z.writestr("docProps/core.xml", core_xml)
    return buf.getvalue()


def save_bytes(data: bytes, out: Path) -> None:
    tmp = out.with_name(out.name + ".part")
    try:
        with open(tmp, "xb") as f:
            f.write(data)
        tmp.replace(out)
    except FileExistsError:
        fail(f"{tmp.name} is in the way (left from an earlier try). Delete it or choose another name.")
    except OSError as e:
        remove_partial(tmp)
        fail(write_error_message(out, e))


def safe_name(s: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", s).strip(" .")[:60] or "Question paper"


def run(v: dict) -> Result:
    bank_t = str(v.get("bank") or "").strip().strip('"')
    if not bank_t:
        fail("Choose the question bank file (.txt or .csv).")
    bank_p = Path(bank_t)
    if not bank_p.is_file():
        fail(f"File not found: {bank_p}")
    bank = load_bank(bank_p)
    sections = plan(v.get("plan"), bank)
    fmt = v.get("format") or FORMATS[0]
    if fmt not in FORMATS:
        fail("Choose PDF or Word (.docx).")
    title = clean(v.get("title"))
    if not title:
        fail("Enter the paper title, e.g. Class 9 Physics - First Term 2026.")
    school, time_ = clean(v.get("school")), clean(v.get("time"))
    for t, label in ((title, "Title"), (school, "School"), (time_, "Time allowed")):
        if len(t) > 100:
            fail(f"{label} is too long (at most 100 characters).")
    sets = int(number(clean(v.get("sets")) or "1", "Number of sets", minimum=1, maximum=MAX_SETS, integer=True))
    seed = clean(v.get("seed")) or "1"
    if len(seed) > 30:
        fail("Paper number is too long (at most 30 characters).")
    folder_t = str(v.get("folder") or "").strip().strip('"')
    folder = Path(folder_t) if folder_t else bank_p.parent
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    total = sum(s["attempt"] * s["marks"] for s in sections)
    papers = []
    for k in range(sets):
        rng = random.Random(f"question-paper:{seed}:{k}")
        papers.append(pick(sections, bank, rng, bool(v.get("shuffle", True))))
    head0 = {"school": school, "title": title, "time": time_, "total": fmt_marks(total)}
    if fmt == FORMATS[0]:
        check_pdf_text([title, school, time_] + [s["heading"] for s in sections]
                       + [t for paper in papers for sec in paper for it in sec["items"] for t in [it["q"]["text"]] + it["options"]])
    ext = ".pdf" if fmt == FORMATS[0] else ".docx"
    rows, made = [], []
    for k, paper in enumerate(papers):
        letter = "ABCDEF"[k]
        head = dict(head0, set=letter)
        name = safe_name(f"{title} - Set {letter}" if sets > 1 else title)
        out = output_file("", folder / f"{name}{ext}", ext)
        if fmt == FORMATS[0]:
            pages = pdf_pages(head, paper)
            write_pdf(pages, out, f"{title} - Set {letter}")
        else:
            save_bytes(docx_bytes(head, paper, f"{title} - Set {letter}"), out)
        made.append(out)
        for sec in paper:
            for n, it in enumerate(sec["items"], 1):
                ans = f"({'abcdef'[it['answer']]}) {it['options'][it['answer']]}" if it["answer"] is not None else ""
                rows.append([letter, sec["section"]["heading"], f"({roman(n)})", it["q"]["chapter"],
                             fmt_marks(it["q"]["marks"]), it["q"]["text"], ans])
    key_lines = []
    for k, paper in enumerate(papers):
        for sec in paper:
            mcq = [(n, it) for n, it in enumerate(sec["items"], 1) if it["answer"] is not None]
            if mcq:
                key_lines.append(f"Set {'ABCDEF'[k]}, {sec['section']['heading']}: "
                                 + "; ".join(f"({roman(n)}) {'abcdef'[it['answer']]}" for n, it in mcq))
    count = sum(len(sec["items"]) for sec in papers[0])
    items = [("Papers made", f"{sets} set{'s' if sets != 1 else ''} ({', '.join('ABCDEF'[:sets])})"),
             ("Questions per paper", f"{count} in {len(sections)} section{'s' if len(sections) != 1 else ''}"),
             ("Total marks", fmt_marks(total)),
             ("Question bank", f"{len(bank)} questions from {bank_p.name}"),
             ("Saved as" if len(made) == 1 else "Saved in", str(made[0]) if len(made) == 1 else str(folder))]
    return Result(items=items, text=("MCQ answer key\n" + "\n".join(key_lines)) if key_lines else None,
                  columns=["Set", "Section", "No", "Chapter", "Marks", "Question", "Answer"], rows=rows,
                  note="The same paper number gives the same papers. Keep the answer key away from students.")
