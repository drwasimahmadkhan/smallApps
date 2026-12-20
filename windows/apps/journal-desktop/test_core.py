from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

NOW = datetime(2026, 12, 16, 22, 15)


def form(path, **kw):
    v = {"book": str(path), "action": core.SEARCH, "entry": "", "mood": core.NO_MOOD, "tags": "", "date": "",
         "time": "", "words": "", "from": "", "to": ""}
    v.update(kw)
    return v


def journal(tmp_path):
    p = tmp_path / "journal.csv"
    core.run(form(p, action=core.WRITE, entry="It was raining all day.\nWe took a long drive to Murree.",
                  mood="Great", tags="family, travel", date="16-12-2025", time="20:00"), NOW)
    core.run(form(p, action=core.WRITE, entry="Busy day at the office. Rain in the evening.", mood="Okay",
                  tags="work", date="10-12-2026"), NOW)
    core.run(form(p, action=core.WRITE, entry="- Eid shopping with Ammi\n- new shoes", tags="#family #eid",
                  date="20-03-2026", time="6 pm"), NOW)
    return p


def test_write_keeps_lines_and_formula_safe(tmp_path):
    p = journal(tmp_path)
    r = core.run(form(p, action=core.WRITE, entry="Long drive again!\n  Indented line", mood="Good"), NOW)
    assert r.note.startswith("Saved your entry for 16-Dec-2026.")
    assert r.rows[0][:5] == ["16-Dec-2026", "22:15", "Good", "", 5]
    assert r.text.endswith("Long drive again!\n  Indented line\n")
    raw = p.read_text(encoding="utf-8-sig")
    assert "'- Eid shopping with Ammi" in raw        # Excel would read "- Eid" as a formula
    e = [x for x in core.load(p) if x["tags"] == ["family", "eid"]][0]
    assert e["text"] == "- Eid shopping with Ammi\n- new shoes" and e["time"] == core.time(18, 0)


def test_search_words_phrases_tags_and_dates(tmp_path):
    p = journal(tmp_path)
    r = core.run(form(p, words="rain"), NOW)      # "raining" and "Rain" both count
    assert [row[0] for row in r.rows] == ["10-Dec-2026", "16-Dec-2025"]
    assert dict(r.items)["Entries found"] == "2 of 3"
    r = core.run(form(p, words='rain -office "LONG drive"'), NOW)
    assert [row[0] for row in r.rows] == ["16-Dec-2025"]
    assert r.rows[0][5] == "It was raining all day. We took a long drive to Murree."
    r = core.run(form(p, words="#family"), NOW)
    assert [row[0] for row in r.rows] == ["20-Mar-2026", "16-Dec-2025"]
    assert dict(r.items)["Most used tags"] == "#family (2), #eid (1), #travel (1)"
    r = core.run(form(p, **{"from": "01-01-2026", "to": "31-12-2026"}, mood="Okay"), NOW)
    assert [row[0] for row in r.rows] == ["10-Dec-2026"]
    r = core.run(form(p), NOW)
    # 5 + 7 words, 9 words, and 6 words (the two "-" bullets are not words)
    assert dict(r.items)["Words in them"] == "27" and dict(r.items)["From"] == "16-Dec-2025 to 10-Dec-2026"


def test_on_this_day(tmp_path):
    p = journal(tmp_path)
    r = core.run(form(p, action=core.ON_THIS_DAY), NOW)
    assert [row[0] for row in r.rows] == ["16-Dec-2025"]
    assert r.text.startswith("16-Dec-2025 20:00 (Tuesday) \u00b7 Great \u00b7 #family #travel\n")
    r = core.run(form(p, action=core.ON_THIS_DAY, date="01-01-2027"), NOW)
    assert r.rows == [] and r.note == "No entries were written on 1 January in earlier years."


def test_bad_input_is_refused(tmp_path):
    p = journal(tmp_path)
    with pytest.raises(InputError, match="Enter the entry"):
        core.run(form(p, action=core.WRITE, entry="  \n "), NOW)
    with pytest.raises(InputError, match="in the future"):
        core.run(form(p, action=core.WRITE, entry="x", date="17-12-2026"), NOW)
    with pytest.raises(InputError, match="one word"):
        core.run(form(p, action=core.WRITE, entry="x", tags="good-day, =SUM(A1)"), NOW)
    with pytest.raises(InputError, match="too long"):
        core.run(form(p, action=core.WRITE, entry="a" * 20001), NOW)
    with pytest.raises(InputError, match="not closed"):
        core.run(form(p, words='"long drive'), NOW)
    with pytest.raises(InputError, match="From date is after"):
        core.run(form(p, **{"from": "10-12-2026", "to": "1-12-2026"}), NOW)
    with pytest.raises(InputError, match="no journal"):
        core.run(form(tmp_path / "missing.csv"), NOW)
    with pytest.raises(InputError, match="not a .csv"):
        core.run(form(tmp_path / "diary.docx", action=core.WRITE, entry="x"), NOW)


def test_spec_matches_catalog():
    assert app.SPEC["name"] == "Journal (desktop)" and app.SPEC["tagline"] == "Private diary with search"
