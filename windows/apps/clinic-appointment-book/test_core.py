from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)


def form(path, **kw):
    v = {"book": str(path), "action": core.DAY, "date": "", "time": "", "patient": "", "phone": "", "note": "",
         "opens": "5:00 PM", "closes": "7:00 PM", "slot": "20"}
    v.update(kw)
    return v


def booked_day(tmp_path):
    p = tmp_path / "clinic.csv"
    for who, t, ph in (("Ali Raza", "5 pm", "0300-1234567"), ("Sara", "17:20", ""), ("Bilal", "6:00 p.m.", ""),
                       ("Hina", "18:40", "0321-7654321")):
        core.run(form(p, action=core.BOOK, date="18-12-2026", time=t, patient=who, phone=ph), TODAY)
    core.run(form(p, action=core.CANCEL, date="18-12-2026", patient="sara"), TODAY)
    return p


def test_times_are_read_the_ways_people_write_them():
    assert core.parse_time("6:30 PM") == 18 * 60 + 30
    assert core.parse_time("6.30pm") == 18 * 60 + 30
    assert core.parse_time("12 am") == 0 and core.parse_time("12:15 pm") == 12 * 60 + 15
    assert core.parse_time("0930") == 9 * 60 + 30
    assert core.show_time(18 * 60 + 5) == "6:05 PM" and core.show_time(0) == "12:00 AM"
    for bad in ("25:00", "6:75", "13 pm", "soon"):
        with pytest.raises(InputError):
            core.parse_time(bad)


def test_day_view_and_free_slots_worked_by_hand(tmp_path):
    p = booked_day(tmp_path)
    r = core.run(form(p, date="18-12-2026"), TODAY)
    items = dict(r.items)
    # 5-7 PM in 20-minute slots: 5:00 5:20 5:40 6:00 6:20 6:40. Taken: 5:00 Ali, 6:00 Bilal, 6:40 Hina
    # (Sara's 5:20 was cancelled, which frees it).
    assert items["Free 20-minute slots"] == "3: 5:20 PM, 5:40 PM, 6:20 PM"
    assert items["Appointments"] == "3 (0 seen, 0 no-show, 3 waiting)" and items["Cancelled"] == "1"
    assert [row[:2] + row[3:4] for row in r.rows] == [["5:00 PM", "Ali Raza", "Booked"], ["5:20 PM", "Sara", "Cancelled"],
                                                     ["6:00 PM", "Bilal", "Booked"], ["6:40 PM", "Hina", "Booked"]]
    assert p.read_text(encoding="utf-8-sig").splitlines()[1] == "18-Dec-2026,17:00,Ali Raza,0300-1234567,Booked,"


def test_clashes_hours_and_status_rules(tmp_path):
    p = booked_day(tmp_path)
    before = p.read_bytes()
    with pytest.raises(InputError, match="clashes with Ali Raza at 5:00 PM. The nearest free slot is 5:20 PM"):
        core.run(form(p, action=core.BOOK, date="18-12-2026", time="5:10 pm", patient="Zain"), TODAY)
    with pytest.raises(InputError, match="outside clinic hours"):
        core.run(form(p, action=core.BOOK, date="18-12-2026", time="6:50 pm", patient="Zain"), TODAY)
    with pytest.raises(InputError, match="already has an appointment on 18-Dec-2026 at 6:00 PM"):
        core.run(form(p, action=core.BOOK, date="18-12-2026", time="5:40 pm", patient="BILAL"), TODAY)
    with pytest.raises(InputError, match="has not come yet"):
        core.run(form(p, action=core.MARK_SEEN, date="18-12-2026", patient="Bilal"), TODAY)
    with pytest.raises(InputError, match="already passed"):
        core.run(form(p, action=core.BOOK, date="15-12-2026", time="5:40 pm", patient="Zain"), TODAY)
    with pytest.raises(InputError, match="Did you mean Hina"):
        core.run(form(p, action=core.CANCEL, date="18-12-2026", patient="Heena"), TODAY)
    with pytest.raises(InputError, match="not a phone number"):
        core.run(form(p, action=core.BOOK, date="18-12-2026", time="5:40 pm", patient="Zain", phone="abc"), TODAY)
    with pytest.raises(InputError, match="after opening time"):
        core.run(form(p, closes="4 pm"), TODAY)
    with pytest.raises(InputError, match="valid number"):
        core.run(form(p, slot="half hour"), TODAY)
    assert p.read_bytes() == before
    # 5:20 PM is free again after Sara's cancellation, and exactly one slot after 5:00 PM is fine
    r = core.run(form(p, action=core.BOOK, date="18-12-2026", time="5:20 pm", patient="Zain"), TODAY)
    assert dict(r.items)["Free 20-minute slots"] == "2: 5:40 PM, 6:20 PM"


def test_seen_no_show_and_patient_history(tmp_path):
    p = tmp_path / "clinic.csv"
    core.run(form(p, action=core.BOOK, date="16-12-2026", time="5 pm", patient="Asad", phone="0333 1112223"), TODAY)
    core.run(form(p, action=core.BOOK, date="16-12-2026", time="5:20 pm", patient="Noor"), TODAY)
    core.run(form(p, action=core.MARK_NO_SHOW, patient="asad"), TODAY)
    r = core.run(form(p, action=core.MARK_SEEN, patient="Asad", note="came late"), TODAY)  # correction
    assert dict(r.items)["Appointments"] == "2 (1 seen, 0 no-show, 1 waiting)"
    with pytest.raises(InputError, match="cannot be cancelled"):
        core.run(form(p, action=core.CANCEL, patient="Asad"), TODAY)
    core.run(form(p, action=core.BOOK, date="23-12-2026", time="6 pm", patient="Asad"), TODAY)
    h = core.run(form(p, action=core.PATIENT, patient="+92 333 1112223"), TODAY)
    assert dict(h.items)["Visits seen"] == "1" and dict(h.items)["Next appointment"] == "23-Dec-2026 at 6:00 PM"
    assert h.rows[0] == ["16-Dec-2026", "5:00 PM", "Seen", "0333 1112223", "came late"]


def test_book_edited_in_excel_is_checked(tmp_path):
    p = tmp_path / "c.csv"
    p.write_text("Date,Time,Patient,Phone,Entry,Note\n18-12-2026,17:00,Ali,,Seen,\n", encoding="utf-8")
    with pytest.raises(InputError, match="Row 2 of the book: Ali has no appointment on 18-Dec-2026 to mark Seen"):
        core.run(form(p), TODAY)
    assert {i.id for i in app.SPEC["inputs"]} == {"book", "action", "date", "time", "patient", "phone", "note",
                                                  "opens", "closes", "slot"}
