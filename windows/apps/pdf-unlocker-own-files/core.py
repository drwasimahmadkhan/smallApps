"""Save an unprotected copy of your own PDF when you know its password."""
from __future__ import annotations

from pathlib import Path

from smallapps_win.pdf import is_encrypted, open_pdf, save
from smallapps_win.spec import fail


def unlock(src: Path, out: Path, password: str) -> Path:
    from pypdf import PdfWriter

    if not is_encrypted(src):
        fail(f"{src.name} has no password. Nothing to remove.")
    r = open_pdf(src, password or None)
    w = PdfWriter(clone_from=r)
    return save(w, out)
