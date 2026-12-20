from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))


def V(file, **kw):
    v = {"file": str(file), "hotkey": "Win+Shift+N", "action": core.RECENT, "words": "", "count": "20", "note": ""}
    v.update(kw)
    return v


def test_notes_are_added_with_date_and_time_and_listed_newest_first(tmp_path):
    f = tmp_path / "Quick notes.txt"
    core.run(V(f, action=core.ADD, note="Call Bilal about the invoice\n"), datetime(2026, 12, 17, 14, 5))
    res = core.run(V(f, action=core.ADD, note="Buy milk\r\nand bread"), datetime(2026, 12, 17, 15, 10, 59))
    assert dict(res.items)["Notes in the file"] == "2"
    assert f.read_bytes() == (b"--- 2026-12-17 14:05 ---\r\nCall Bilal about the invoice\r\n\r\n"
                              b"--- 2026-12-17 15:10 ---\r\nBuy milk\r\nand bread\r\n")
    recent = core.run(V(f, count="1"), datetime(2026, 12, 17, 16, 0))
    assert recent.rows == [["2026-12-17 15:10", "Buy milk", 18]]
    assert dict(recent.items)["Notes"] == "2"


def test_hand_written_text_urdu_and_search(tmp_path):
    f = tmp_path / "notes.txt"
    f.write_text("my own list\nwritten in Notepad\n", encoding="utf-8")
    core.add_note(f, "بل جمع کرانا ہے\nelectricity bill", datetime(2026, 12, 1, 9, 0))
    notes = core.read_notes(f)
    assert [(n.when, n.text) for n in notes] == [("", "my own list\nwritten in Notepad"),
                                               ("2026-12-01 09:00", "بل جمع کرانا ہے\nelectricity bill")]
    hits = core.run(V(f, action=core.SEARCH, words="BILL electricity"), datetime(2026, 12, 2))
    assert [r[0] for r in hits.rows] == ["2026-12-01 09:00"] and dict(hits.items)["Notes"] == "1 of 2"
    # a typed line that looks like a date line is kept inside its note
    core.add_note(f, "see below\n--- 2026-01-01 00:00 ---", datetime(2026, 12, 3, 8, 0))
    assert core.read_notes(f)[-1].text == "see below\n --- 2026-01-01 00:00 ---"


def test_bad_input_and_unsafe_files_are_refused(tmp_path):
    f = tmp_path / "notes.txt"
    with pytest.raises(InputError, match="empty"):
        core.run(V(f, action=core.ADD, note="  \n "), datetime(2026, 12, 17))
    assert not f.exists()
    with pytest.raises(InputError, match="already used"):
        core.run(V(f, hotkey="Ctrl+C"), datetime(2026, 12, 17))
    with pytest.raises(InputError, match="How many"):
        core.run(V(f, count="0"), datetime(2026, 12, 17))
    with pytest.raises(InputError, match="not a .txt"):
        core.notes_path(tmp_path / "notes.docx", must_exist=False)
    old = tmp_path / "old.txt"
    old.write_bytes("café list".encode("cp1252"))
    with pytest.raises(InputError, match="not saved as UTF-8"):
        core.add_note(old, "x", datetime(2026, 12, 17))
    assert old.read_bytes() == "café list".encode("cp1252")
    wide = tmp_path / "wide.txt"
    wide.write_bytes("hello".encode("utf-16"))
    with pytest.raises(InputError, match="not a plain text file"):
        core.read_notes(wide)


class FakeListener:
    def __init__(self, problems=None):
        self.problems, self.presses = problems or {}, []

    def start(self):
        return self.problems

    def poll(self):
        out, self.presses = self.presses, []
        return out


def test_note_window_saves_clears_and_pops_up_on_the_hotkey(tmp_path):
    f = tmp_path / "notes.txt"
    shown, hidden = [], []
    lis = FakeListener()
    view = core.QuickNoteView(f, "Win+Shift+N", listener=lis, show=lambda: shown.append(1),
                              hide=lambda: hidden.append(1))
    view.restore({"draft": "unsaved idea"}, from_form=False)
    t = Tick.at(datetime(2026, 12, 17, 11, 30), mono=1)
    d = view.render(t)
    assert d.text == "unsaved idea" and "Win+Shift+N brings" in d.sub
    view.text_changed("Ask Sana for the report", t)
    assert view.press("save", t) == "Saved at 11:30 to notes.txt."
    d = view.render(t)
    assert d.text == "" and d.text_id == 1 and d.lines[1] == "2026-12-17 11:30  Ask Sana for the report"
    assert view.state() == {"version": 1, "draft": ""}
    assert view.press("save", t) == "Nothing to save: type a note first."
    lis.presses = ["Win+Shift+N"]
    view.render(t)
    view.press("hide", t)
    assert shown == [1] and hidden == [1]
    taken = core.QuickNoteView(f, "Win+Shift+N", listener=FakeListener({"Win+Shift+N": "already taken"}))
    d = taken.render(t)
    assert d.sub == "already taken" and d.tone == "warn" and taken.listener is None
