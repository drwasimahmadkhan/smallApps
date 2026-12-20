import random
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import pytest
from pypdf import PdfReader

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
NOW = datetime(2026, 12, 26, 19, 45, 10)


def form(tmp_path, **kw):
    v = {i.id: i.value for i in app.SPEC["inputs"]}
    v.update({"list_file": str(tmp_path / "tickets.csv"), "count": "12", "out": ""})
    v.update(kw)
    return v


def make(tmp_path, seed=7, **kw):
    return app.run(form(tmp_path, **kw), NOW, random.Random(seed).choice)


def scan_qr(ops, w, h) -> str:
    img = cv2.copyMakeBorder(np.array(core.render(ops, w, h, dpi=200)), 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255)
    for det in (cv2.QRCodeDetectorAruco(), cv2.QRCodeDetector()):   # two readers, as phones differ too
        text = det.detectAndDecode(img)[0]
        if text:
            return text
    return ""


def test_make_numbered_tickets_and_qr_scans(tmp_path):
    r = make(tmp_path)
    items = dict(r.items)
    # 12 tickets at 10 a page = 2 pages; numbers padded to 3 digits
    assert items["Tickets made"] == "12" and items["Pages"] == "2" and items["Numbers"] == "QN26-001 to QN26-012"
    pdf = tmp_path / "Annual Qawwali Night tickets.pdf"
    assert len(PdfReader(str(pdf)).pages) == 2
    page1 = PdfReader(str(pdf)).pages[0].extract_text()
    assert "QN26-010" in page1 and "QN26-011" not in page1 and "Rs 1,500" in page1
    codes = [row[1] for row in r.rows]
    assert len(set(codes)) == 12 and all(len(c) == 8 and set(c) <= set(core.ALPHABET) for c in codes)
    listed = core._read(tmp_path / "tickets.csv", core.LIST_COLUMNS)
    assert [t["Ticket"] for t in listed][:2] == ["QN26-001", "QN26-002"] and listed[0]["Code"] == codes[0]
    assert listed[0]["Price"] == "1500" and listed[0]["Made"] == "26-12-2026 19:45"
    t = dict(listed[0], _price=150000)
    info = {"event": "Annual Qawwali Night", "when": "Sat", "venue": "", "org": ""}
    assert scan_qr(core.ticket_ops(t, info, 105, 59.4, 0), 105, 59.4) == f"QN26-001|{codes[0]}"


def test_door_admits_once_and_catches_fakes(tmp_path):
    r = make(tmp_path, count="3")
    code = r.rows[1][1]
    lst = str(tmp_path / "tickets.csv")
    door = {"action": core.CHECK, "list_file": lst}
    ok = app.run(dict(door, scan=f"QN26-002|{code}"), NOW)
    assert dict(ok.items)["Result"] == "VALID - admit" and dict(ok.items)["Ticket"] == "QN26-002"
    assert dict(ok.items)["Admitted so far"] == "1 of 3"
    typed = f"{code[:4].lower()} {code[4:].lower()}"          # typed by hand, in lower case with a space
    again = app.run(dict(door, scan=typed), datetime(2026, 12, 26, 20, 5))
    assert dict(again.items)["Result"] == "ALREADY USED - do not admit" and "26-12-2026 19:45:10" in again.note
    fake = app.run(dict(door, scan="ABCD2345"), NOW)
    assert dict(fake.items)["Result"] == "NOT VALID - do not admit"
    altered = app.run(dict(door, scan=f"QN26-003|{code}"), NOW)
    assert dict(altered.items)["Result"] == "NOT VALID - do not admit" and "does not match" in altered.note
    with pytest.raises(InputError, match="is a ticket number"):
        app.run(dict(door, scan="qn26-001"), NOW)
    log = core._read(tmp_path / "tickets door log.csv", core.LOG_COLUMNS)
    assert [x["Result"] for x in log] == ["ADMITTED", "ALREADY USED", "NOT VALID"]


def test_more_tickets_continue_numbers_and_stub_layout(tmp_path):
    make(tmp_path)
    with pytest.raises(InputError, match="Start at 13"):
        make(tmp_path, first="10", count="5", seed=8)
    r = make(tmp_path, first="13", count="5", seed=8, layout=app.LAYOUT_NAMES[2], kind="VIP", price="0")
    assert r.rows[0][:1] == ["QN26-013"] and r.rows[0][3] == "Free"
    assert dict(r.items)["Pages"] == "2"   # 4 tickets with a stub a page: 5 tickets need 2 pages
    assert len(core._read(tmp_path / "tickets.csv", core.LIST_COLUMNS)) == 17
    text = PdfReader(str(tmp_path / "Annual Qawwali Night tickets (2).pdf")).pages[0].extract_text()
    assert "Organiser's stub" in text and "VIP" in text
    assert core.ticket_numbers("A-", 8, 3) == ["A-008", "A-009", "A-010"]
    assert core.ticket_numbers("A-", 999, 2) == ["A-0999", "A-1000"]   # same width so they sort in order


def test_bad_input_refused(tmp_path):
    with pytest.raises(InputError, match="How many tickets"):
        make(tmp_path, count="0")
    with pytest.raises(InputError, match="How many tickets"):
        make(tmp_path, count="lots")
    with pytest.raises(InputError, match="at most 2000"):
        make(tmp_path, count="5000")
    with pytest.raises(InputError, match="prefix"):
        make(tmp_path, prefix="QN 26/")
    with pytest.raises(InputError, match="Price"):
        make(tmp_path, price="fifteen hundred")
    with pytest.raises(InputError, match="English letters"):
        make(tmp_path, event="\u0642\u0648\u0627\u0644\u06cc \u0631\u0627\u062a")
    with pytest.raises(InputError, match="ending in .csv"):
        make(tmp_path, list_file=str(tmp_path / "tickets.xlsx"))
    with pytest.raises(InputError, match="Make the tickets first"):
        app.run({"action": core.CHECK, "list_file": str(tmp_path / "none.csv"), "scan": "ABCD2345"}, NOW)
    assert not list(tmp_path.glob("*.pdf"))


def test_pdf_removed_when_the_list_cannot_be_written(tmp_path, monkeypatch):
    def broken(*a, **k):
        raise InputError("tickets.csv is open in another program (such as Excel). Close it and try again.")
    monkeypatch.setattr(core, "_append", broken)
    with pytest.raises(InputError, match="open in another program"):
        make(tmp_path)
    assert not list(tmp_path.glob("*.pdf")) and not (tmp_path / "tickets.csv").exists()
