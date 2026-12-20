"""Encrypt a PDF with AES-256 and an open password."""
from __future__ import annotations

from pathlib import Path

from smallapps_win.pdf import open_pdf, save
from smallapps_win.spec import fail


def strength(pw: str) -> str:
    """Rough guide. Kinds: small letters, capitals, digits, symbols/spaces, and letters of scripts without case
    (Urdu, Arabic, Hindi...). A long passphrase of everyday words is strong even with only two kinds; a long run of
    one repeated character is not."""
    kinds = sum(any(f(c) for c in pw) for f in (str.islower, str.isupper, str.isdigit, lambda c: not c.isalnum(),
                                                 lambda c: c.isalpha() and not c.islower() and not c.isupper()))
    distinct = len(set(pw))
    if (len(pw) >= 12 and kinds >= 3 and distinct >= 6) or (len(pw) >= 16 and kinds >= 2 and distinct >= 8):
        return "Strong"
    if (len(pw) >= 8 and kinds >= 2 and distinct >= 4) or (len(pw) >= 12 and distinct >= 6):
        return "Fair"
    return "Weak"


def protect(src: Path, out: Path, password: str, owner: str = "", allow_print: bool = True,
            allow_copy: bool = False) -> Path:
    """Encrypt with AES-256.

    Print/copy limits only hold if the owner password differs from the open password (a reader
    opened with the owner password may do anything). So when no owner password is given, a long
    random one is used: the limits are then fixed for this copy."""
    import secrets

    from pypdf import PdfWriter
    from pypdf.constants import UserAccessPermissions as P

    if len(password) < 4:
        fail("Use a password of at least 4 characters (12 or more is much safer).")
    if len(password.encode("utf-8")) > 127:
        fail("The password is too long (PDF passwords are limited to 127 bytes).")
    if owner and owner == password:
        fail("The owner password must be different from the open password, or the limits would not apply.")
    owner = owner or secrets.token_urlsafe(24)
    r = open_pdf(src)
    w = PdfWriter(clone_from=r)
    perms = P.FILL_FORM_FIELDS | P.EXTRACT_TEXT_AND_GRAPHICS  # forms and screen readers stay usable
    for m in P:  # reserved bits that the PDF standard wants set
        if m.name.startswith("R") and m.name not in ("R1", "R2"):
            perms |= m
    if allow_print:
        perms |= P.PRINT | P.PRINT_TO_REPRESENTATION
    if allow_copy:
        perms |= P.EXTRACT
    try:
        w.encrypt(user_password=password, owner_password=owner, algorithm="AES-256",
                  permissions_flag=perms)
    except ImportError:
        fail("AES encryption needs the 'cryptography' package. Run: pip install -r requirements.txt")
    return save(w, out)
