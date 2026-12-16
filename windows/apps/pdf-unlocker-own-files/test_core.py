from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import make_pdf, pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def locked(tmp_path, owner=None, user="pw123", permissions=None):
    from pypdf import PdfReader, PdfWriter

    src = make_pdf(tmp_path / "plain.pdf", ["Hello", "World"])
    w = PdfWriter(clone_from=PdfReader(str(src)))
    kw = {"permissions_flag": permissions} if permissions is not None else {}
    w.encrypt(user_password=user, owner_password=owner, algorithm="AES-256", **kw)
    out = tmp_path / "locked.pdf"
    with open(out, "wb") as f:
        w.write(f)
    return out


def test_unlock(tmp_path):
    from pypdf import PdfReader

    r = app.compute({"file": str(locked(tmp_path)), "password": "pw123", "out": ""})
    out = Path(r.items[0][1])
    assert out.name == "locked unlocked.pdf" and not PdfReader(str(out)).is_encrypted
    assert pdf_texts(out) == ["Hello", "World"]


def test_wrong_password_and_plain(tmp_path):
    with pytest.raises(InputError, match="not correct"):
        app.compute({"file": str(locked(tmp_path)), "password": "nope", "out": ""})
    with pytest.raises(InputError, match="no password"):
        app.compute({"file": str(make_pdf(tmp_path / "p.pdf", ["x"])), "password": "", "out": ""})


def test_empty_user_password(tmp_path):
    from pypdf import PdfReader

    r = app.compute({"file": str(locked(tmp_path, owner="own", user="")), "password": "", "out": ""})
    assert not PdfReader(r.items[0][1]).is_encrypted
    assert r.items[1] == ("Opened with", "no password needed (limits only)")


def test_reports_opening_password_and_removed_limits(tmp_path):
    from pypdf.constants import UserAccessPermissions as P

    allowed = P.PRINT | P.FILL_FORM_FIELDS | P.ADD_OR_MODIFY | P.MODIFY  # copying not allowed
    src = locked(tmp_path, owner="boss-pw", user="pw123", permissions=allowed)
    r = app.compute({"file": str(src), "password": "pw123", "out": ""})
    assert r.items[1:] == [("Opened with", "open password"), ("Limits removed", "copying text")]
    r = app.compute({"file": str(src), "password": "boss-pw", "out": ""})
    assert r.items[1] == ("Opened with", "owner password")


def test_blank_password_refused(tmp_path):
    with pytest.raises(InputError, match="only spaces"):
        app.compute({"file": str(locked(tmp_path)), "password": "   ", "out": ""})
    with pytest.raises(InputError, match="password protected"):
        app.compute({"file": str(locked(tmp_path)), "password": "", "out": ""})
