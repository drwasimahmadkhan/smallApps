"""Read and change a PDF's title, author, subject and keywords."""
from __future__ import annotations

from pathlib import Path

from smallapps_win.pdf import open_pdf, save

FIELDS = {"title": "/Title", "author": "/Author", "subject": "/Subject", "keywords": "/Keywords"}


def read_meta(src: Path) -> dict[str, str]:
    m = open_pdf(src).metadata or {}
    return {k: str(m.get(key, "") or "") for k, key in FIELDS.items()}


def write_meta(src: Path, out: Path, values: dict[str, str], keep_empty: bool = True) -> dict[str, str]:
    """keep_empty: an empty box keeps the current value instead of clearing it."""
    from pypdf import PdfWriter

    r = open_pdf(src)
    w = PdfWriter(clone_from=r)
    old = read_meta(src)
    new = {}
    for k, key in FIELDS.items():
        val = values.get(k, "").strip()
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
    save(w, out)
    return new
