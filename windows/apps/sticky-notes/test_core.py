import csv
import json
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def t(h, m):
    return Tick.at(datetime(2026, 12, 17, h, m))


def book(tmp_path, notes):
    p = tmp_path / "notes.json"
    p.write_text(json.dumps({"version": 1, "notes": notes}), encoding="utf-8")
    return p


NOTES = [{"text": "Milk, eggs, atta\nfrom the corner shop", "created": "2026-12-10T09:00", "updated": "2026-12-16T18:00"},
         {"text": "Call the plumber about the geyser", "created": "2026-12-12T10:00", "updated": "2026-12-12T10:00"},
         {"text": "Electricity bill due 20 Dec, LESCO", "created": "2026-12-01T08:00", "updated": "2026-12-17T07:30"}]


def test_search_all_words_any_case_and_sort(tmp_path):
    p = book(tmp_path, NOTES)
    r = core.find("", str(p), "Last edited first", "")
    assert [row[1] for row in r.rows] == ["Electricity bill due 20 Dec, LESCO", "Milk, eggs, atta",
                                          "Call the plumber about the geyser"]
    assert r.items[0] == ("Notes found", "3 of 3")
    r = core.find("SHOP milk", str(p), "Oldest first", "")
    assert [row[1] for row in r.rows] == ["Milk, eggs, atta"] and r.rows[0][3] == "37"   # 16 + newline + 20 characters
    assert [row[1] for row in core.find("", str(p), "A to Z", "").rows][0].startswith("Call")
    assert core.find("plumber bill", str(p), "A to Z", "").rows == []   # both words must be in one note


def test_export_txt_and_csv_never_replaces(tmp_path):
    p = book(tmp_path, NOTES)
    r = core.find("bill", str(p), "Oldest first", str(tmp_path / "out"))
    out = tmp_path / "out.txt"
    assert r.items[3] == ("Exported to", str(out))
    assert out.read_text(encoding="utf-8") == "2026-12-17 07:30\nElectricity bill due 20 Dec, LESCO\n"
    again = core.find("bill", str(p), "Oldest first", str(out))
    assert again.items[3] == ("Exported to", str(tmp_path / "out (2).txt"))
    assert out.read_text(encoding="utf-8").startswith("2026-12-17 07:30")       # first file untouched
    (tmp_path / "f").mkdir()
    fp = book(tmp_path / "f", [{"text": "=HYPERLINK(\"x\")", "created": "2026-12-01T08:00", "updated": "2026-12-01T08:00"}])
    core.find("", str(fp), "A to Z", str(tmp_path / "notes.csv"))
    rows = list(csv.reader((tmp_path / "notes.csv").read_text(encoding="utf-8-sig").splitlines()))
    assert rows[0] == ["Created", "Last edited", "Note"]
    assert rows[1][2] == "'=HYPERLINK(\"x\")"     # a formula is shown as text, never run by Excel


def test_bad_files_and_input_are_refused(tmp_path):
    with pytest.raises(InputError, match="File not found"):
        core.find("", str(tmp_path / "missing.json"), "A to Z", "")
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(InputError, match="not a Sticky Notes file"):
        core.find("", str(bad), "A to Z", "")
    assert bad.read_text(encoding="utf-8") == "{not json"      # searching never changes the file
    other = tmp_path / "other.json"
    other.write_text('{"notes": [1, 2]}', encoding="utf-8")
    with pytest.raises(InputError, match="not a Sticky Notes file"):
        core.find("", str(other), "A to Z", "")
    p = book(tmp_path, NOTES)
    with pytest.raises(InputError, match="nothing to export"):
        core.find("zzz", str(p), "A to Z", str(tmp_path / "x.txt"))
    with pytest.raises(InputError, match="Folder not found"):
        core.find("", str(p), "A to Z", str(tmp_path / "no" / "x.txt"))


def test_note_window_types_switches_and_deletes():
    v = core.make_view({})
    v.restore({"version": 1, "notes": NOTES[:2] + ["junk"]}, from_form=False)
    d = v.render(t(9, 0))
    assert d.big == "Note 1 of 2" and d.text.startswith("Milk")    # the last edited note opens first
    assert d.lines[0] == "1 saved entry was not a note and left out."
    v.text_changed("Milk, eggs, atta, sugar", t(9, 5))
    assert v.notes[0]["updated"] == "2026-12-17T09:05"
    v.press("new", t(9, 6))
    assert v.render(t(9, 6)).big == "Note 3 of 3"
    assert v.press("new", t(9, 6)) == "This note is still empty: type in it."
    v.press("next", t(9, 7))                     # leaving an empty note drops it
    assert len(v.notes) == 2 and v.render(t(9, 7)).text == "Milk, eggs, atta, sugar"
    assert "Delete the note \"Milk, eggs, atta, sugar\"?" in v.confirm("delete")
    assert v.press("delete", t(9, 8)) == "Note deleted."
    assert v.state() == {"version": 1, "notes": [{"text": "Call the plumber about the geyser",
                                                   "created": "2026-12-12T10:00", "updated": "2026-12-12T10:00"}]}
    v.press("delete", t(9, 9))
    assert v.state() == {"version": 1, "notes": []} and v.render(t(9, 9)).big == "Note 1 of 1"
    with pytest.raises(InputError, match="up to 20,000"):
        v.text_changed("x" * 20_001, t(9, 10))


def test_saved_file_round_trip(tmp_path):
    from smallapps_win.live import load_json, save_json
    v = core.make_view({})
    v.restore(None, from_form=False)
    v.text_changed("Pay school fee by 10th", t(10, 0))
    path = tmp_path / "AppData" / "notes.json"
    save_json(path, v.state())
    data, warning = load_json(path)
    assert warning == ""
    w = core.make_view({})
    w.restore(data, from_form=False)
    assert w.render(t(10, 1)).text == "Pay school fee by 10th"
    r = core.find("fee", str(path), "Last edited first", "")
    assert r.rows[0][1:3] == ["Pay school fee by 10th", "2026-12-17 10:00"]
