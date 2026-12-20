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


def test_copied_password_with_spaces_still_works(tmp_path):
    from pypdf import PdfReader

    r = app.compute({"file": str(locked(tmp_path, owner="boss-pw")), "password": " pw123\n", "out": ""})
    assert not PdfReader(r.items[0][1]).is_encrypted and r.items[1] == ("Opened with", "open password")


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


def test_never_replaces_and_adds_pdf_extension(tmp_path):
    from pypdf import PdfReader

    src = locked(tmp_path, user="pässwörd ۱۲۳")          # AES-256 takes any Unicode password
    first = Path(app.compute({"file": str(src), "password": "pässwörd ۱۲۳", "out": ""}).items[0][1])
    second = Path(app.compute({"file": str(src), "password": "pässwörd ۱۲۳", "out": ""}).items[0][1])
    assert first.name == "locked unlocked.pdf" and second.name == "locked unlocked (2).pdf"
    named = Path(app.compute({"file": str(src), "password": "pässwörd ۱۲۳",
                              "out": str(tmp_path / "for printing")}).items[0][1])
    assert named.name == "for printing.pdf" and len(PdfReader(str(named)).pages) == 2
    assert src.read_bytes()[:5] == b"%PDF-" and PdfReader(str(src)).is_encrypted   # the original is untouched


def test_damaged_or_wrong_files_are_refused(tmp_path):
    fake = tmp_path / "fake.pdf"
    fake.write_bytes(b"this is not a pdf at all")
    with pytest.raises(InputError, match="could not be read as a PDF"):
        app.compute({"file": str(fake), "password": "x", "out": ""})
    (tmp_path / "notes.txt").write_text("hello", encoding="utf-8")
    with pytest.raises(InputError, match="is not a PDF file"):
        app.compute({"file": str(tmp_path / "notes.txt"), "password": "x", "out": ""})
    with pytest.raises(InputError, match="File not found"):
        app.compute({"file": str(tmp_path / "missing.pdf"), "password": "x", "out": ""})
