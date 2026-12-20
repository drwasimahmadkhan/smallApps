from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 17)


def form(book, **kw):
    v = {i.id: i.value for i in app.SPEC["inputs"]}
    v.update(book=str(book), **kw)
    return v


def run(book, **kw):
    return core.run(form(book, **kw), TODAY)


def add(book, **kw):
    return run(book, action=core.ADD, **kw)


def upd(book, **kw):
    return run(book, action=core.CHANGE, **kw)


@pytest.fixture
def book(tmp_path):
    b = tmp_path / "listings.csv"
    add(b, title="10 marla house near park", type="House", purpose="Sale", city="Lahore", area="DHA Phase 6",
        size="10", unit="Marla", bedrooms="5", bathrooms="6", price="2.5 crore", contact="Mr Tariq 0300-1234567",
        date="01-11-2026")
    add(b, title="2 bed flat", type="Flat", purpose="Rent", city="Islamabad", area="G-11/2", size="1,200",
        unit="Sq ft", bedrooms="2", price="Rs 85,000/-", date="10-11-2026")
    add(b, title="Corner plot", type="Plot", purpose="Sale", city="Karachi", area="Bahria Town", size="1",
        unit="Kanal", price="1 crore 20 lakh", date="15-11-2026")
    upd(b, listing="L-001", price="2 crore 40 lakh", status="Under offer", date="01-12-2026")
    upd(b, listing="2", status="Rented", date="05-12-2026")
    upd(b, listing="l-001", status="Sold", date="10-12-2026")
    return b


def test_prices_the_pakistani_way():
    assert core.price("2.5 crore") == 25_000_000 and core.price("85 lakh") == 8_500_000
    assert core.price("1 crore 20 lakh") == 12_000_000 and core.price("1.5 cr") == 15_000_000
    assert core.price("2,50,00,000") == 25_000_000 and core.price("Rs 45,000/-") == 45_000
    assert core.words(24_000_000) == "2.4 crore" and core.words(8_500_000) == "85 lakh"
    assert core.words(25_550_000) == "about 2.56 crore" and core.words(99_999) == ""
    assert core.show_price(85_000, "Rent") == "Rs 85,000 a month"


def test_listings_status_and_totals_worked_by_hand(book):
    res = run(book)                                       # active listings only
    items = dict(res.items)
    assert items["Listings shown"] == "1 of 3"
    assert items["Active for sale"] == "1 worth Rs 12,000,000 (1.2 crore)"
    # L-001 listed 1 Nov, sold 10 Dec = 39 days; L-002 listed 10 Nov, rented 5 Dec = 25 days; (39 + 25) / 2 = 32
    assert items["Sold or rented"] == "2, 32 days on average"
    assert res.rows == [["L-003", "Corner plot", "Plot", "Sale", "Bahria Town, Karachi", "1 kanal", "-",
                         "Rs 12,000,000 (1.2 crore)", "Rs 12,000,000 per kanal", "Available", "15-Nov-2026", 32]]
    allr = run(book, which="All").rows
    assert [r[0] for r in allr] == ["L-003", "L-001", "L-002"]          # Available, Sold, Rented
    assert allr[1][7:12] == ["Rs 24,000,000 (2.4 crore)", "Rs 2,400,000 per marla", "Sold", "01-Nov-2026", 39]
    assert allr[2][8] == "Rs 71 per Sq ft"                              # 85,000 / 1,200 = 70.83
    assert [r[0] for r in run(book, which="All", **{"for": core.FOR_RENT}).rows] == ["L-002"]
    assert [r[0] for r in run(book, which="All", max_price="1.5 crore").rows] == ["L-003", "L-002"]
    assert [r[0] for r in run(book, which="All", find="dha", min_beds="4").rows] == ["L-001"]


def test_history_and_the_book_file(book):
    res = run(book, action=core.HISTORY, listing="L-001")
    assert [r[2] for r in res.rows] == [
        "Listed: Rs 25,000,000 (2.5 crore), Available",
        "Price Rs 25,000,000 (2.5 crore) \u2192 Rs 24,000,000 (2.4 crore); Status Available \u2192 Under offer",
        "Status Under offer \u2192 Sold"]
    assert dict(res.items)["Listed"] == "01-Nov-2026 (39 days until sold)"
    lines = book.read_text(encoding="utf-8-sig").splitlines()
    assert lines[0] == ",".join(core.COLUMNS) and len(lines) == 7
    assert lines[4] == "01-Dec-2026,L-001,Update,,,,,,,,,,24000000,Under offer,,"   # only what changed


def test_wrong_input_is_refused_and_the_book_is_unchanged(book):
    before = book.read_bytes()
    with pytest.raises(InputError, match="no listing L-009"):
        upd(book, listing="L-009", status="Sold")
    with pytest.raises(InputError, match="Nothing to change"):
        upd(book, listing="L-003")
    with pytest.raises(InputError, match="already has these details"):
        upd(book, listing="L-003", status="Available")
    with pytest.raises(InputError, match="for sale cannot be Rented"):
        upd(book, listing="L-003", status="Rented")
    with pytest.raises(InputError, match="cannot be dated before"):
        upd(book, listing="L-003", price="1 crore", date="01-11-2026")
    with pytest.raises(InputError, match="leading \\+"):
        upd(book, listing="L-003", contact="+92 300 1234567")
    with pytest.raises(InputError, match="already an active listing"):
        add(book, title="corner plot", type="Plot", purpose="Sale", city="karachi", size="1", unit="Kanal", price="1 crore")
    with pytest.raises(InputError, match="Choose the type"):
        add(book, title="Shop", purpose="Sale", city="Multan", size="200", unit="Sq ft", price="50 lakh")
    with pytest.raises(InputError, match="Enter a valid number for Price"):
        add(book, title="Shop", type="Shop", purpose="Sale", city="Multan", size="200", unit="Sq ft", price="fifty")
    with pytest.raises(InputError, match="Size must be more than 0"):
        add(book, title="Shop", type="Shop", purpose="Sale", city="Multan", size="0", unit="Sq ft", price="50 lakh")
    with pytest.raises(InputError, match="in the future"):
        upd(book, listing="L-003", status="Under offer", date="18-12-2026")
    with pytest.raises(InputError, match="Excel file"):
        run(book.with_suffix(".xlsx"))
    assert book.read_bytes() == before


def test_a_book_broken_in_excel_names_the_row(tmp_path):
    b = tmp_path / "edited.csv"
    b.write_text(",".join(core.COLUMNS) + "\n15-11-2026,L-001,Update,,,,,,,,,,,Sold,,\n", encoding="utf-8")
    with pytest.raises(InputError, match="Row 2 of the book: there is no earlier new-listing row for L-001"):
        run(b)
