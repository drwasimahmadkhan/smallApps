import os
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def base(folder, **kw):
    v = {"folder": str(folder), "limit": "Custom", "custom": "259", "target": ""}
    v.update(kw)
    return v


def root_len(folder):
    return len(os.path.abspath(str(folder)))


def test_windows_counting_rules():
    assert core.win_len("C:\\a\\b.txt") == 10
    assert core.win_len("C:\\\U0001F600.txt") == 9        # an emoji is 2 UTF-16 units: 3 + 2 + 4
    assert core.win_len("C:\\رسید.pdf") == 11            # Urdu letters count 1 each: 3 + 4 + 4


def test_finds_only_paths_over_the_limit(tmp_path):
    n = root_len(tmp_path)
    (tmp_path / "short.txt").write_text("x")
    deep = tmp_path / ("d" * 20)
    deep.mkdir()
    (deep / ("f" * 30 + ".txt")).write_text("x")
    # by hand: root + '\' + 20 = n + 21 (folder); root + '\' + 20 + '\' + 34 = n + 56 (file); short = n + 10
    r = app.compute(base(tmp_path, custom=str(n + 30)))
    assert [(row[0], row[1], row[2]) for row in r.rows] == [(n + 56, 26, "File")]
    assert r.rows[0][3].endswith("\\" + "d" * 20 + "\\" + "f" * 30 + ".txt")
    assert r.rows[0][4] == "shorten by 26 character(s)"
    assert r.items == [("Too long", "1"), ("Checked", "3 files and folders"), ("Longest path", f"{n + 56} characters"),
                       ("Limit used", f"{n + 30} characters")]
    r = app.compute(base(tmp_path, custom=str(n + 20)))
    assert [row[2] for row in r.rows] == ["File", "Folder"]           # longest first


def test_check_as_if_copied_elsewhere(tmp_path):
    proj = tmp_path / "Project"
    proj.mkdir()
    (proj / "report.docx").write_text("x")
    # 'D:\Backup\2024' + '\Project' + '\report.docx' = 14 + 8 + 12 = 34 characters
    r = app.compute(base(proj, custom="33", target="D:\\Backup\\2024\\"))
    assert r.rows[0][:2] == [34, 1]
    assert r.rows[0][3] == "D:\\Backup\\2024\\Project\\report.docx"
    r = app.compute(base(proj, custom="34", target="D:\\Backup\\2024"))
    assert r.rows == [] and r.note.startswith("Every path is within 34")


def test_standard_limit_and_empty_folder(tmp_path):
    r = app.compute(base(tmp_path, limit="Windows standard (259 characters)"))
    assert r.items[0] == ("Too long", "0")
    assert r.items[3] == ("Limit used", "259 characters")
    assert r.items[1] == ("Checked", "0 files and folders")


def test_bad_inputs_refused(tmp_path):
    with pytest.raises(InputError, match="Choose a folder"):
        app.compute(base(""))
    with pytest.raises(InputError, match="not found"):
        app.compute(base(tmp_path / "missing"))
    with pytest.raises(InputError, match="at least 10"):
        app.compute(base(tmp_path, custom="5"))
    with pytest.raises(InputError, match="whole number"):
        app.compute(base(tmp_path, custom="25.5"))
    with pytest.raises(InputError, match="full path"):
        app.compute(base(tmp_path, target="Backup"))
