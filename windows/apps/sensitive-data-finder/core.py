"""Sensitive Data Finder core: find payment card numbers (Luhn-checked), Pakistani CNICs, IBANs (mod-97
checked), Pakistani mobile numbers and e-mail addresses in text files, Word/Excel/PowerPoint files and PDFs.
Files are only read. What is found is shown masked, so the report itself does not leak the numbers."""
from __future__ import annotations

import bisect
import re
import zipfile
import zlib
from dataclasses import dataclass
from html import unescape
from pathlib import Path

from smallapps_win.spec import fail

TYPES = ["Card number", "CNIC", "IBAN", "Mobile number", "E-mail address"]
MAX_FILE_BYTES = 50 * 1024 * 1024
MAX_FILES = 20000
MAX_FINDINGS = 50000
TEXT_EXT = {".txt", ".csv", ".tsv", ".log", ".json", ".xml", ".html", ".htm", ".md", ".sql", ".ini", ".cfg",
            ".conf", ".yaml", ".yml", ".py", ".js", ".ts", ".java", ".cs", ".php", ".rb", ".go", ".env", ".properties",
            ".eml", ".vcf", ".rtf", ".bak", ".dat", ".sh", ".bat", ".ps1"}
OFFICE_EXT = {".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp"}
SKIP_FOLDERS = (".git", "node_modules", "__pycache__", ".venv", "$RECYCLE.BIN", "System Volume Information")

# IBAN lengths by country (ISO 13616 registry), for the countries most often seen in Pakistan's banking.
IBAN_LENGTH = {"PK": 24, "AE": 23, "SA": 24, "QA": 29, "BH": 22, "KW": 30, "OM": 23, "TR": 26, "GB": 22,
               "DE": 22, "FR": 27, "NL": 18, "IE": 22, "ES": 24, "IT": 27, "CH": 21, "BE": 16, "AT": 20,
               "SE": 24, "NO": 15, "DK": 18, "PL": 28, "EG": 29, "JO": 30}


@dataclass
class Finding:
    start: int
    end: int
    kind: str
    masked: str


# ---------- checks ----------

def luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def card_brand(d: str) -> str | None:
    """The card network for a number of the right length, else None (most random numbers are no card)."""
    n = len(d)
    two, three, four, six = int(d[:2]), int(d[:3]), int(d[:4]), int(d[:6])
    if d[0] == "4" and n in (13, 16, 19):
        return "Visa"
    if (51 <= two <= 55 or 222100 <= six <= 272099) and n == 16:
        return "Mastercard"
    if two in (34, 37) and n == 15:
        return "American Express"
    if (four == 6011 or two == 65 or 644 <= three <= 649) and 16 <= n <= 19:
        return "Discover"
    if two == 62 and 16 <= n <= 19:
        return "UnionPay"
    if 3528 <= four <= 3589 and 16 <= n <= 19:
        return "JCB"
    if (300 <= three <= 305 or two in (36, 38)) and n == 14:
        return "Diners Club"
    return None


def iban_ok(compact: str) -> bool:
    """ISO 13616: move the first four characters to the end, letters A=10..Z=35, the number mod 97 is 1."""
    cc = compact[:2]
    if cc in IBAN_LENGTH and len(compact) != IBAN_LENGTH[cc]:
        return False
    if not 15 <= len(compact) <= 34:
        return False
    moved = compact[4:] + compact[:4]
    return int("".join(str(int(c, 36)) for c in moved)) % 97 == 1


# ---------- masks ----------

def mask_card(d: str) -> str:
    return f"{d[:4]} {'*' * (len(d) - 8)} {d[-4:]}"


def mask_middle(s: str, keep_start: int, keep_end: int) -> str:
    return s[:keep_start] + "*" * max(0, len(s) - keep_start - keep_end) + (s[-keep_end:] if keep_end else "")


# ---------- finding ----------

CARD_RE = re.compile(r"(?<![\d.])\d(?:[ -]?\d){12,18}(?![\d])")
IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}(?:[A-Z0-9]{11,30}|(?: [A-Z0-9]{4}){2,7}(?: [A-Z0-9]{1,3})?)\b")
CNIC_RE = re.compile(r"(?<![\d-])([1-7]\d{4})-(\d{7})-(\d)(?![\d-])")
CNIC_PLAIN_RE = re.compile(r"(?<![\d-])[1-7]\d{12}(?![\d-])")
PHONE_RE = re.compile(r"(?<![\d+])(?:\+92[ -]?|0092[ -]?|0)3\d{2}[ -]?\d{7}(?!\d)")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b")


