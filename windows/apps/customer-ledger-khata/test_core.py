from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)
# Dates in the different ways people and Excel write them (all day first).
BOOK = """Date,Customer,Entry,Amount,Note
01-12-2026,Ali Raza,Credit sale (udhaar),"1,500",flour
2026-12-05,ali  raza,udhaar,800,ghee
10/12/2026,Ali Raza,Payment received,1000,cash
3-Dec-26,Sara Khan,credit,2000,
12-Dec-2026,Sara Khan,payment,2500,JazzCash
14.12.2026,Bilal,Credit sale (udhaar),300,
"""


def book(tmp_path, body=BOOK, name="khata.csv", encoding="utf-8"):
    p = tmp_path / name
    p.write_text(body, encoding=encoding, newline="")
    return p


def form(path, **kw):
    v = {"book": str(path), "action": core.SHOW, "customer": "", "kind": core.CREDIT, "amount": "", "date": "",
         "note": "", "older_than": ""}
    v.update(kw)
    return v


def test_all_customers_worked_by_hand(tmp_path):
    r = core.run(form(book(tmp_path)), TODAY)
    items = dict(r.items)
    # Ali 1500 + 800 - 1000 = 1300 owed; Bilal 300 owed; Sara 2000 - 2500 = 500 advance.
    assert items["Total to collect"] == "Rs 1,600"
    assert items["Customers who owe"] == "2 of 3"
    assert items["Advances held"] == "Rs 500"
    assert items["Entries in the book"] == "6"
    # The 1000 payment clears the oldest credit (1 Dec) first, leaving 500 of it: unpaid since 1 Dec = 15 days.
    assert r.rows[0] == ["Ali Raza", "Rs 2,300", "Rs 1,000", "Rs 1,300 owed", "01-Dec-2026", 15, "10-Dec-2026"]
    assert [row[0] for row in r.rows] == ["Ali Raza", "Bilal", "Sara Khan"]
    assert r.rows[2][3] == "Rs 500 advance" and r.rows[2][4] == ""
    # Only dues unpaid for 10 days or more: Bilal's is 2 days old, Sara owes nothing.
    r10 = core.run(form(book(tmp_path), older_than="10"), TODAY)
    assert [row[0] for row in r10.rows] == ["Ali Raza"]


def test_statement_with_running_balance(tmp_path):
    r = core.run(form(book(tmp_path), customer="ALI RAZA"), TODAY)
    assert r.items[0] == ("Ali Raza", "Rs 1,300 owed")
    assert [row[5] for row in r.rows] == ["Rs 1,500 owed", "Rs 2,300 owed", "Rs 1,300 owed"]
    assert dict(r.items)["Unpaid since"] == "01-Dec-2026 (15 days)"


def test_add_entries_create_and_extend_the_book(tmp_path):
    p = tmp_path / "new khata.csv"
    r = core.run(form(p, action=core.ADD, customer="Hina Noor", amount="Rs 1,250.50", date="15-12-2026",
                      note="sugar"), TODAY)
    assert "Added to row 2" in r.note
    assert p.read_bytes().startswith(b"\xef\xbb\xbfDate,Customer,Entry,Amount,Note\r\n")
    # Sara's 500 advance is used up by a new 700 credit: 200 owed, unpaid since that day.
    q = book(tmp_path)
    r = core.run(form(q, action=core.ADD, customer="sara khan", amount="700", date="16-12-2026"), TODAY)
    assert r.items[0] == ("Sara Khan", "Rs 200 owed")
    assert dict(r.items)["Unpaid since"] == "16-Dec-2026 (0 days)"
    assert q.read_text(encoding="utf-8").endswith("14.12.2026,Bilal,Credit sale (udhaar),300,\n"
                                                   "16-Dec-2026,sara khan,Credit sale (udhaar),700,\n")
    r = core.run(form(p, action=core.ADD, customer="Hina Noor", kind=core.PAYMENT, amount="250.50/-", date="16-12-2026"),
                 TODAY)
    assert r.items[0] == ("Hina Noor", "Rs 1,000 owed")
    assert p.read_text(encoding="utf-8-sig").splitlines()[1:] == [
        "15-Dec-2026,Hina Noor,Credit sale (udhaar),1250.50,sugar", "16-Dec-2026,Hina Noor,Payment received,250.50,"]


def test_bad_input_is_refused_with_a_friendly_message(tmp_path):
    p = book(tmp_path)
    with pytest.raises(InputError, match="valid number"):
        core.run(form(p, action=core.ADD, customer="Ali", amount="abc"), TODAY)
    with pytest.raises(InputError, match="at least 0"):
        core.run(form(p, action=core.ADD, customer="Ali", amount="-50"), TODAY)
    with pytest.raises(InputError, match="customer name"):
        core.run(form(p, action=core.ADD, amount="50"), TODAY)
    with pytest.raises(InputError, match="future"):
        core.run(form(p, action=core.ADD, customer="Ali", amount="50", date="17-12-2026"), TODAY)
    with pytest.raises(InputError, match="not a date"):
        core.run(form(p, action=core.ADD, customer="Ali", amount="50", date="31-02-2026"), TODAY)
    with pytest.raises(InputError, match="Did you mean Ali Raza"):
        core.run(form(p, customer="Ali Rza"), TODAY)
    with pytest.raises(InputError, match="no book"):
        core.run(form(tmp_path / "missing.csv"), TODAY)
    with pytest.raises(InputError, match="Excel file"):
        core.run(form(tmp_path / "khata.xlsx"), TODAY)
    with pytest.raises(InputError, match="at most"):
        core.run(form(p, action=core.ADD, customer="Ali", amount="10,000,000,000,000"), TODAY)
    with pytest.raises(InputError, match="valid number"):  # exponent forms are not plain amounts
        core.run(form(p, action=core.ADD, customer="Ali", amount="1e13"), TODAY)
    # nothing was written by any refused entry
    assert p.read_text(encoding="utf-8") == BOOK


