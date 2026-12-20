from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

BANK = """Date,Description,Cheque no,Debit,Credit,Balance
01-12-2026,Opening balance,,,,"50,000.00"
03-12-2026,Cash deposit,,,"20,000.00","70,000.00"
05-12-2026,Clearing chq,001001,"15,000.00",,"55,000.00"
09-12-2026,Clearing chq,1002,"8,000.00",,"47,000.00"
15-12-2026,SMS and service charges,,350.00,,"46,650.00"
28-12-2026,Profit credited,,,"1,200.00","47,850.00"
"""
BOOK = """Date,Description,Cheque no,Receipt,Payment,Balance
01-12-2026,Opening balance,,,,50000
02-12-2026,Cash deposited,,20000,,70000
03-12-2026,Supplier A,1001,,15000,55000
04-12-2026,Shop rent,1002,,8000,47000
20-12-2026,Supplier B,1003,,12000,35000
30-12-2026,Cash deposited,,9000,,44000
"""


def files(tmp_path, bank=BANK, book=BOOK):
    a, b = tmp_path / "statement.csv", tmp_path / "book.csv"
    a.write_text(bank, encoding="utf-8")
    b.write_text(book, encoding="utf-8")
    return a, b


def form(a, b, **kw):
    v = {"bank": str(a), "book": str(b), "bank_balance": "", "book_balance": "", "days": "7", "view": core.VIEWS[0]}
    v.update(kw)
    return v


def test_reconciles_worked_by_hand(tmp_path):
    r = core.run(form(*files(tmp_path)))
    items = dict(r.items)
    # 47,850 + 9,000 in transit - 12,000 cheque 1003 = 44,850; 44,000 + 1,200 profit - 350 charges = 44,850.
    assert items["Result"] == "Reconciled: the adjusted balances agree"
    assert items["Balance as per bank statement"] == "Rs 47,850"
    assert items["+ Deposits not yet credited by the bank"] == "Rs 9,000"
    assert items["- Cheques issued not yet presented"] == "Rs 12,000"
    assert items["= Adjusted bank balance"] == items["= Adjusted book balance"] == "Rs 44,850"
    assert items["Matched"] == "3 of 5 book entries and 5 bank entries"
    assert [row[0] for row in r.rows] == ["Cheque not yet presented", "Deposit not yet credited",
                                          "Bank debit, enter in the book", "Bank credit, enter in the book"]
    assert r.rows[0][2:7] == [6, "20-Dec-2026", "Supplier B", "1003", "Rs 12,000"]


def test_days_apart_and_matched_pairs(tmp_path):
    a, b = files(tmp_path)
    pairs = core.run(form(a, b, view=core.VIEWS[1])).rows
    assert pairs[2] == ["04-Dec-2026", "Shop rent", "09-Dec-2026", "Clearing chq", "1002", "Out Rs 8,000", 5]
    assert pairs[1][4] == "1001"           # 001001 in the statement is cheque 1001
    # Allowing only 3 days, cheque 1002 (5 days) is left on both sides with a hint; still reconciled.
    r = core.run(form(a, b, days="3"))
    assert dict(r.items)["Result"].startswith("Reconciled")
    hints = {row[4]: row[7] for row in r.rows}
    assert hints["Shop rent"] == "Same amount in the bank on 09-Dec-2026"
    assert len(r.rows) == 6


def test_amount_column_overdraft_and_difference(tmp_path):
    bank = "Txn Date,Narration,Amount,Balance\n02/12/2026,Deposit,5000,3000 Dr\n04/12/2026,Chq 7,-2000,5000 Dr\n"
    book = "Date,Particulars,Cheque no,Debit,Credit\n02/12/2026,Cash in,,5000,\n03/12/2026,Supplier,7,,2500\n"
    a, b = files(tmp_path, bank, book)
    r = core.run(form(a, b, book_balance="-5500"))
    items = dict(r.items)
    assert items["Balance as per bank statement"] == "-Rs 5,000"     # the last balance, 5000 Dr = overdraft
    # Cheque 7 is 2,500 in the book but 2,000 in the bank: not matched, 500 unexplained.
    # Bank: -5,000 - 2,500 unpresented = -7,500. Book: -5,500 - 2,000 bank debit = -7,500.
    assert items["= Adjusted bank balance"] == "-Rs 7,500" and items["= Adjusted book balance"] == "-Rs 7,500"
    r = core.run(form(a, b, book_balance="-5000"))
    assert dict(r.items)["Result"] == "Not reconciled: Rs 500 is not explained"


def test_bad_input_is_refused(tmp_path):
    a, b = files(tmp_path)
    with pytest.raises(InputError, match="two different files"):
        core.run(form(a, a))
    bad = tmp_path / "nodate.csv"
    bad.write_text("Description,Debit,Credit\nx,1,\n", encoding="utf-8")
    with pytest.raises(InputError, match="no Date column"):
        core.run(form(bad, b))
    noamt = tmp_path / "noamt.csv"
    noamt.write_text("Date,Description\n01-12-2026,x\n", encoding="utf-8")
    with pytest.raises(InputError, match="needs Receipt and Payment"):
        core.run(form(a, noamt))
    both = tmp_path / "both.csv"
    both.write_text("Date,Debit,Credit\n01-12-2026,5,6\n", encoding="utf-8")
    with pytest.raises(InputError, match="both in and out"):
        core.run(form(both, b))
    with pytest.raises(InputError, match="Row 3 of book.csv: Enter a valid number"):
        core.run(form(*files(tmp_path, book=BOOK.replace("20000,,70000", "twenty,,70000"))))
    a, b = files(tmp_path)
    with pytest.raises(InputError, match="at most 90"):
        core.run(form(a, b, days="365"))
    with pytest.raises(InputError, match="PDF"):
        core.run(form(tmp_path / "statement.pdf", b))
    nobal = tmp_path / "nobal.csv"
    nobal.write_text("Date,Debit,Credit\n01-12-2026,5,\n", encoding="utf-8")
    with pytest.raises(InputError, match="has no Balance column"):
        core.run(form(nobal, b))
    assert app.SPEC["tagline"] == "Match bank statement to book"


def test_newest_first_statement_takes_the_closing_balance(tmp_path):
    # the same statement as BANK, as some banks' apps export it: newest row on top
    lines = BANK.strip().splitlines()
    newest_first = "\n".join([lines[0]] + lines[:0:-1]) + "\n"
    a, b = files(tmp_path, bank=newest_first)
    r = core.run(form(a, b))
    items = dict(r.items)
    assert items["Balance as per bank statement"] == "Rs 47,850"      # 28 Dec row, not the 50,000 opening line
    assert items["Result"] == "Reconciled: the adjusted balances agree"
    assert "bank balance is from row 2 of statement.csv (the file lists the newest entries first)" in r.note
    assert "book balance is from row 7 of book.csv." in r.note
    r = core.run(form(a, b, bank_balance="47,850.00 Cr"))        # a typed balance wins and is not explained
    assert "bank balance is from" not in r.note and dict(r.items)["= Adjusted bank balance"] == "Rs 44,850"
    with pytest.raises(InputError, match="Row 2 of statement.csv: Commas in Money in may only group"):
        core.run(form(*files(tmp_path, bank=newest_first.replace('"1,200.00"', '"1,2,00"'))))
