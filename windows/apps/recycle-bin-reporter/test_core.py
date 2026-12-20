import struct
from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

# FILETIMEs worked out by hand: 1 Jan 2026 = 1,767,225,600 Unix seconds; add days; x 10^7; add 116,444,736 x 10^9.
FT_1_DEC_2026 = 134_405_568_000_000_000     # 2026-12-01 00:00 UTC (Jan 1 + 334 days)
FT_1_JUN_2026 = 134_247_456_000_000_000     # 2026-06-01 00:00 UTC (Jan 1 + 151 days)
FT_15_DEC_2026 = 134_417_664_000_000_000    # 2026-12-15 00:00 UTC
NOW = datetime(2026, 12, 17, 12, 0)


def v2(size, ft, path):
    return struct.pack("<qqqI", 2, size, ft, len(path) + 1) + (path + "\0").encode("utf-16-le")


def v1(size, ft, path):
    return struct.pack("<qqq", 1, size, ft) + (path + "\0").encode("utf-16-le").ljust(520, b"\0")


def make_bin(tmp_path):
    b = tmp_path / "$Recycle.Bin" / "S-1-5-21-1004"
    b.mkdir(parents=True)
    (b / "$IABC123.docx").write_bytes(v2(1500, FT_1_DEC_2026, r"C:\Users\Ali\Documents\report.docx"))
    (b / "$RABC123.docx").write_bytes(b"x" * 1500)
    (b / "$IDEF456").write_bytes(v1(2_000_000, FT_1_JUN_2026, r"D:\Photos\2019"))
    (b / "$RDEF456").mkdir()
    (b / "$IGHI789.zip").write_bytes(v2(300, FT_15_DEC_2026, r"C:\Users\Ali\Downloads\old.zip"))  # no $R file
    (b / "$IBAD.txt").write_bytes(b"\x07" * 40)                                                  # not a record
    (b / "desktop.ini").write_text("[.ShellClassInfo]")
    return tmp_path / "$Recycle.Bin"


def test_records_are_read_by_hand_values():
    assert core.filetime_to_utc(FT_1_DEC_2026) == datetime(2026, 12, 1)
    assert core.parse_record(v2(1500, FT_1_DEC_2026, r"C:\a b\c.txt")) == (1500, FT_1_DEC_2026, r"C:\a b\c.txt")
    assert core.parse_record(v1(7, FT_1_JUN_2026, r"E:\x")) == (7, FT_1_JUN_2026, r"E:\x")
    assert core.sid_from_whoami('"pc\\ali","S-1-5-21-3623811015-3361044348-30300820-1013"\r\n') == \
        "S-1-5-21-3623811015-3361044348-30300820-1013"
    with pytest.raises(ValueError):
        core.parse_record(struct.pack("<qqq", 3, 1, 1) + b"\0" * 600)       # unknown version
    with pytest.raises(ValueError):
        core.parse_record(struct.pack("<qqqI", 2, 1, 1, 5000) + b"\0" * 10)  # path longer than the record


def test_report_sizes_ages_and_kinds(tmp_path):
    items, bad = core.read_items(core.records(make_bin(tmp_path)))
    assert bad == 1
    chosen, rows, buckets, kinds = core.report(items, NOW, 0, core.SORTS[0], lambda t: t)
    assert [r[:5] for r in rows] == [
        ["2026-06-01 00:00", 199, 2_000_000, "folder", r"D:\Photos\2019"],          # 183 + 16 days
        ["2026-12-01 00:00", 16, 1500, "docx", r"C:\Users\Ali\Documents\report.docx"],
        ["2026-12-15 00:00", 2, 300, "zip", r"C:\Users\Ali\Downloads\old.zip"]]
    assert rows[2][5] == "content already gone"
    assert buckets == [("Deleted in the last 7 days", 1, 300), ("8 to 30 days ago", 1, 1500),
                       ("31 to 90 days ago", 0, 0), ("More than 90 days ago", 1, 2_000_000)]
    assert [k for k, _ in kinds] == ["folder", "docx", "zip"]


def test_app_summary_and_filter(tmp_path):
    folder = make_bin(tmp_path)
    r = app.compute({"where": app.CHOSEN, "folder": str(folder), "older": "0", "sort": core.SORTS[1]}, NOW)
    # 2,000,000 + 1,500 + 300 = 2,001,800 bytes = 1.9 MB
    assert r.items[:3] == [("Space used", "1.9 MB"), ("Items", "3"), ("Oldest item", "199 days ago")]
    assert r.items[3] == ("Deleted in the last 7 days", "1 items, 300 B")
    assert r.rows[0][4] == r"D:\Photos\2019"                                   # oldest first
    assert "1 record(s) could not be read" in r.note
    old = app.compute({"where": app.CHOSEN, "folder": str(folder), "older": "10", "sort": core.SORTS[2]}, NOW)
    assert old.items[1] == ("Items", "2")
    assert [row[1] for row in old.rows] == [16, 199]                           # newest first


def test_empty_bin(tmp_path):
    (tmp_path / "S-1-5-21-9").mkdir()
    r = app.compute({"where": app.CHOSEN, "folder": str(tmp_path), "older": "0", "sort": core.SORTS[0]}, NOW)
    assert r.items[:2] == [("Space used", "0 B"), ("Items", "0")]
    assert r.rows == []


def test_bad_input_is_refused(tmp_path):
    folder = make_bin(tmp_path)
    base = {"where": app.CHOSEN, "folder": str(folder), "older": "0", "sort": core.SORTS[0]}
    with pytest.raises(InputError, match="valid number"):
        app.compute({**base, "older": "a week"}, NOW)
    with pytest.raises(InputError, match="whole number"):
        app.compute({**base, "older": "1.5"}, NOW)
    with pytest.raises(InputError, match="Folder not found"):
        app.compute({**base, "folder": str(tmp_path / "nope")}, NOW)
    with pytest.raises(InputError, match="how to sort"):
        app.compute({**base, "sort": "By colour"}, NOW)
    with pytest.raises(InputError, match="which Recycle Bin"):
        app.compute({**base, "where": "The cloud"}, NOW)
