from datetime import datetime
from pathlib import Path

import pytest
from pypdf import PdfReader

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

EXPERIENCE = """Accounts Officer | Habib Traders | 2022 - Present | Lahore
- Kept the general ledger and bank reconciliations for 3 branches
- Cut month-end closing from 10 days to 6

Junior Accountant | Al-Noor Textiles | 2020 - 2022
Handled supplier payments.
- Prepared monthly sales tax returns"""


def form(tmp_path, **kw):
    v = {"name": "Ayesha Khan", "headline": "Accountant (ACCA)", "phone": "0300-1234567",
         "email": "ayesha.khan@example.com", "city": "Lahore", "link": "", "summary": "Detail-minded accountant.",
         "experience": EXPERIENCE, "education": "B.Com | University of the Punjab | 2019\n- First division",
         "skills": "QuickBooks, Excel\nSales tax", "other": "Languages\n- Urdu, English, Punjabi",
         "page": "A4", "size": "Normal", "out": str(tmp_path / "cv.pdf")}
    v.update(kw)
    return v


def text_of(path):
    return "\n".join(p.extract_text() for p in PdfReader(str(path)).pages)


def test_form_is_read_into_sections():
    r = core.read_form(form(Path(".")))
    e = r.experience[0]
    assert (e.title, e.org, e.dates, e.place) == ("Accounts Officer", "Habib Traders", "2022 - Present", "Lahore")
    assert e.bullets == ["Kept the general ledger and bank reconciliations for 3 branches",
                         "Cut month-end closing from 10 days to 6"]
    assert r.experience[1].paras == ["Handled supplier payments."] and len(r.experience[1].bullets) == 1
    assert r.skills == ["QuickBooks", "Excel", "Sales tax"]
    assert r.contact == ["0300-1234567", "ayesha.khan@example.com", "Lahore"]
    assert r.other[0][0] == "Languages" and r.other[0][1].bullets == ["Urdu, English, Punjabi"]


def test_pdf_reads_back_in_order(tmp_path):
    res = app.compute(form(tmp_path))
    out = tmp_path / "cv.pdf"
    assert dict(res.items)["Pages"] == "1" and dict(res.items)["Saved as"] == str(out)
    rd = PdfReader(str(out))
    box = rd.pages[0].mediabox
    assert (round(float(box.width)), round(float(box.height))) == (595, 842)          # A4 in points
    text = text_of(out)
    order = ["Ayesha Khan", "Accountant (ACCA)", "ayesha.khan@example.com", "PROFILE", "EXPERIENCE",
             "Accounts Officer", "Habib Traders", "Junior Accountant", "EDUCATION", "B.Com", "SKILLS", "QuickBooks",
             "LANGUAGES", "Urdu, English, Punjabi"]
    at = [text.find(s) for s in order]
    assert -1 not in at and at == sorted(at)
    assert rd.metadata.title == "Ayesha Khan - Resume"
    res = app.compute(form(tmp_path))
    assert Path(dict(res.items)["Saved as"]).name == "cv (2).pdf"                     # never overwrites


def test_long_resume_breaks_pages_and_wraps():
    job = "Clerk | Office {n} | 2010\n" + "\n".join(f"- Task number {k} done with care and on time" for k in range(8))
    r = core.read_form(form(Path("."), experience="\n\n".join(job.format(n=i) for i in range(12))))
    L = core.lay_out(r, "Letter", "Normal")
    assert len(L.pages) >= 2 and (L.w, L.h) == (612.0, 792.0)
    data = core.pdf_bytes(L, "x", datetime(2026, 12, 17, 9, 0))
    assert data.startswith(b"%PDF-1.4") and b"/CreationDate (D:20261217090000)" in data
    assert f"page 1 of {len(L.pages)}".encode() in data
    # Helvetica widths (Adobe AFM): "Hi" at 10 pt = (722 + 222) / 100 = 9.44 pt
    assert core.width("Hi", "R", 10) == pytest.approx(9.44)
    lines = core.wrap("one two three four", "R", 10, core.width("one two", "R", 10))
    assert lines == ["one two", "three", "four"]
    assert core.wrap("x" * 30, "R", 10, 50) == ["x" * 10, "x" * 10, "x" * 10]   # 'x' is 500/1000 em: 10 fit in 50 pt


def test_bad_input_is_refused(tmp_path):
    with pytest.raises(InputError, match="full name"):
        app.compute(form(tmp_path, name="  "))
    with pytest.raises(InputError, match="email address"):
        app.compute(form(tmp_path, email="ayesha at gmail"))
    with pytest.raises(InputError, match="phone number"):
        app.compute(form(tmp_path, phone="call me"))
    with pytest.raises(InputError, match="Experience, line 2 has a character"):
        app.compute(form(tmp_path, experience="Teacher | School\n- \u0627\u0631\u062f\u0648 teacher"))
    with pytest.raises(InputError, match="more than four parts"):
        app.compute(form(tmp_path, experience="a | b | c | d | e"))
    with pytest.raises(InputError, match="at least one section"):
        app.compute(form(tmp_path, summary="", experience="", education="", skills="", other=""))
    with pytest.raises(InputError, match="nothing under it"):
        app.compute(form(tmp_path, other="Languages"))
    assert not list(tmp_path.glob("*.pdf"))                                     # nothing written on a refusal
