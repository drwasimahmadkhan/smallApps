"""PDF Compressor core: make PDF files smaller and save the result as a new file.

What it does, in order:
  1. Pictures (scans and photos are what make most PDFs big) are scaled down so that, even shown across the
     whole page, they have no more than the chosen dots per inch, and saved again as JPEG at the chosen
     quality. A picture is only replaced when the new one is smaller. Pictures that JPEG would spoil are left
     as they are: black-and-white scans (1 bit), pictures with colour-key masks or decode arrays, CMYK, and
     JBIG2 / CCITT fax pictures. A soft mask (transparency) is kept.
  2. Page contents are compressed, objects that are stored twice are stored once, unused objects are dropped.
  3. Optionally, the document information (author, software...) is removed.
If the new file is not at least 1% smaller, nothing is saved. The original file is never changed.

Password-protected and digitally signed PDFs are refused: rewriting them would remove the protection or
break the signature.
"""
from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

from smallapps_win.pdf import open_pdf, save
from smallapps_win.spec import InputError, fail, number

LOSSLESS, BALANCED, SMALL, CUSTOM = ("Lossless (pictures untouched)", "Balanced: 150 dpi pictures (screen and print)",
                                     "Smallest: 100 dpi pictures (email, WhatsApp)", "Custom dpi and quality (below)")
PRESETS = {LOSSLESS: None, BALANCED: (150, 75), SMALL: (100, 60), CUSTOM: "custom"}
MIN_GAIN = 0.01           # a copy is only saved when it is at least 1% smaller
MAX_PIXELS = 120_000_000  # a picture bigger than this is left as it is (too big to work on safely)


@dataclass
class Report:
    pages: int = 0
    before: int = 0
    after: int = 0
    images: int = 0          # pictures replaced by a smaller version
    kept: int = 0            # pictures looked at but left as they are
    skipped: int = 0         # pictures that cannot be recompressed without harm


def settings(preset: str, dpi_text, quality_text) -> tuple[int, int] | None:
    if preset not in PRESETS:
        fail("Choose how much to compress.")
    p = PRESETS[preset]
    if p == "custom":
        dpi = number(dpi_text, "Picture resolution (dpi)", minimum=36, maximum=600, integer=True)
        q = number(quality_text, "JPEG quality", minimum=10, maximum=95, integer=True)
        return int(dpi), int(q)
    return p


def _name(v) -> str:
    return str(v) if v is not None else ""


def _filters(obj) -> list[str]:
    f = obj.get("/Filter")
    if f is None:
        return []
    f = f.get_object()
    return [_name(x) for x in f] if isinstance(f, list) else [_name(f)]


def _colorspace(obj) -> str:
    cs = obj.get("/ColorSpace")
    if cs is None:
        return ""
    cs = cs.get_object()
    if isinstance(cs, list):
        kind = _name(cs[0])
        if kind == "/ICCBased":
            n = cs[1].get_object().get("/N", 3)
            return {1: "/DeviceGray", 3: "/DeviceRGB", 4: "/DeviceCMYK"}.get(int(n), "other")
        return kind
    return _name(cs)


def why_not(obj) -> str | None:
    """Why this picture is left alone, or None when it can be recompressed."""
    if obj.get("/ImageMask"):
        return "stencil mask"
    if obj.get("/Mask") is not None:
        return "colour-key mask"
    if obj.get("/Decode") is not None:
        return "decode array"
    if int(obj.get("/BitsPerComponent", 8) or 8) < 8:
        return "black-and-white or low-colour scan"
    if any(f in ("/JBIG2Decode", "/CCITTFaxDecode", "/JPXDecode") for f in _filters(obj)):
        return "special picture format"
    cs = _colorspace(obj)
    if cs in ("/DeviceCMYK", "/Separation", "/DeviceN", "/Lab", "/Pattern", "other"):
        return "print colours (CMYK or spot)"
    if obj.get("/SMaskInData"):
        return "transparency stored inside the picture"
    return None


