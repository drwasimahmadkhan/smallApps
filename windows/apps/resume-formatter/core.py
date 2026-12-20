"""Resume Formatter core: a clean, consistent one- or two-page resume (CV) PDF from what you type in a form.

How the boxes are read:
- Experience and Education: one entry per block, blocks separated by a blank line. The first line of a
  block is "Title | Organisation | Dates" (organisation and dates may be left out, a fourth part is the
  city). Lines after it that start with "-", "*" or a bullet become bullet points; other lines become a
  short paragraph.
- Skills: separated by commas or one per line.
- Other sections: blocks separated by a blank line; the first line of each block is the section heading
  (Languages, Certifications, References...) and the lines under it its content, as above.

The PDF is written by this app with the PDF's built-in Helvetica fonts (every PDF reader has them), so it
is small and prints the same everywhere. Those fonts hold Western European letters only, so text in Urdu
or other scripts is refused with the line where it is; write the resume in English.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from smallapps_win.files import is_write_error, move_no_replace, remove_partial, unique_path, write_error_message
from smallapps_win.spec import fail

PAGES = {"A4": (595.28, 841.89), "Letter": (612.0, 792.0)}
SIZES = {"Normal": 10.5, "Compact": 9.5}
MARGIN = 50.0
ACCENT = (0.12, 0.28, 0.52)
MAX_FIELD = 200
MAX_BOX = 12_000
MAX_PAGES = 6

# Advance widths (1/1000 em) of printable ASCII 32..126, from Adobe's Helvetica and Helvetica-Bold AFM files.
_HELV = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
         556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
         1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
         667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
         333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
         556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584]
_BOLD = [278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278,
         556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 333, 333, 584, 584, 584, 611,
         975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778,
         667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556,
         333, 556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889, 611, 611,
         611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584]
_EXTRA = {"\u2022": 350, "\u2013": 556, "\u2014": 1000, "\u2018": 222, "\u2019": 222, "\u201c": 333,
          "\u201d": 333, "\u2026": 1000, "\u00b7": 278, "\u00e9": 556, "\u00a9": 737}
SWAP = {"\u2192": "->", "\u00a0": " ", "\u200b": "", "\ufeff": "", "\u2212": "-", "\u2010": "-", "\u2011": "-",
        "\u2009": " ", "\u202f": " ", "\t": " "}
FONT = {"R": "Helvetica", "B": "Helvetica-Bold", "I": "Helvetica-Oblique"}
BULLET = re.compile(r"^\s*(?:[-*\u2022\u25aa\u25cf\u2013]|\d{1,2}[.)])\s+")


def width(s: str, font: str, size: float) -> float:
    table = _BOLD if font == "B" else _HELV
    total = 0
    for ch in s:
        o = ord(ch)
        total += table[o - 32] if 32 <= o <= 126 else _EXTRA.get(ch, 556)
    return total * size / 1000


def latin(text: str, where: str) -> str:
    """The text with look-alike swaps, or a friendly refusal naming where a character the fonts lack is."""
    t = "".join(SWAP.get(c, c) for c in text)
    for i, c in enumerate(t):
        if c in "\r\n":
            continue
        try:
            c.encode("cp1252")
        except UnicodeEncodeError:
            fail(f"{where} has a character the PDF's built-in fonts cannot show ({c!r}). Write the resume in "
                 "English letters (Urdu, Arabic script and emoji are not available in these fonts).")
        if ord(c) < 32:
            fail(f"{where} has a control character in it. Retype that part.")
    return t


def line_text(value, label: str, *, required: bool = False) -> str:
    t = " ".join(latin(str(value or ""), label).split())
    if required and not t:
        fail(f"Type your {label.lower()}.")
    if len(t) > MAX_FIELD:
        fail(f"{label} is too long (at most {MAX_FIELD} characters).")
    return t


def box_lines(value, label: str) -> list[str]:
    t = str(value or "").replace("\r\n", "\n").replace("\r", "\n")
    if len(t) > MAX_BOX:
        fail(f"{label} is too long (at most {MAX_BOX:,} characters).")
    lines = t.split("\n")
    return [" ".join(latin(ln, f"{label}, line {i}").split()) for i, ln in enumerate(lines, 1)]


def blocks(lines: list[str]) -> list[list[str]]:
    out, cur = [], []
    for ln in lines:
        if ln:
            cur.append(ln)
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


@dataclass
class Entry:
    title: str
    org: str = ""
    dates: str = ""
    place: str = ""
    bullets: list[str] = field(default_factory=list)
    paras: list[str] = field(default_factory=list)


def body(lines: list[str], e: Entry) -> None:
    for ln in lines:
        m = BULLET.match(ln)
        if m:
            e.bullets.append(ln[m.end():].strip())
        elif e.bullets:
            e.bullets[-1] += " " + ln            # a wrapped bullet typed on two lines
        else:
            e.paras.append(ln)


def entries(value, label: str) -> list[Entry]:
    out = []
    for blk in blocks(box_lines(value, label)):
        head = [p.strip() for p in blk[0].split("|")]
        if len(head) > 4:
            fail(f"{label}: \"{blk[0][:60]}\" has more than four parts. Use Title | Organisation | Dates | City.")
        head += [""] * (4 - len(head))
        if not head[0]:
            fail(f"{label}: an entry starts with \"|\". Put the title first: Title | Organisation | Dates.")
        e = Entry(head[0], head[1], head[2], head[3])
        body(blk[1:], e)
        out.append(e)
    return out


def skills_of(value) -> list[str]:
    items = [s.strip(" .") for s in re.split(r"[,\n;]", "\n".join(box_lines(value, "Skills")))]
    items = [BULLET.sub("", s) for s in items if s.strip(" .")]
    if len(items) > 60:
        fail("List at most 60 skills; the strongest ten or fifteen are what employers read.")
    return items


def other_sections(value) -> list[tuple[str, Entry]]:
    out = []
    for blk in blocks(box_lines(value, "Other sections")):
        heading = BULLET.sub("", blk[0]).rstrip(":")
        if len(heading) > 40:
            fail(f"Other sections: \"{heading[:40]}...\" is too long for a heading. Put each section's name on "
                 "its own line, with its content under it and a blank line before the next section.")
        e = Entry("")
        body(blk[1:], e)
        if not (e.bullets or e.paras):
            fail(f"Other sections: \"{heading}\" has nothing under it.")
        out.append((heading, e))
    return out


def email_of(value) -> str:
    t = line_text(value, "Email")
    if t and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}", t):
        fail("The email address does not look right (like name@example.com).")
    return t


def phone_of(value) -> str:
    t = line_text(value, "Phone")
    if t and not (re.fullmatch(r"[+()\d][\d\s()+-]{6,24}", t) and 7 <= sum(c.isdigit() for c in t) <= 15):
        fail("The phone number does not look right (like 0300-1234567 or +92 300 1234567).")
    return t


# ---------- layout ----------

def wrap(text: str, font: str, size: float, room: float) -> list[str]:
    """Lines of at most `room` points; a word longer than a line (a web address) is broken."""
    lines, cur = [], ""
    for w in text.split(" "):
        if not w:
            continue
        trial = f"{cur} {w}" if cur else w
        if width(trial, font, size) <= room:
            cur = trial
            continue
        if cur:
            lines.append(cur)
        while width(w, font, size) > room:
            cut = len(w)
            while cut > 1 and width(w[:cut], font, size) > room:
                cut -= 1
            lines.append(w[:cut])
            w = w[cut:]
        cur = w
    if cur:
        lines.append(cur)
    return lines or [""]


def esc(s: str) -> bytes:
    return s.encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


class Layout:
    def __init__(self, page: str, size: float):
        self.w, self.h = PAGES[page]
        self.s = size
        self.pages: list[list[bytes]] = []
        self.new_page()

    def new_page(self) -> None:
        if len(self.pages) >= MAX_PAGES:
            fail(f"The resume would run past {MAX_PAGES} pages. Shorten it: most employers read one or two.")
        self.pages.append([])
        self.y = self.h - MARGIN

    def need(self, height: float) -> None:
        if self.y - height < MARGIN + 14:
            self.new_page()

    def text(self, x: float, s: str, font: str = "R", size: float | None = None, colour=(0, 0, 0),
             align: str = "left") -> None:
        size = size or self.s
        if align == "right":
            x -= width(s, font, size)
        elif align == "center":
            x -= width(s, font, size) / 2
        f = {"R": 1, "B": 2, "I": 3}[font]
        r, g, b = colour
        self.pages[-1].append(f"BT /F{f} {size:.2f} Tf {r:.3f} {g:.3f} {b:.3f} rg {x:.2f} {self.y:.2f} Td (".encode()
                              + esc(s) + b") Tj ET")

    def rule(self, colour=ACCENT, weight: float = 0.8) -> None:
        r, g, b = colour
        self.pages[-1].append(f"{r:.3f} {g:.3f} {b:.3f} RG {weight:.2f} w {MARGIN:.2f} {self.y:.2f} m "
                              f"{self.w - MARGIN:.2f} {self.y:.2f} l S".encode())

    @property
    def lead(self) -> float:
        return self.s * 1.38


def heading(L: Layout, title: str) -> None:
    L.need(L.s * 5)
    L.y -= L.s * 1.2
    L.text(MARGIN, title.upper(), "B", L.s * 1.1, ACCENT)
    L.y -= L.s * 0.45
    L.rule(weight=0.6)
    L.y -= L.lead


def paragraph(L: Layout, text: str, x: float, font: str = "R") -> None:
    for ln in wrap(text, font, L.s, L.w - MARGIN - x):
        L.need(L.lead)
        L.text(x, ln, font)
        L.y -= L.lead


def bullets(L: Layout, items: list[str]) -> None:
    for item in items:
        lines = wrap(item, "R", L.s, L.w - MARGIN - (MARGIN + 14))
        for i, ln in enumerate(lines):
            L.need(L.lead)
            if i == 0:
                L.text(MARGIN + 3, "\u2022", "R")
            L.text(MARGIN + 14, ln)
            L.y -= L.lead


def entry(L: Layout, e: Entry) -> None:
    right = e.dates
    room = L.w - 2 * MARGIN - (width(right, "R", L.s) + 12 if right else 0)
    title_lines = wrap(e.title, "B", L.s, room)
    L.need(L.lead * (len(title_lines) + (1 if e.org or e.place else 0) + 1))
    for i, ln in enumerate(title_lines):
        L.text(MARGIN, ln, "B")
        if i == 0 and right:
            L.text(L.w - MARGIN, right, "R", align="right", colour=(0.3, 0.3, 0.3))
        L.y -= L.lead
    sub = " \u2013 ".join(x for x in (e.org, e.place) if x)
    if sub:
        paragraph(L, sub, MARGIN, "I")
    for p in e.paras:
        paragraph(L, p, MARGIN)
    bullets(L, e.bullets)
    L.y -= L.s * 0.5


@dataclass
class Resume:
    name: str
    headline: str = ""
    contact: list[str] = field(default_factory=list)
    summary: list[str] = field(default_factory=list)
    experience: list[Entry] = field(default_factory=list)
    education: list[Entry] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    other: list[tuple[str, Entry]] = field(default_factory=list)


def read_form(v: dict) -> Resume:
    r = Resume(line_text(v.get("name"), "Full name", required=True), line_text(v.get("headline"), "Headline"))
    r.contact = [x for x in (phone_of(v.get("phone")), email_of(v.get("email")), line_text(v.get("city"), "City"),
                             line_text(v.get("link"), "Link")) if x]
    r.summary = [" ".join(b) for b in blocks(box_lines(v.get("summary"), "Summary"))]
    r.experience = entries(v.get("experience"), "Experience")
    r.education = entries(v.get("education"), "Education")
    r.skills = skills_of(v.get("skills"))
    r.other = other_sections(v.get("other"))
    if not (r.summary or r.experience or r.education or r.skills or r.other):
        fail("Fill in at least one section (summary, experience, education, skills or other sections).")
    return r


def lay_out(r: Resume, page: str = "A4", size: str = "Normal") -> Layout:
    if page not in PAGES:
        fail("Choose A4 or Letter.")
    if size not in SIZES:
        fail("Choose the text size.")
    L = Layout(page, SIZES[size])
    s = L.s
    L.y -= s * 1.6
    for ln in wrap(r.name, "B", s * 2.2, L.w - 2 * MARGIN):   # a very long name wraps instead of running off
        L.text(L.w / 2, ln, "B", s * 2.2, align="center")
        L.y -= s * 2.4
    L.y += s * 0.7
    if r.headline:
        for ln in wrap(r.headline, "R", s * 1.15, L.w - 2 * MARGIN):
            L.text(L.w / 2, ln, "R", s * 1.15, ACCENT, align="center")
            L.y -= s * 1.5
    if r.contact:
        for ln in wrap("  |  ".join(r.contact), "R", s * 0.92, L.w - 2 * MARGIN):
            L.text(L.w / 2, ln, "R", s * 0.92, (0.25, 0.25, 0.25), align="center")
            L.y -= s * 1.3
    if r.summary:
        heading(L, "Profile")
        for p in r.summary:
            paragraph(L, p, MARGIN)
            L.y -= s * 0.3
    if r.experience:
        heading(L, "Experience")
        for e in r.experience:
            entry(L, e)
    if r.education:
        heading(L, "Education")
        for e in r.education:
            entry(L, e)
    if r.skills:
        heading(L, "Skills")
        paragraph(L, "  \u00b7  ".join(r.skills), MARGIN)
    for title, e in r.other:
        heading(L, title)
        for p in e.paras:
            paragraph(L, p, MARGIN)
        bullets(L, e.bullets)
    n = len(L.pages)
    if n > 1:  # page numbers, once the count is known
        for i, ops in enumerate(L.pages, 1):
            label = f"{r.name} - page {i} of {n}"
            ops.append(f"BT /F1 {s * 0.8:.2f} Tf 0.45 0.45 0.45 rg {L.w / 2 - width(label, 'R', s * 0.8) / 2:.2f} "
                       f"{MARGIN / 2:.2f} Td (".encode() + esc(label) + b") Tj ET")
    return L


def pdf_bytes(L: Layout, title: str, now: datetime) -> bytes:
    n = len(L.pages)
    font_ids = [3 + 2 * n + i for i in range(3)]
    info_id = font_ids[-1] + 1
    objs: list[bytes] = [b"<< /Type /Catalog /Pages 2 0 R >>",
                         f"<< /Type /Pages /Kids [{' '.join(f'{3 + 2 * i} 0 R' for i in range(n))}] /Count {n} >>".encode()]
    fonts = " ".join(f"/F{k} {font_ids[k - 1]} 0 R" for k in (1, 2, 3))
    for i, ops in enumerate(L.pages):
        stream = b"\n".join(ops)
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {L.w:.2f} {L.h:.2f}] /Resources << /Font << {fonts} "
                    f">> >> /Contents {4 + 2 * i} 0 R >>".encode())
        objs.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
    for k in ("R", "B", "I"):
        objs.append(f"<< /Type /Font /Subtype /Type1 /BaseFont /{FONT[k]} /Encoding /WinAnsiEncoding >>".encode())
    stamp = now.strftime("D:%Y%m%d%H%M%S")
    objs.append(b"<< /Title (" + esc(title) + b") /Producer (smallApps Resume Formatter) /CreationDate ("
                + stamp.encode() + b") >>")
    out, offsets = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"), []
    for i, b in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + b + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += (f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R /Info {info_id} 0 R >>\nstartxref\n{xref}\n%%EOF\n"
            ).encode()
    return bytes(out)


def write_pdf(data: bytes, out: Path) -> Path:
    dest = unique_path(out)
    tmp = unique_path(dest.with_name(dest.name + ".part"))
    try:
        tmp.write_bytes(data)
        move_no_replace(tmp, dest)
    except FileExistsError:
        remove_partial(tmp)
        fail(f"A file named {dest.name} appeared while saving. Run again.")
    except BaseException as e:
        remove_partial(tmp)
        if is_write_error(e):
            fail(write_error_message(dest, e))
        raise
    return dest


def words(r: Resume) -> int:
    parts = [r.name, r.headline, *r.summary, *r.skills]
    for e in r.experience + r.education + [e for _, e in r.other]:
        parts += [e.title, e.org, e.dates, e.place, *e.bullets, *e.paras]
    parts += [t for t, _ in r.other]
    return sum(len(p.split()) for p in parts)
