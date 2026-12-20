from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 17)


def add(log, frm, to="", day="", **kw):
    v = {"log": str(log), "action": "Add a reading", "from": frm, "to": to, "date": day, "note": "", "target": ""}
    v.update(kw)
    return core.run(v, TODAY)


def test_reference_data_is_the_standard_count():
    assert core.TOTAL == 6236 and len(core.AYAHS) == 114 == len(core.NAMES)
    # Juz 1 = 1:1-2:141 = 7 + 141 = 148 ayahs; Juz 30 = 78:1-114:6 = 564 ayahs
    assert core.juz_range(1) == (0, 147) and core.juz_range(30)[1] - core.juz_range(30)[0] + 1 == 564
    assert core.parse_ref("Yaseen", "From", end=False) == core.index(36, 1)
    assert core.parse_ref("Surah 36", "To", end=True) == core.index(36, 83)
    assert core.parse_ref("Al-Baqarah:255", "From", end=False) == core.parse_ref("2 255", "From", end=False)
    assert core.show_ref(core.parse_ref("Para 30", "From", end=False)) == "78:1"


def test_three_days_of_reading_worked_by_hand(tmp_path):
    log = tmp_path / "quran.csv"
    add(log, "Juz 1", day="15-12-2026")                      # 148 ayahs
    add(log, "2:142", "2:252", day="16-12-2026")              # 252 - 142 + 1 = 111 (all of Juz 2)
    r = add(log, "Baqarah 253", "Imran 92", day="17-12-2026", target="31-12-2026")  # 34 + 92 = 126 (Juz 3)
    items = dict(r.items)
    assert items["Added"] == "2:253 to 3:92 (126 ayahs) on 17-Dec-2026"
    # 148 + 111 + 126 = 385 of 6,236 = 6.17%
    assert items["This khatm"] == "385 of 6,236 ayahs (6.1%)"
    assert items["Juz finished in this khatm"] == "3 of 30"
    assert items["Continue from"] == "3:93 (Al-Imran), Juz 4"
    assert items["Days with a reading"] == "3; streak 3 days, best 3"
    assert items["Average (last 3 days)"] == "128.3 ayahs a day"
    # 5,851 left / 128.33 a day = 45.6 -> 46 days after 17 Dec = 1 Feb 2027
    assert items["At this pace"] == "khatm complete about 01-Feb-2027 (46 more days)"
    # 17 to 31 Dec = 15 days; 5,851 / 15 = 390.07 -> 391 a day
    assert items["To finish by 31-Dec-2026"] == "391 ayahs a day for 15 days (today included)"
    lines = log.read_text(encoding="utf-8-sig").splitlines()
    assert lines[0] == "Date,From,To,Ayahs,Note" and lines[2] == "16-Dec-2026,2:142 (Al-Baqarah),2:252 (Al-Baqarah),111,"
    assert r.rows[3] == [4, "3:93 to 4:23", 131, 0, "0%"]


def test_repeats_count_once_and_a_khatm_resets(tmp_path):
    log = tmp_path / "q.csv"
    add(log, "1:1", "1:7", day="1-12-2026")
    r = add(log, "Fatihah", day="2-12-2026", note="again")
    assert dict(r.items)["This khatm"] == "7 of 6,236 ayahs (0.1%)"
    r = add(log, "1:1", "114:6", day="10-12-2026")
    items = dict(r.items)
    assert items["Khatms completed"] == "1 (last on 10-Dec-2026)" and items["This khatm"].startswith("0 of 6,236")
    assert items["Continue from"] == "1:1 (Al-Fatihah), Juz 1"
    assert items["Days with a reading"] == "3; streak 0 days, best 2"


def test_bad_input_is_refused_and_the_log_is_unchanged(tmp_path):
    log = tmp_path / "q.csv"
    add(log, "Juz 1", day="15-12-2026")
    before = log.read_bytes()
    for frm, to, kw, msg in (("2:287", "", {}, "has 286 ayahs"), ("Juz 31", "", {}, "no Juz 31"),
                             ("115:1", "", {}, "no surah 115"), ("2:10", "2:5", {}, "comes before From"),
                             ("Baqrah 5", "", {}, "Did you mean Al-Baqarah"), ("", "", {}, "Enter from"),
                             ("1:1", "", {"date": "18-12-2026"}, "in the future"),
                             ("1:1", "", {"date": "31-02-2026"}, "not a date"),
                             ("1:1", "", {"target": "1-12-2026"}, "in the past"),
                             ("1:1", "", {"log": str(tmp_path / "q.xlsx")}, "Excel file"),
                             ("1:1", "", {"note": "=cmd"}, "formula")):
        with pytest.raises(InputError, match=msg):
            add(kw.pop("log", log), frm, to, kw.pop("date", ""), **kw)
    assert log.read_bytes() == before
    with pytest.raises(InputError, match="no book"):
        core.run({"log": str(tmp_path / "none.csv"), "action": "Show progress", "target": ""}, TODAY)
    bad = tmp_path / "bad.csv"
    bad.write_text("Date,From,To,Ayahs,Note\n20-12-2026,1:1,1:7,7,\n", encoding="utf-8")
    with pytest.raises(InputError, match="Row 2 of the log"):
        add(bad, "2:1", day="16-12-2026")
    assert bad.read_text(encoding="utf-8") == "Date,From,To,Ayahs,Note\n20-12-2026,1:1,1:7,7,\n"


def test_show_progress_reads_excel_edited_log(tmp_path):
    log = tmp_path / "q.csv"
    log.write_text("Date;From;To;Ayahs;Note\n12/16/2026;Surah 67;;30;\n12/17/2026;Juz 29;;431;\n", encoding="utf-8")
    r = core.run({"log": str(log), "action": "Show progress", "target": ""}, TODAY)
    # Surah 67 (30 ayahs) is inside Juz 29 (431 ayahs), so 431 distinct ayahs; dates are month first
    assert dict(r.items)["This khatm"] == "431 of 6,236 ayahs (6.9%)"
    assert dict(r.items)["Days with a reading"] == "2; streak 2 days, best 2"
    assert r.rows[28][4] == "done"


def test_spec():
    assert app.SPEC["name"] == "Quran Reading Tracker" and app.SPEC["tagline"] == "Track daily recitation progress"