def _pages_by_image(writer) -> dict:
    """{image object number: (ImageFile, longest page side in points)} over every page."""
    found: dict = {}
    for page in writer.pages:
        box = page.mediabox
        side = max(float(box.width), float(box.height))
        try:
            images = list(page.images)
        except Exception:  # noqa: BLE001 - a broken resource on one page must not stop the file
            continue
        for img in images:
            ref = img.indirect_reference
            if ref is None:
                continue  # inline pictures are tiny; they are left in the page contents
            prev = found.get(ref.idnum)
            if prev is None or side > prev[1]:
                found[ref.idnum] = (img, side)
    return found


def recompress_images(writer, dpi: int, quality: int, gray: bool, rep: Report) -> None:
    from PIL import Image
    from pypdf.generic import NameObject, NumberObject, StreamObject

    for idnum, (img, side) in _pages_by_image(writer).items():
        ref = img.indirect_reference
        obj = ref.get_object()
        if why_not(obj):
            rep.skipped += 1
            continue
        try:
            w, h = int(obj["/Width"]), int(obj["/Height"])
        except (KeyError, TypeError, ValueError):
            rep.skipped += 1
            continue
        if w * h > MAX_PIXELS or w < 16 or h < 16:
            rep.skipped += 1
            continue
        try:
            pil = img.image
        except Exception:  # noqa: BLE001 - pypdf raises many kinds for pictures it cannot decode
            pil = None
        if pil is None:
            rep.skipped += 1
            continue
        try:
            if pil.mode in ("I;16", "I;16B", "I;16L", "I"):
                pil = pil.point(lambda v: v / 257).convert("L")
            if pil.mode not in ("RGB", "L"):
                pil = pil.convert("RGB")
            if gray and pil.mode != "L":
                pil = pil.convert("L")
            longest = max(w, h)
            target = side / 72 * dpi            # pixels needed if the picture filled the page's longer side
            if longest > target:
                scale = target / longest
                size = (max(1, round(w * scale)), max(1, round(h * scale)))
                pil = pil.resize(size, Image.LANCZOS)
            buf = io.BytesIO()
            pil.save(buf, "JPEG", quality=quality, optimize=True, progressive=False)
        except (OSError, ValueError, MemoryError):
            rep.skipped += 1
            continue
        data = buf.getvalue()
        old_len = len(obj._data) if getattr(obj, "_data", None) is not None else 0
        if old_len and len(data) >= old_len:
            rep.kept += 1
            continue
        new = StreamObject()
        new._data = data
        new[NameObject("/Type")] = NameObject("/XObject")
        new[NameObject("/Subtype")] = NameObject("/Image")
        new[NameObject("/Width")] = NumberObject(pil.width)
        new[NameObject("/Height")] = NumberObject(pil.height)
        new[NameObject("/ColorSpace")] = NameObject("/DeviceGray" if pil.mode == "L" else "/DeviceRGB")
        new[NameObject("/BitsPerComponent")] = NumberObject(8)
        new[NameObject("/Filter")] = NameObject("/DCTDecode")
        for keep in ("/SMask", "/Interpolate", "/Intent", "/OC", "/Metadata"):
            if keep in obj:
                new[NameObject(keep)] = obj.raw_get(keep)
        writer._objects[idnum - 1] = new      # the same object number, so every page that uses it gets it
        new.indirect_reference = ref
        rep.images += 1


def is_signed(reader) -> bool:
    try:
        form = reader.trailer["/Root"].get("/AcroForm")
        form = form.get_object() if form is not None else None
        if form is not None and int(form.get("/SigFlags", 0) or 0) & 1:
            return True
        for f in (form.get("/Fields", []) if form is not None else []):
            if f.get_object().get("/FT") == "/Sig" and f.get_object().get("/V") is not None:
                return True
    except Exception:  # noqa: BLE001 - an odd form dictionary is not a signature
        return False
    return False


