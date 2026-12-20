"""Read and change a PDF's title, author, subject and keywords.

PDFs keep these details in two places: the classic Info dictionary and, in files from Word,
Acrobat and most modern tools, an XMP block that many readers (Acrobat among them) show first.
Both are updated so every viewer shows the same values."""
from __future__ import annotations

from pathlib import Path

from smallapps_win.pdf import is_encrypted, open_pdf, save
from smallapps_win.spec import fail

FIELDS = {"title": "/Title", "author": "/Author", "subject": "/Subject", "keywords": "/Keywords"}
MODES = ["Only show current details", "Change filled boxes only", "Set exactly as typed (empty clears)"]
MAX_LEN = 2000


def _xmp_values(reader) -> dict[str, str]:
    try:
        x = reader.xmp_metadata
    except Exception:  # noqa: BLE001 - a broken XMP block is ignored
        return {}
    if x is None:
        return {}
    out = {}
    try:
        out["title"] = (x.dc_title or {}).get("x-default", "") or next(iter((x.dc_title or {}).values()), "")
        out["author"] = "; ".join(x.dc_creator or [])
        out["subject"] = (x.dc_description or {}).get("x-default", "") or next(iter((x.dc_description or {}).values()), "")
        out["keywords"] = x.pdf_keywords or ""
    except Exception:  # noqa: BLE001
        return {}
    return {k: str(v) for k, v in out.items()}


def read_meta(src: Path, reader=None) -> dict[str, str]:
    r = reader or open_pdf(src)
    m = r.metadata or {}
    info = {k: str(m.get(key, "") or "") for k, key in FIELDS.items()}
    xmp = _xmp_values(r)
    return {k: info[k] or xmp.get(k, "") for k in FIELDS}


def is_restricted(src: Path) -> bool:
    """True for a PDF that opens without a password but carries owner restrictions (print/copy)."""
    return is_encrypted(src)


def _update_xmp(writer, new: dict[str, str]) -> bool:
    """Write the new values into the XMP block if the file has one. Returns True if it did."""
    try:
        x = writer.xmp_metadata
        if x is None:
            return False
        x.dc_title = {"x-default": new["title"]} if new["title"] else {}
        x.dc_creator = [a.strip() for a in new["author"].split(";") if a.strip()]
        x.dc_description = {"x-default": new["subject"]} if new["subject"] else {}
        x.pdf_keywords = new["keywords"] or None
        writer.xmp_metadata = x
        return True
    except Exception:  # noqa: BLE001 - leave an unusual XMP block as it is
        return False


def write_meta(src: Path, out: Path, values: dict[str, str], keep_empty: bool = True) -> dict[str, str]:
    """keep_empty: an empty box keeps the current value instead of clearing it."""
    from pypdf import PdfWriter

    for k in FIELDS:
        if len(values.get(k, "") or "") > MAX_LEN:
            fail(f"{k.title()} is too long ({MAX_LEN} characters at most).")
    r = open_pdf(src)
    old = read_meta(src, r)
    w = PdfWriter(clone_from=r)
    new = {}
    for k, key in FIELDS.items():
        val = (values.get(k, "") or "").strip()
        new[k] = old[k] if (not val and keep_empty) else val
    meta = {key: new[k] for k, key in FIELDS.items() if new[k]}
    meta["/Producer"] = "smallApps PDF Metadata Editor"
    # Remove cleared fields from the copied Info dictionary, then add the new ones.
    info = w._info.get_object() if getattr(w, "_info", None) is not None else None
    if info is not None:
        from pypdf.generic import NameObject

        for k, key in FIELDS.items():
            if not new[k] and NameObject(key) in info:
                del info[NameObject(key)]
    w.add_metadata(meta)
    _update_xmp(w, new)
    save(w, out)
    return new