def test_problems_in_the_file_name_the_row(tmp_path):
    with pytest.raises(InputError, match="Row 3 of the book: Enter a valid number for Amount"):
        core.run(form(book(tmp_path, BOOK.replace(",800,", ",eight hundred,"))), TODAY)
    with pytest.raises(InputError, match="Row 2 of the book: Entry \"loan\""):
        core.run(form(book(tmp_path, BOOK.replace("Credit sale (udhaar),\"1,500\"", "loan,1500"))), TODAY)
    with pytest.raises(InputError, match="no \"Customer\" column"):
        core.run(form(book(tmp_path, "Date,Name,Amount\n1-1-2026,A,5\n")), TODAY)


def test_excel_us_dates_semicolons_and_double_entries(tmp_path):
    # Saved by Excel on a US-style Windows: month first, ';' between cells.
    p = book(tmp_path, "Date;Customer;Entry;Amount;Note\r\n12/14/2026;Ali;Credit sale (udhaar);400;\r\n"
                       "12/05/2026;Ali;Credit sale (udhaar);100;\r\n")
    r = core.run(form(p, customer="Ali"), TODAY)
    assert [row[0] for row in r.rows] == ["05-Dec-2026", "14-Dec-2026"]
    core.run(form(p, action=core.ADD, customer="Ali", kind=core.PAYMENT, amount="100", date="16-12-2026"), TODAY)
    assert p.read_bytes().endswith(b"\r\n16-Dec-2026;Ali;Payment received;100;\r\n")
    # The same entry again straight away is refused (a double click), and the file is unchanged.
    before = p.read_bytes()
    with pytest.raises(InputError, match="same as the last row"):
        core.run(form(p, action=core.ADD, customer="Ali", kind=core.PAYMENT, amount="100", date="16-12-2026"), TODAY)
    assert p.read_bytes() == before


def test_spec_matches_inputs():
    ids = {i.id for i in app.SPEC["inputs"]}
    assert {"book", "action", "customer", "kind", "amount", "date", "note", "older_than"} == ids


def test_formula_like_notes_are_guarded_in_the_csv_and_read_back(tmp_path):
    import csv

    p = tmp_path / "new.csv"
    core.run(form(p, action=core.ADD, customer="Ali Raza", amount="1,200", date="15-12-2026",
                  note="-2 kg sugar returned"), TODAY)
    core.run(form(p, action=core.ADD, customer="Ali Raza", kind=core.PAYMENT, amount="200", date="16-12-2026",
                  note="- paid by JazzCash"), TODAY)
    cells = list(csv.reader(p.read_text(encoding="utf-8-sig").splitlines()))
    assert cells[1] == ["15-Dec-2026", "Ali Raza", core.CREDIT, "1200", "'-2 kg sugar returned"]
    assert cells[2][4] == "'- paid by JazzCash"            # Excel shows it as text, never runs it
    r = core.run(form(p, customer="Ali Raza"), TODAY)
    assert [row[2] for row in r.rows] == ["-2 kg sugar returned", "- paid by JazzCash"]  # read back as typed
    assert dict(r.items)["Ali Raza"] == "Rs 1,000 owed"     # 1,200 - 200 by hand


def test_an_unrelated_csv_is_refused_in_plain_words(tmp_path):
    p = book(tmp_path, "Txn ID,Narration,Debit,Credit\n1,ATM,500,\n", name="statement.csv")
    with pytest.raises(InputError, match="does not look like a book made by this app") as e:
        core.run(form(p), TODAY)
    assert "type a new file name to start a new book" in str(e.value)
    assert "Date, Customer, Entry, Amount, Note" in str(e.value)


@pytest.mark.parametrize("note, stored", [
    ("+92 300 1234567", "'+92 300 1234567"),   # a phone number note: accepted now, kept as text in Excel
    ("=SUM(A1:A3)", "'=SUM(A1:A3)"),           # would run in Excel: stored with a leading '
    ("@Ali call back", "'@Ali call back"),
    ("+92300", "+92300"),                      # a plain number stays a number
])
def test_text_starting_with_formula_signs_is_accepted_and_reads_back_as_typed(tmp_path, note, stored):
    import csv

    p = tmp_path / "new.csv"
    core.run(form(p, action=core.ADD, customer="+Plus Mart", amount="8,400", date="15-12-2026", note=note), TODAY)
    cells = list(csv.reader(p.read_text(encoding="utf-8-sig").splitlines()))
    assert cells[1] == ["15-Dec-2026", "'+Plus Mart", core.CREDIT, "8400", stored]
    r = core.run(form(p, customer="+plus mart"), TODAY)
    assert [row[2] for row in r.rows] == [note]                 # the note comes back exactly as typed
    assert dict(r.items)["+Plus Mart"] == "Rs 8,400 owed"
