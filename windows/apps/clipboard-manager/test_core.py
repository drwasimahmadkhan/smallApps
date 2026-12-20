from datetime import datetime, timedelta
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

T0 = datetime(2026, 12, 18, 10, 0)


class FakeClipboard:
    def __init__(self, text):
        self.n, self.text, self.private = 1, text, False

    def copy(self, text, private=False):
        self.n, self.text, self.private = self.n + 1, text, private
        return True


def tick(s):
    return Tick.at(T0 + timedelta(seconds=s), mono=s)


def test_secret_looking_text_is_not_kept_and_copies_move_to_the_top():
    h = core.History(5)
    assert h.add("Meeting at 4 pm in room 2", T0) == "added"
    assert h.add("Tr0ub4dor&3x", T0) == "looked like a password-like text"
    assert h.add("35202-1234567-1", T0) == "looked like a CNIC number"
    assert h.add("4111 1111 1111 1111", T0) == "looked like a card number"       # passes the Luhn check
    assert h.add("123456", T0) == "looked like a one-time code"
    assert h.add("ghp_" + "a1B2" * 6, T0) == "looked like an access key or token"
    for kept in ("https://example.com/a?b=C1", "0300-1234567", "ali.raza@example.pk", "4111 1111 1111 1112"):
        assert h.add(kept, T0) == "added"                                         # links, phones, e-mail, non-card
    assert h.add("Meeting at 4 pm in room 2", T0 + timedelta(minutes=1)) == "moved"
    assert [c.text for c in h.clips][:2] == ["Meeting at 4 pm in room 2", "4111 1111 1111 1112"]
    assert len(h.clips) == 5 and sum(h.skipped.values()) == 5
    assert h.add("x" * 100_001, T0).startswith("longer than")
    assert h.add("secret", T0, private=True) == "marked private by the program that copied it"
    assert core.History(5, skip_secrets=False).add("Tr0ub4dor&3x", T0) == "added"
    big = core.History(1000)
    for i in range(60):                                   # 60 clips of 100,000 characters = 6 million
        big.add(str(i) * (100_000 // len(str(i))), T0)
    assert len(big.clips) == 50 and big.clips[-1].text.startswith("10")   # kept under 5 million characters


def test_live_history_browse_copy_back_search_and_save(tmp_path):
    cb = FakeClipboard("hello")
    save = tmp_path / "clips.csv"
    view = core.make_view({"limit": "50", "skip_secrets": True, "save": str(save)}, seq=lambda: cb.n,
                          read=lambda: (cb.text, cb.private), write=cb.copy)
    assert view.render(tick(0)).big == "#1 of 1"                     # what was copied before opening is kept
    cb.copy("world")
    d = view.render(tick(1))
    assert (d.big, d.sub) == ("#1 of 2", "world  (5 characters)")
    view.press("older", tick(2))
    cb.copy("line one\nline two")
    d = view.render(tick(3))
    assert (d.big, d.sub) == ("#3 of 3", "hello  (5 characters)")   # still on the same clip
    assert view.press("copy", tick(4)) == "Copied. Paste it with Ctrl+V."
    d = view.render(tick(5))
    assert d.big == "#1 of 3" and cb.text == "hello"
    for i, (text, private) in enumerate((("P@ssw0rd2026", False), ("=1+1", False), ("from a vault", True))):
        cb.copy(text, private)
        d = view.render(tick(6 + i / 2))         # the window looks twice a second
    assert d.lines[-2].startswith("Watching · 4 clips kept · 2 not kept")
    view.text_changed("LINE two", tick(8))
    d = view.render(tick(9))
    assert (d.big, d.sub) == ("#1 of 1", "line one ⏎ line two  (17 characters)")
    texts = [x["Text"] for _, x in core.read_log(save, core.LOG_COLUMNS)]
    assert texts == ["hello", "world", "line one\nline two", "=1+1"]
    assert "'=1+1" in save.read_text(encoding="utf-8-sig")
    assert view.confirm("clear").startswith("Remove all 4 clips")


def test_search_the_saved_clips(tmp_path):
    f = tmp_path / "clips.csv"
    f.write_text("Time,Characters,Text\n2026-12-16 09:15,14,Invoice 1042 sent\n2026-12-17 11:00,20,"
                 "\"Shipping address:\nHouse 5, Street 9\"\nnot a time,3,abc\n2026-12-18 08:30,12,invoice 1043\n",
                 encoding="utf-8")
    r = core.search({"save": str(f), "words": "INVOICE", "order": "Newest first", "rows": "200"})
    assert [row[:3] for row in r.rows] == [["2026-12-18 08:30", 12, "invoice 1043"],
                                           ["2026-12-16 09:15", 17, "Invoice 1042 sent"]]
    it = dict(r.items)
    assert (it["Clips found"], it["From"], it["To"]) == ("2 of 3", "16 Dec 2026 09:15", "18 Dec 2026 08:30")
    assert "spreadsheet row 4" in r.note                    # the two-line clip is one spreadsheet row
    old = core.search({"save": str(f), "words": "", "order": "Oldest first", "rows": "1"})
    assert old.rows[0][2] == "Invoice 1042 sent" and "first 1 of 3" in old.note
    assert core.search({"save": str(f), "words": "street"}).rows[0][2] == "Shipping address: ⏎ House 5, Street 9"


def test_bad_settings_are_refused(tmp_path):
    with pytest.raises(InputError, match="at least 5"):
        core.settings("3")
    with pytest.raises(InputError, match="Excel file"):
        app.SPEC["live"]({"limit": "100", "save": str(tmp_path / "clips.xlsx")})
    with pytest.raises(InputError, match="no clips file"):
        core.search({"save": str(tmp_path / "none.csv")})
    with pytest.raises(InputError, match="valid number for Clips to list"):
        core.search({"save": str(tmp_path / "none.csv"), "rows": "many"})
