"""Save an unprotected copy of your own PDF when you know its password."""
from __future__ import annotations

from pathlib import Path

from smallapps_win.pdf import is_encrypted, open_pdf, save
from smallapps_win.spec import InputError, fail


def limits(reader) -> list[str]:
    """Plain-language list of what the protection did not allow (read from the permission flags)."""
    from pypdf.constants import UserAccessPermissions as P

    try:
        flags = reader.user_access_permissions
    except Exception:  # noqa: BLE001
        return []
    if flags is None:
        return []
    out = []
    for flag, name in ((P.PRINT, "printing"), (P.EXTRACT, "copying text"), (P.MODIFY, "editing"),
                       (P.ADD_OR_MODIFY, "comments"), (P.FILL_FORM_FIELDS, "filling forms")):
        if not flags & flag:
            out.append(name)
    return out


def unlock(src: Path, out: Path, password: str) -> tuple[Path, str, list[str]]:
    """Returns (unlocked copy, which password opened it, limits that were removed)."""
    from pypdf import PasswordType, PdfReader, PdfWriter

    if not is_encrypted(src):
        fail(f"{src.name} has no password. Nothing to remove.")
    try:
        r = open_pdf(src, password or None)  # friendly errors for wrong or missing passwords
    except InputError:
        # a password copied from an email or chat often brings a space or line break with it
        if not password or password.strip() == password or not password.strip():
            raise
        password = password.strip()
        r = open_pdf(src, password)
    info = PdfReader(str(src))
    kind = info.decrypt(password or "")
    opened = {PasswordType.OWNER_PASSWORD: "owner password",
              PasswordType.USER_PASSWORD: "open password" if password else "no password needed (limits only)"}.get(
        kind, "password")
    w = PdfWriter(clone_from=r)
    return save(w, out), opened, limits(info)