def find(text: str, kinds: set[str]) -> list[Finding]:
    """Findings in text, earliest first; where two overlap, the one found by the stronger check wins
    (card, IBAN, CNIC, mobile, e-mail)."""
    found: list[Finding] = []
    if "Card number" in kinds:
        for m in CARD_RE.finditer(text):
            if re.fullmatch(r"\d{5}-\d{7}-\d", m.group()):
                continue  # written like a CNIC (12345-1234567-1), so it is one, not a card
            d = re.sub(r"[ -]", "", m.group())
            brand = card_brand(d)
            if brand and luhn_ok(d):
                found.append(Finding(m.start(), m.end(), "Card number", f"{mask_card(d)} ({brand})"))
    if "IBAN" in kinds:
        for m in IBAN_RE.finditer(text):
            c = m.group().replace(" ", "")
            if iban_ok(c):
                found.append(Finding(m.start(), m.end(), "IBAN", mask_middle(c, 4, 4)))
    if "CNIC" in kinds:
        for m in CNIC_RE.finditer(text):
            found.append(Finding(m.start(), m.end(), "CNIC", f"{m.group(1)}-*******-{m.group(3)}"))
        for m in CNIC_PLAIN_RE.finditer(text):
            found.append(Finding(m.start(), m.end(), "CNIC", f"{mask_middle(m.group(), 5, 1)} (no dashes, possible)"))
    if "Mobile number" in kinds:
        for m in PHONE_RE.finditer(text):
            found.append(Finding(m.start(), m.end(), "Mobile number", mask_middle(m.group(), 4, 3)))
    if "E-mail address" in kinds:
        for m in EMAIL_RE.finditer(text):
            user, _, domain = m.group().partition("@")
            found.append(Finding(m.start(), m.end(), "E-mail address", f"{user[0]}***@{domain}"))
    order = {k: i for i, k in enumerate(TYPES)}
    found.sort(key=lambda f: (order[f.kind], f.start))
    kept: list[Finding] = []
    for f in found:
        if not any(f.start < k.end and k.start < f.end for k in kept):
            kept.append(f)
    return sorted(kept, key=lambda f: f.start)


# ---------- reading files ----------

def decode(data: bytes) -> str:
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8", "replace")
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", "replace")
    sample = data[:4096]
    if sample and sample.count(0) > len(sample) // 4:  # UTF-16 without a byte-order mark
        return data.decode("utf-16-le" if sample[1::2].count(0) > sample[::2].count(0) else "utf-16-be", "replace")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def _xml_text(xml: str) -> str:
    xml = re.sub(r"</(?:w:p|a:p|text:p|text:h|row|table:table-row)>|<w:br/>|<w:tab/>", "\n", xml)
    xml = re.sub(r"</(?:c|table:table-cell)>", "\t", xml)
    return unescape(re.sub(r"<[^>]+>", "", xml))


def office_text(path: Path) -> str:
    """The words of a Word, Excel or PowerPoint file (or OpenDocument), read straight from its XML."""
    parts = []
    with zipfile.ZipFile(path) as z:
        names = sorted(n for n in z.namelist() if n.endswith(".xml") and (
            n.startswith(("word/document", "word/header", "word/footer", "word/footnotes", "xl/sharedStrings",
                          "xl/worksheets/sheet", "ppt/slides/slide")) or n == "content.xml"))
        for n in names:
            info = z.getinfo(n)
            if info.file_size > MAX_FILE_BYTES:
                raise ValueError("part too large")
            parts.append(_xml_text(z.read(n).decode("utf-8", "replace")))
    return "\n".join(parts)


def pdf_pages(path: Path) -> list[str]:
    from pypdf import PdfReader

    r = PdfReader(str(path))
    if r.is_encrypted and not r.decrypt(""):
        raise PermissionError("password protected")
    out = []
    for p in r.pages[:5000]:
        try:
            out.append(p.extract_text() or "")
        except Exception:  # noqa: BLE001 - one broken page must not stop the file
            out.append("")
    return out


def read_texts(path: Path) -> list[tuple[str, str]]:
    """[(where prefix, text)] for a file; raises ValueError('...') when it is not something we can read."""
    ext = path.suffix.lower()
    size = path.stat().st_size
    if size > MAX_FILE_BYTES:
        raise ValueError(f"larger than {MAX_FILE_BYTES // (1024 * 1024)} MB")
    if ext in OFFICE_EXT:
        try:
            return [("", office_text(path))]
        except (zipfile.BadZipFile, KeyError, RuntimeError, NotImplementedError, EOFError, zlib.error) as e:
            # damaged, password protected (then it is not a zip at all) or an unusual kind of compression
            raise ValueError("not a readable Office file (damaged or password protected?)") from e
    if ext == ".pdf":
        try:
            return [(f"page {i}, ", t) for i, t in enumerate(pdf_pages(path), 1)]
        except PermissionError as e:
            raise ValueError("password protected PDF") from e
        except Exception as e:  # noqa: BLE001 - pypdf raises many kinds of errors for damaged files
            raise ValueError("not a readable PDF") from e
    data = path.read_bytes()
    if ext not in TEXT_EXT:
        head = data[:8192]
        if b"\x00" in head and not head.startswith((b"\xff\xfe", b"\xfe\xff")):
            raise ValueError("not a text file")
    return [("", decode(data))]


def scan_file(path: Path, kinds: set[str]) -> list[tuple[str, Finding]]:
    out = []
    for prefix, text in read_texts(path):
        line_starts = [0] + [m.end() for m in re.finditer(r"\n", text)]
        for f in find(text, kinds):
            line = bisect.bisect_right(line_starts, f.start)
            out.append((f"{prefix}line {line}", f))
    return out


def readable(path: Path, all_files: bool) -> bool:
    ext = path.suffix.lower()
    return all_files or ext in TEXT_EXT or ext in OFFICE_EXT or ext == ".pdf"
