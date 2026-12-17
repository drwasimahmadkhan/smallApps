"""Find and Replace in Documents core: replace text in many Word .docx files at once.

Body text, tables, text boxes, headers, footers, footnotes and endnotes are searched. A match may
run across formatting changes inside a paragraph; the new text takes the formatting of the place
where the match starts. Deleted text in tracked changes, comments, charts and embedded objects are
not changed. Files are written as new copies by default; replacing in place keeps a .bak backup.
"""
from __future__ import annotations

import os
import re
import shutil
import stat
from pathlib import Path

from smallapps_win.files import WalkStats, move_no_replace, remove_partial, split_paths, unique_path, walk_files
from smallapps_win.spec import InputError, fail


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


def write_docx(src: Path, dest: Path, finder, replace: bool = False) -> int:
    """Copy src to dest with finder applied to every text part. Written to a temporary file first, so a failure
    never leaves a half-written document. dest is replaced only when `replace` is set (editing in place);
    otherwise an existing dest is never overwritten. Returns the number of matches replaced."""
    tmp = unique_path(dest.with_name(dest.name + ".part"))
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
                        if n:  # written back in the part's own encoding (Word uses UTF-8; UTF-16 is allowed)
                            data = new.encode("utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8")
                            total += n
                zout.writestr(info, data)
        if replace:
            os.replace(tmp, dest)
        else:
            move_no_replace(tmp, dest)
    except FileExistsError:
        remove_partial(tmp)
        fail(f"{dest.name} appeared in the folder meanwhile, so it was not replaced. Run again.")
    except OSError as e:
        remove_partial(tmp)
        fail(f"Could not save {dest.name}: {e.strerror or e}. Close it in Word, or choose another folder.")
    except BaseException:
        remove_partial(tmp)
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


# ---------- which files ----------
MAX_FILES = 5000
MODES = ["Preview (count only)", "Save changed copies in a new folder", "Replace in the original files (keep a .bak backup)"]


def is_word_file(p: Path) -> bool:
    # "~$report.docx" is the lock file Word keeps beside an open document, not a document
    return p.suffix.lower() == ".docx" and not p.name.startswith("~$")


def gather(files: str, folder: str, subfolders: bool, skip: Path | None = None,
           stats: WalkStats | None = None) -> list[Path]:
    out: list[Path] = []
    if (files or "").strip():
        out += split_paths(files, "Word files", suffixes=(".docx",))
    f = (folder or "").strip().strip('"')
    if f:
        root = Path(f)
        if not root.is_dir():
            fail(f"Folder not found: {root}")
        # links and junctions are never followed, so a scan cannot leave the folder or loop
        for p in walk_files(root, recursive=subfolders, skip=[skip] if skip else (), stats=stats):
            if is_word_file(p):
                out.append(p)
                if len(out) > MAX_FILES:
                    fail(f"More than {MAX_FILES:,} Word files. Choose a smaller folder.")
    if not (files or "").strip() and not f:
        fail("Choose Word files or a folder.")
    seen, uniq = set(), []
    for p in out:
        k = os.path.normcase(str(p.resolve()))
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    if not uniq:
        fail("No .docx files found. (Old .doc files must be saved as .docx in Word first.)")
    if len(uniq) > MAX_FILES:
        fail(f"{len(uniq):,} files is more than {MAX_FILES:,}. Choose a smaller folder.")
    return uniq


# ---------- what to replace ----------
def parse_pairs(find: str, replace: str, more: str) -> list[tuple[str, str]]:
    """The main find/replace plus extra lines written as old => new."""
    pairs = []
    if find:
        pairs.append((find, replace))
    elif replace:
        fail("Enter the text to find.")
    for n, line in enumerate((more or "").splitlines(), 1):
        if not line.strip():
            continue
        if "=>" not in line:
            fail(f'Line {n} of the extra replacements "{line.strip()[:40]}" needs =>, e.g. 2024 => 2025.')
        old, new = line.split("=>", 1)
        old, new = old.strip(), new.strip()
        if not old:
            fail(f"Line {n} of the extra replacements has nothing before =>.")
        pairs.append((old, new))
    if not pairs:
        fail("Enter the text to find.")
    if any(len(a) > 500 for a, _ in pairs):
        fail("The text to find is longer than 500 characters. Use a shorter phrase.")
    olds = [a.lower() for a, _ in pairs]
    if len(set(olds)) != len(olds):
        fail("The same text is listed twice to find. Keep one replacement for it.")
    return pairs


def make_finder(pairs: list[tuple[str, str]], match_case: bool, whole_words: bool, counts: list[int] | None = None):
    """One pass over the text with every pair (longest first), so 'A => B' and 'B => C' never chain."""
    order = sorted(range(len(pairs)), key=lambda i: -len(pairs[i][0]))
    parts = []
    for i in order:
        pat = re.escape(pairs[i][0])
        if whole_words:  # a word edge is checked only where the text itself starts or ends with a letter or digit,
            word = re.compile(r"\w")  # so "Rs." still matches in "Rs.500" and "C++" next to a comma
            pat = (r"(?<!\w)" if word.match(pairs[i][0][0]) else "") + pat + (r"(?!\w)" if word.match(pairs[i][0][-1]) else "")
        parts.append(f"(?P<g{i}>{pat})")
    rx = re.compile("|".join(parts), 0 if match_case else re.IGNORECASE)

    def finder(text):
        found = []
        for m in rx.finditer(text):
            i = int(m.lastgroup[1:])
            if counts is not None:
                counts[i] += 1
            found.append((m.start(), m.end(), pairs[i][1]))
        return found
    return finder


def process(paths: list[Path], pairs, match_case: bool, whole_words: bool, mode: str, out_dir: Path | None,
            common: Path | None) -> tuple[list[list], list[int]]:
    """Returns (table rows: file, matches, result) and the match count of each pair."""
    counts = [0] * len(pairs)
    rows = []
    for p in paths:
        shown = str(p.relative_to(common)) if common else p.name
        try:
            before = list(counts)
            n = count_docx(p, make_finder(pairs, match_case, whole_words, counts))
            if not n:
                rows.append([shown, 0, "no matches"])
                continue
            if mode == MODES[0]:
                rows.append([shown, n, "would change"])
                continue
            if mode == MODES[1]:
                dest = out_dir / (p.relative_to(common) if common else p.name)
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest = unique_path(dest)
                write_docx(p, dest, make_finder(pairs, match_case, whole_words))
                rows.append([shown, n, f"saved as {dest.name}"])
            else:
                if not os.access(p, os.W_OK) or not p.stat().st_mode & stat.S_IWUSR:
                    fail("the file is read-only, so it was left as it is")
                backup = unique_path(p.with_name(p.name + ".bak"))
                shutil.copy2(p, backup)  # same bytes and dates as the original
                try:
                    write_docx(p, p, make_finder(pairs, match_case, whole_words), replace=True)
                except BaseException:
                    remove_partial(backup)  # the original was not changed, so its backup is not needed
                    raise
                rows.append([shown, n, f"replaced (backup {backup.name})"])
        except InputError as e:
            counts[:] = before
            rows.append([shown, 0, f"skipped: {e}"])
        except OSError as e:
            counts[:] = before
            rows.append([shown, 0, f"skipped: {e.strerror or e}"])
    return rows, counts
