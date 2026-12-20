"""PDF helpers shared by the PDF apps (built on pypdf)."""
from __future__ import annotations

from pathlib import Path

from .spec import fail


# Limits keep a damaged or deliberately crafted PDF from tying up the computer.
MAX_PDF_BYTES = 500 * 1024 * 1024
MAX_PDF_PAGES = 5000


def is_encrypted(path: Path) -> bool:
    """True when the file has a password, with the same friendly errors as open_pdf."""
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    _check_size(path)
    try:
        return PdfReader(str(path)).is_encrypted
    except (PdfReadError, OSError, ValueError) as e:
        fail(f"{path.name} could not be read as a PDF ({e}).")


def _check_size(path: Path) -> None:
    try:
        size = Path(path).stat().st_size
    except OSError as e:
        fail(f"{Path(path).name} could not be opened ({e.strerror or e}).")
    if size > MAX_PDF_BYTES:
        fail(f"{Path(path).name} is larger than {MAX_PDF_BYTES // (1024 * 1024)} MB, which is more than this app handles.")


def open_pdf(path: Path, password: str | None = None):
    """PdfReader with friendly errors for broken, locked or oversized files."""
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    _check_size(path)
    try:
        r = PdfReader(str(path))
    except (PdfReadError, OSError, ValueError) as e:
        fail(f"{path.name} could not be read as a PDF ({e}).")
    if r.is_encrypted:
        if not password:
            # Many PDFs are "encrypted" with an empty user password (print/copy limits only).
            try:
                ok = r.decrypt("")
            except Exception:  # noqa: BLE001 - pypdf raises several types for unsupported crypto
                ok = 0
            if not ok:
                fail(f"{path.name} is password protected. Unlock it first with its password.")
        else:
            try:
                ok = r.decrypt(password)
            except Exception as e:  # noqa: BLE001
                fail(f"{path.name} uses encryption this app cannot open ({e}).")
            if not ok:
                fail(f"The password for {path.name} is not correct.")
    try:
        count = len(r.pages)
    except Exception as e:  # noqa: BLE001
        fail(f"{path.name} is damaged and its pages cannot be read ({e}).")
    if count > MAX_PDF_PAGES:
        fail(f"{path.name} has {count:,} pages. This app handles up to {MAX_PDF_PAGES:,} pages per file.")
    return r


def save(writer, out: Path, *, overwrite: bool = False) -> Path:
    """Write through a temporary .part file. Any failure removes the partial file; file-system failures (no
    permission, disk full, path too long, folder gone) become a plain message.

    The finished file never replaces one that appeared at `out` after the name was chosen (another program,
    a second run): that is refused with a clear message and the other file is left as it is. Pass
    overwrite=True only where replacing `out` is meant (for example a name the user confirmed)."""
    from .files import is_write_error, move_no_replace, remove_partial, unique_path, write_error_message

    tmp = unique_path(out.with_name(out.name + ".part"))  # never replace a file of the user's that has this name
    try:
        with open(tmp, "wb") as f:
            writer.write(f)
        if overwrite:
            tmp.replace(out)
        else:
            move_no_replace(tmp, out)
    except FileExistsError:
        remove_partial(tmp)
        fail(f"A file named {out.name} appeared in {out.parent} while this one was being made, so it was left "
             "as it is and nothing was saved. Run again to save under a new name.")
    except PermissionError:
        remove_partial(tmp)
        fail(f"Cannot write {out}. Close it if it is open in another program, or choose another folder.")
    except BaseException as e:
        remove_partial(tmp)
        if is_write_error(e):
            fail(write_error_message(out, e))
        raise
    return out


# Helvetica advance widths (1/1000 em) for printable ASCII 32..126, from the standard AFM.
_HELV = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
         556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
         1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
         667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
         333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
         556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584]


def check_stamp_text(text: str, label: str = "Text") -> str:
    text = text.strip()
    if not text:
        fail(f"{label} is empty.")
    try:
        text.encode("cp1252")
    except UnicodeEncodeError:
        fail(f"{label} can use English letters, digits and common symbols only (the built-in PDF font has no other scripts).")
    return text


def text_width(text: str, size: float) -> float:
    return sum(_HELV[ord(c) - 32] if 32 <= ord(c) <= 126 else 556 for c in text) * size / 1000


def text_overlay(width: float, height: float, items: list[dict]):
    """A one-page PDF (PageObject) holding the given text items.

    Each item: text, x, y (baseline start), size, angle (degrees), opacity 0-1, gray 0-1.
    """
    import io
    import math

    from pypdf import PdfReader

    ops = []
    for it in items:
        safe = it["text"].encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
        a = math.radians(it.get("angle", 0))
        c, s = math.cos(a), math.sin(a)
        g = it.get("gray", 0)
        ops.append(f"q /GS{len(ops)} gs {g:.3f} g BT /F1 {it['size']:.2f} Tf "
                   f"{c:.5f} {s:.5f} {-s:.5f} {c:.5f} {it['x']:.2f} {it['y']:.2f} Tm (".encode()
                   + safe + b") Tj ET Q")
    stream = b"\n".join(ops)
    gs = " ".join(f"/GS{i} << /Type /ExtGState /ca {it.get('opacity', 1):.3f} >>" for i, it in enumerate(items))
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width:.2f} {height:.2f}] "
             f"/Resources << /Font << /F1 5 0 R >> /ExtGState << {gs} >> >> /Contents 4 0 R >>").encode(),
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return PdfReader(io.BytesIO(bytes(out))).pages[0]


def stamp(page, items_for_box) -> None:
    """Merge text onto a page. items_for_box(w, h) returns overlay items in visible-page coordinates."""
    from pypdf import Transformation

    if page.rotation:
        page.transfer_rotation_to_content()
    box = page.cropbox
    left, bottom = float(box.left), float(box.bottom)
    w, h = float(box.width), float(box.height)
    overlay = text_overlay(w, h, items_for_box(w, h))
    page.merge_transformed_page(overlay, Transformation().translate(left, bottom))
