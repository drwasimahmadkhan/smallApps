from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import make_pdf, pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def locked(tmp_path, owner=None, user="pw123"):
    from pypdf import PdfReader, PdfWriter

    src = make_pdf(tmp_path / "plain.pdf", ["Hello", "World"])
    w = PdfWriter(clone_from=PdfReader(str(src)))
    w.encrypt(user_password=user, owner_password=owner, algorithm="AES-256")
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
