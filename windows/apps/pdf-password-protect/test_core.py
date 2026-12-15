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
    assert core.strength("abcdefg1") == "Fair"


def test_permissions(tmp_path):
    from pypdf import PdfReader
    from pypdf.constants import UserAccessPermissions as P

    src = make_pdf(tmp_path / "a.pdf", ["x"])
    r = app.compute(v(src, print=False, owner="owner-pw"))
    rd = PdfReader(r.items[0][1])
    rd.decrypt("s3cret-Pass1")
    flags = rd.user_access_permissions
    assert not flags & P.PRINT and not flags & P.EXTRACT and flags & P.EXTRACT_TEXT_AND_GRAPHICS
