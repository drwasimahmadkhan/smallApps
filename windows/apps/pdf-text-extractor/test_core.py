from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import make_pdf, pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def test_extract_two(tmp_path):
    a = make_pdf(tmp_path / "a.pdf", ["Alpha one", "Alpha two"])
    b = make_pdf(tmp_path / "b.pdf", ["Beta"])
    (tmp_path / "a.txt").write_text("keep me")
    r = app.compute({"files": f"{a};{b}", "markers": True, "out": ""})
    assert dict(r.items) == {"Files": "2 of 2", "Pages": "3", "Words": "5"}  # Alpha one Alpha two Beta
    assert (tmp_path / "a.txt").read_text() == "keep me"
    txt = (tmp_path / "a (2).txt").read_text(encoding="utf-8")
    assert "--- Page 2 ---" in txt and "Alpha two" in txt
    assert (tmp_path / "b.txt").read_text(encoding="utf-8") == "--- Page 1 ---\nBeta\n"


def test_blank_page_note(tmp_path):
    a = make_pdf(tmp_path / "s.pdf", [""])
    r = app.compute({"files": str(a), "markers": False, "out": str(tmp_path / "out")})
    assert "scanned" in r.note and (tmp_path / "out" / "s.txt").exists()


def test_not_pdf(tmp_path):
    bad = tmp_path / "x.pdf"
    bad.write_text("not a pdf")
    with pytest.raises(InputError):
        app.compute({"files": str(bad), "markers": True, "out": ""})


def test_bad_file_skipped_others_extracted(tmp_path):
    good = make_pdf(tmp_path / "good.pdf", ["Hello world"])
    bad = tmp_path / "bad.pdf"
    bad.write_text("not a pdf")
    r = app.compute({"files": f"{bad};{good}", "markers": False, "out": ""})
    assert r.items[0] == ("Files", "1 of 2")
    assert r.rows[0][1].startswith("Skipped: bad.pdf could not be read")
    assert (tmp_path / "good.txt").read_text(encoding="utf-8") == "Hello world\n"


def test_password_and_layout(tmp_path):
    from pypdf import PdfWriter

    src = make_pdf(tmp_path / "p.pdf", ["Locked text"])
    w = PdfWriter(clone_from=str(src))
    w.encrypt("pw-1234", algorithm="AES-256")
    with open(tmp_path / "locked.pdf", "wb") as f:
        w.write(f)
    with pytest.raises(InputError, match="password protected"):
        app.compute({"files": str(tmp_path / "locked.pdf"), "markers": False, "out": ""})
    with pytest.raises(InputError, match="not correct"):
        app.compute({"files": str(tmp_path / "locked.pdf"), "markers": False, "password": "x", "out": ""})
    r = app.compute({"files": str(tmp_path / "locked.pdf"), "markers": False, "password": "pw-1234",
                     "layout": True, "out": str(tmp_path / "o")})
    assert "Locked text" in (tmp_path / "o" / "locked.txt").read_text(encoding="utf-8")
    assert r.items[2] == ("Words", "2")


def test_out_is_a_file(tmp_path):
    a = make_pdf(tmp_path / "a.pdf", ["x"])
    (tmp_path / "f").write_text("x")
    with pytest.raises(InputError, match="is a file"):
        app.compute({"files": str(a), "markers": True, "out": str(tmp_path / "f")})


def test_unreadable_page_and_odd_characters(tmp_path, monkeypatch):
    """Page 2's text cannot be read: it is counted as unreadable, not as a scan; a lone surrogate from a broken
    font map (page 1) is saved as '?' instead of crashing the save."""
    from pypdf import PageObject

    src = make_pdf(tmp_path / "d.pdf", ["One", "Two", ""])
    real = PageObject.extract_text

    def fake(self, *a, **kw):
        text = real(self, *a, **kw)
        if text.strip() == "Two":
            raise KeyError("/Font")
        return "A\ud800B" if text.strip() == "One" else text

    monkeypatch.setattr(PageObject, "extract_text", fake)
    r = app.compute({"files": str(src), "markers": True, "out": ""})
    body = (tmp_path / "d.txt").read_text(encoding="utf-8")
    assert body == "--- Page 1 ---\nA?B\n\n--- Page 2 ---\n\n\n--- Page 3 ---\n"
    assert r.rows[0][2:] == [3, 1]  # 3 pages, only page 3 is blank (a likely scan)
    assert "1 page(s) had no text" in r.note and "text of 1 page(s) could not be read" in r.note
    assert not list(tmp_path.glob("*.part"))


def test_save_folder_that_cannot_be_made(tmp_path):
    a = make_pdf(tmp_path / "a.pdf", ["x"])
    (tmp_path / "f").write_text("x")
    with pytest.raises(InputError, match="Cannot"):
        app.compute({"files": str(a), "markers": True, "out": str(tmp_path / "f" / "sub")})
    with pytest.raises(InputError, match="full path"):
        app.compute({"files": str(a), "markers": True, "out": "relative-folder"})