def compress_file(src: Path, out: Path, image_settings: tuple[int, int] | None, gray: bool,
                  strip_info: bool) -> tuple[Report, Path | None]:
    """Compress one PDF into `out` (only when smaller). Returns (report, saved path or None)."""
    from pypdf import PdfReader, PdfWriter

    rep = Report(before=src.stat().st_size)
    try:
        raw = PdfReader(str(src))
        encrypted = raw.is_encrypted
    except Exception:  # noqa: BLE001 - open_pdf below gives the friendly message
        encrypted = False
    if encrypted:
        fail(f"{src.name} is password protected or has permission limits. Compressing would remove them, so "
             "it was left alone. Unlock your own file first if you really want a smaller copy.")
    reader = open_pdf(src)
    if is_signed(reader):
        fail(f"{src.name} is digitally signed. Compressing would break the signature, so it was left alone.")
    rep.pages = len(reader.pages)
    writer = PdfWriter(clone_from=reader)
    if image_settings:
        recompress_images(writer, image_settings[0], image_settings[1], gray, rep)
    for page in writer.pages:
        try:
            page.compress_content_streams()
        except Exception:  # noqa: BLE001 - a page whose contents cannot be re-compressed keeps them as they are
            pass
    writer.compress_identical_objects(remove_duplicates=True, remove_unreferenced=True)
    if strip_info:
        writer.metadata = None
        if "/Metadata" in writer.root_object:
            del writer.root_object["/Metadata"]
    buf = io.BytesIO()
    writer.write(buf)
    rep.after = len(buf.getvalue())
    if rep.after > rep.before * (1 - MIN_GAIN):  # not worth a second copy of the file
        return rep, None
    saved = save(_Bytes(buf.getvalue()), out)
    rep.after = saved.stat().st_size
    return rep, saved


class _Bytes:
    """Something with .write(f), so the shared pdf.save (temporary file, never replaces) can write bytes."""

    def __init__(self, data: bytes):
        self.data = data

    def write(self, f) -> None:
        f.write(self.data)


def size_text(n: int) -> str:
    for unit in ("bytes", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:,} {unit}" if unit == "bytes" else f"{n:,.1f} {unit}"
        n /= 1024
    return f"{n:.1f} GB"


def saved_percent(before: int, after: int) -> str:
    if before <= 0:
        return "0%"
    return f"{(before - after) * 100 / before:.0f}%"


def run_all(paths: list[Path], out_dir: Path | None, image_settings, gray: bool, strip_info: bool):
    """Compress every file; one bad file never stops the others."""
    from smallapps_win.files import unique_path

    table, total_before, total_after, done = [], 0, 0, 0
    for p in paths:
        out = unique_path((out_dir or p.parent) / f"{p.stem} (compressed).pdf")
        try:
            rep, saved = compress_file(p, out, image_settings, gray, strip_info)
        except InputError as e:
            table.append([p.name, "", size_text(p.stat().st_size) if p.exists() else "", "", "", "", str(e)])
            continue
        except Exception as e:  # noqa: BLE001 - a damaged PDF is reported, the batch goes on
            table.append([p.name, "", "", "", "", "", f"Could not be compressed ({e.__class__.__name__}: {e})."])
            continue
        pics = f"{rep.images} made smaller" + (f", {rep.skipped} left as they are" if rep.skipped else "")
        if saved is None:
            table.append([p.name, rep.pages, size_text(rep.before), size_text(rep.before), "0%", pics,
                          "Already as small as these settings can make it (less than 1% to gain); no copy was saved."])
            continue
        done += 1
        total_before += rep.before
        total_after += rep.after
        table.append([p.name, rep.pages, size_text(rep.before), size_text(rep.after),
                      saved_percent(rep.before, rep.after), pics, f"Saved as {saved.name}"])
    return table, done, total_before, total_after
