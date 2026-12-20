from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import make_pdf, pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def v(src, **kw):
    d = {"file": str(src), "password": "s3cret-Pass1", "confirm": "s3cret-Pass1", "owner": "",
         "print": True, "copy": False, "out": ""}
    d.update(kw)
    return d


def test_protect_and_open(tmp_path):
    from pypdf import PdfReader

    src = make_pdf(tmp_path / "a.pdf", ["Secret page"])
    r = app.compute(v(src))
    out = Path(r.items[0][1])
    rd = PdfReader(str(out))
    assert rd.is_encrypted and rd.decrypt("wrong") == 0
    assert pdf_texts(out, "s3cret-Pass1") == ["Secret page"]
    assert dict(r.items)["Password strength"] == "Strong"


def test_mismatch_and_short(tmp_path):
    src = make_pdf(tmp_path / "a.pdf", ["x"])
    with pytest.raises(InputError):
        app.compute(v(src, confirm="other"))
    with pytest.raises(InputError):
        app.compute(v(src, password="ab", confirm="ab"))


def test_strength():
    assert core.strength("abc") == "Weak"
    assert core.strength("abcdefg1") == "Fair"  # 8 characters, 2 kinds
    # a 28-character passphrase (small letters + spaces) is strong; 20 copies of one letter is not
    assert core.strength("correct horse battery staple") == "Strong"
    assert core.strength("a" * 20) == "Weak"
    assert core.strength("abcdefghijkl") == "Fair"  # 12 different small letters, 1 kind
    # Urdu letters have no capitals; 5 words with spaces (21 characters) are not "Weak"
    assert core.strength("میرا پاس ورڈ بہت لمبا") == "Strong"


def test_permissions(tmp_path):
    from pypdf import PdfReader
    from pypdf.constants import UserAccessPermissions as P

    src = make_pdf(tmp_path / "a.pdf", ["x"])
    r = app.compute(v(src, print=False, owner="owner-pw"))
    rd = PdfReader(r.items[0][1])
    rd.decrypt("s3cret-Pass1")
    flags = rd.user_access_permissions
    assert not flags & P.PRINT and not flags & P.EXTRACT and flags & P.EXTRACT_TEXT_AND_GRAPHICS


def test_limits_hold_without_owner_password(tmp_path):
    """With no owner password, opening with the open password must not grant owner rights."""
    from pypdf import PdfReader
    from pypdf import PasswordType
    from pypdf.constants import UserAccessPermissions as P

    src = make_pdf(tmp_path / "a.pdf", ["x"])
    r = app.compute(v(src, print=False, copy=False, owner=""))
    rd = PdfReader(r.items[0][1])
    assert rd.decrypt("s3cret-Pass1") == PasswordType.USER_PASSWORD  # not OWNER_PASSWORD
    assert not rd.user_access_permissions & P.PRINT
    assert dict(r.items)["Not allowed"] == "printing, copying text"


def test_owner_password_must_differ_and_locked_input(tmp_path):
    src = make_pdf(tmp_path / "a.pdf", ["x"])
    with pytest.raises(InputError, match="must be different"):
        app.compute(v(src, owner="s3cret-Pass1"))
    with pytest.raises(InputError, match="too long"):
        app.compute(v(src, password="é" * 70, confirm="é" * 70))  # 140 bytes
    r = app.compute(v(src))
    with pytest.raises(InputError, match="password protected"):
        app.compute(v(r.items[0][1]))
