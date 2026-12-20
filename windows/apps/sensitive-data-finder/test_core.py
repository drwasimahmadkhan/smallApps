import os
import zipfile
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import make_pdf

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

ALL = set(core.TYPES)
# Card numbers below are the networks' published test numbers (Luhn-valid, never real accounts);
# PK36SCBL0000001123456702 is the Pakistan example in the SWIFT IBAN registry.
NOTES = ("Customer card 4111 1111 1111 1111 exp 12/27\n"
         "CNIC 35202-1234567-1\n"
         "IBAN PK36SCBL0000001123456702\n"
         "Call 0300-1234567 or ali@example.pk\n"
         "Order no 4111111111111112 and invoice 2026-12-17\n")


def run(**kw):
    v = {"folder": "", "recursive": True, "files": "", "cards": True, "cnic": True, "iban": True,
         "phones": True, "emails": True, "all_files": False}
    v.update(kw)
    return app.compute(v)


def test_checks_worked_by_hand():
    # Luhn: 4111111111111111 -> 8 undoubled ones + 7 doubled ones (14) + doubled 4 (8) = 30, ends in 0
    assert core.luhn_ok("4111111111111111") and not core.luhn_ok("4111111111111112")
    assert core.card_brand("5500000000000004") == "Mastercard" and core.card_brand("378282246310005") == "American Express"
    assert core.card_brand("1234567890123456") is None
    assert core.iban_ok("PK36SCBL0000001123456702")
    assert not core.iban_ok("PK37SCBL0000001123456702")  # check digits changed
    assert not core.iban_ok("PK36SCBL000000112345670")   # Pakistani IBANs have 24 characters
    assert core.mask_card("4111111111111111") == "4111 ******** 1111"


def test_text_file_findings_masked_with_lines(tmp_path):
    f = tmp_path / "customers.txt"
    f.write_text(NOTES, encoding="utf-8")
    r = run(files=str(f))
    assert [row[1:] for row in r.rows] == [
        ["line 1", "Card number", "4111 ******** 1111 (Visa)"],
        ["line 2", "CNIC", "35202-*******-1"],
        ["line 3", "IBAN", "PK36****************6702"],
        ["line 4", "Mobile number", "0300*****567"],
        ["line 4", "E-mail address", "a***@example.pk"],
    ]  # the 4111...1112 order number fails the Luhn check, so it is not reported
    items = dict(r.items)
    assert items["Findings"] == "5" and items["Files with findings"] == "1 of 1"
    assert "1 card number" in items["By kind"] and "1 cnic" in items["By kind"]
    assert "4111 1111 1111 1111" not in str(r.rows)
    only_cards = run(files=str(f), cnic=False, iban=False, phones=False, emails=False)
    assert [row[2] for row in only_cards.rows] == ["Card number"]


def test_folder_with_word_pdf_utf16_and_links(tmp_path):
    root = tmp_path / "Office files"
    (root / "2026").mkdir(parents=True)
    with zipfile.ZipFile(root / "letter.docx", "w") as z:
        z.writestr("word/document.xml", '<w:document><w:body><w:p><w:r><w:t>Dear Sir,</w:t></w:r></w:p>'
                   '<w:p><w:r><w:t>Card 5500 0000 0000 0004 &amp; CNIC 4210112345671</w:t></w:r></w:p>'
                   '</w:body></w:document>')
    make_pdf(root / "2026" / "statement.pdf", ["Nothing here", "Amex 378282246310005"])
    (root / "2026" / "export.csv").write_bytes("Name,CNIC\nAli,61101-7654321-3\n".encode("utf-16"))
    (root / "photo.jpg").write_bytes(b"\xff\xd8 4111111111111111")  # not a document type: not read
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    (outside / "secret.txt").write_text("4111111111111111", encoding="utf-8")
    try:
        os.symlink(outside, root / "link to elsewhere", target_is_directory=True)
        linked = True
    except (OSError, NotImplementedError):
        linked = False  # Windows without the right to make links
    r = run(folder=str(root))
    got = {(row[0].replace("\\", "/"), row[1], row[3]) for row in r.rows}
    assert got == {("letter.docx", "line 2", "5500 ******** 0004 (Mastercard)"),
                   ("letter.docx", "line 2", "42101*******1 (no dashes, possible)"),
                   ("2026/statement.pdf", "page 2, line 1", "3782 ******* 0005 (American Express)"),
                   ("2026/export.csv", "line 2", "61101-*******-3")}
    assert dict(r.items)["Files with findings"] == "3 of 3"
    if linked:
        assert "Skipped 1 link(s)" in r.note
    r = run(folder=str(root), recursive=False)
    assert {row[0] for row in r.rows} == {"letter.docx"}


def test_unreadable_files_are_reported_not_fatal(tmp_path):
    good = tmp_path / "a.txt"
    good.write_text("mail me at sara.k@uni.edu.pk", encoding="utf-8")
    broken = tmp_path / "broken.docx"
    broken.write_bytes(b"this is not a zip")
    bad_pdf = tmp_path / "bad.pdf"
    bad_pdf.write_bytes(b"%PDF-1.4 nothing else")
    r = run(files=f"{good};{broken};{bad_pdf};{good}")
    assert dict(r.items)["Files that could not be read"] == "2"
    assert "broken.docx (not a readable Office file" in r.note and "bad.pdf" in r.note
    assert [row[3] for row in r.rows] == ["s***@uni.edu.pk"]  # the same file chosen twice is read once
    assert dict(r.items)["Files with findings"] == "1 of 3"


def test_bad_input_refused_with_friendly_message(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("x", encoding="utf-8")
    with pytest.raises(InputError, match="Tick at least one kind"):
        run(files=str(f), cards=False, cnic=False, iban=False, phones=False, emails=False)
    with pytest.raises(InputError, match="Choose files or a folder"):
        run()
    with pytest.raises(InputError, match="Folder not found"):
        run(folder=str(tmp_path / "missing"))
    with pytest.raises(InputError, match="File not found"):
        run(files=str(tmp_path / "gone.txt"))
    empty = tmp_path / "pictures"
    empty.mkdir()
    (empty / "x.png").write_bytes(b"\x89PNG")
    with pytest.raises(InputError, match="has documents in it"):
        run(folder=str(empty))
    assert core.find("", ALL) == []
