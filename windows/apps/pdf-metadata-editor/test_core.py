from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import make_pdf, pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def base(src, **kw):
    d = {"file": str(src), "mode": "Change filled boxes only", "title": "", "author": "", "subject": "",
         "keywords": "", "out": ""}
    d.update(kw)
    return d


def test_edit_and_keep(tmp_path):
    src = make_pdf(tmp_path / "a.pdf", ["x"])
    r = app.compute(base(src, title="Report", author="Ali"))
    out = Path(r.items[0][1])
    assert core.read_meta(out)["title"] == "Report"
    r2 = app.compute(base(out, subject="Q3"))
    m = core.read_meta(Path(r2.items[0][1]))
    assert m == {"title": "Report", "author": "Ali", "subject": "Q3", "keywords": ""}
    assert pdf_texts(Path(r2.items[0][1])) == ["x"]


def test_clear_and_show(tmp_path):
    src = make_pdf(tmp_path / "a.pdf", ["x"])
    out = Path(app.compute(base(src, title="T", author="A")).items[0][1])
    cleared = Path(app.compute(base(out, mode="Set exactly as typed (empty clears)", title="New")).items[0][1])
    assert core.read_meta(cleared) == {"title": "New", "author": "", "subject": "", "keywords": ""}
    shown = app.compute(base(cleared, mode="Only show current details"))
    assert dict(shown.items)["Author"] == "(empty)"


def with_xmp(tmp_path):
    from pypdf import PdfWriter
    from pypdf.xmp import XmpInformation

    src = make_pdf(tmp_path / "word.pdf", ["x"])
    w = PdfWriter(clone_from=str(src))
    x = XmpInformation.create()
    x.dc_title = {"x-default": "Old XMP title"}
    x.dc_creator = ["Old Author"]
    w.xmp_metadata = x
    w.add_metadata({"/Title": "Old XMP title", "/Author": "Old Author"})
    out = tmp_path / "xmp.pdf"
    with open(out, "wb") as f:
        w.write(f)
    return out


def test_xmp_updated_too(tmp_path):
    from pypdf import PdfReader

    src = with_xmp(tmp_path)
    r = app.compute(base(src, title="Annual Report", author="Sara Khan; Bilal"))
    rd = PdfReader(r.items[0][1])
    assert rd.metadata["/Title"] == "Annual Report"
    assert rd.xmp_metadata.dc_title == {"x-default": "Annual Report"}  # what Acrobat shows
    assert rd.xmp_metadata.dc_creator == ["Sara Khan", "Bilal"]
    assert r.items[1] == ("Fields changed", "2")


def test_xmp_only_values_are_shown(tmp_path):
    from pypdf import PdfWriter
    from pypdf.xmp import XmpInformation

    src = make_pdf(tmp_path / "a.pdf", ["x"])
    w = PdfWriter(clone_from=str(src))
    x = XmpInformation.create()
    x.dc_title = {"x-default": "Only in XMP"}
    w.xmp_metadata = x
    with open(tmp_path / "b.pdf", "wb") as f:
        w.write(f)
    shown = app.compute(base(tmp_path / "b.pdf", mode="Only show current details"))
    assert dict(shown.items)["Title"] == "Only in XMP"


def test_bad_inputs(tmp_path):
    src = make_pdf(tmp_path / "a.pdf", ["x"])
    with pytest.raises(InputError, match="at least one new value"):
        app.compute(base(src))
    with pytest.raises(InputError, match="too long"):
        app.compute(base(src, title="x" * 2001))
    with pytest.raises(InputError, match="what to do"):
        app.compute(base(src, mode="Delete"))


def test_restricted_pdf_is_reported(tmp_path):
    from pypdf import PdfWriter

    src = make_pdf(tmp_path / "a.pdf", ["x"])
    w = PdfWriter(clone_from=str(src))
    w.encrypt(user_password="", owner_password="owner-secret", permissions_flag=0)  # opens freely, no printing
    with open(tmp_path / "locked.pdf", "wb") as f:
        w.write(f)
    r = app.compute(base(tmp_path / "locked.pdf", title="Exam paper"))
    assert dict(r.items)["Restrictions"] == "removed in the copy" and "restrictions" in r.note
    assert core.read_meta(Path(r.items[0][1]))["title"] == "Exam paper"
    plain = app.compute(base(src, title="T"))
    assert dict(plain.items)["Restrictions"] == "none"
