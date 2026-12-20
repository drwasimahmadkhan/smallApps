import csv
import json
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

REG = [
    {"scope": "All users", "key": "{AC76BA86-7AD7-1033-7B44-AC0F074E4100}", "DisplayName": "Adobe Acrobat (64-bit)",
     "DisplayVersion": "24.004.20220", "Publisher": "Adobe", "InstallDate": "20241102", "EstimatedSize": 1048576,
     "UninstallString": "MsiExec.exe /I{AC76BA86-7AD7-1033-7B44-AC0F074E4100}"},
    {"scope": "All users", "key": "7-Zip", "DisplayName": "7-Zip 23.01 (x64)", "DisplayVersion": "23.01",
     "Publisher": "Igor Pavlov", "EstimatedSize": 5632, "UninstallString": r'"C:\Program Files\7-Zip\Uninstall.exe"'},
    # the same program again from the 32-bit list: shown once, the missing date filled in
    {"scope": "All users", "key": "7-Zip", "DisplayName": "7-Zip 23.01 (x64)", "DisplayVersion": "23.01",
     "InstallDate": "20230915"},
    {"scope": "Current user", "key": "Zoom", "DisplayName": "Zoom Workplace", "DisplayVersion": "6.2.5",
     "Publisher": "Zoom Video Communications, Inc.", "InstallDate": "2025-01-20", "EstimatedSize": 307200},
    {"scope": "All users", "key": "KB5034441", "DisplayName": "Security Update for Windows (KB5034441)",
     "ReleaseType": "Security Update"},
    {"scope": "All users", "key": "{x}", "DisplayName": "Microsoft Visual C++ Additional Runtime",
     "SystemComponent": 1},
    {"scope": "All users", "key": "leftover"},                                    # no name: never listed
    {"scope": "All users", "key": "Evil", "DisplayName": "=HYPERLINK(\"http://x\")", "InstallDate": "20249999"},
]
STORE = json.dumps([
    {"Name": "5319275A.WhatsAppDesktop", "Publisher": "CN=24803D75-212C-471A-BC57-9EF86AB91435",
     "Version": "2.2449.6.0", "SignatureKind": "Store"},
    {"Name": "Microsoft.WindowsCalculator", "Publisher": "CN=Microsoft Corporation, O=Microsoft Corporation, "
     "L=Redmond, S=Washington, C=US", "Version": "11.2410.0.0", "SignatureKind": "Store"}])


def names(res):
    return [r[0] for r in res.rows]


def test_list_hides_updates_and_merges_duplicates():
    res = core.build(REG, None, {"sort": core.BY_NAME})
    assert names(res) == ["7-Zip 23.01 (x64)", "=HYPERLINK(\"http://x\")", "Adobe Acrobat (64-bit)", "Zoom Workplace"]
    seven = res.rows[0]
    assert seven[3] == "2023-09-15"                 # date taken from the 32-bit copy
    assert seven[4] == "5.5 MB"                     # 5632 KB = 5.5 MB
    assert res.rows[1][3] == ""                     # 2024-99-99 is not a date
    assert res.rows[2][4] == "1.0 GB"               # 1,048,576 KB
    items = dict(res.items)
    assert items["Programs listed"] == "4"
    assert items["Newest install"] == "Zoom Workplace on 2025-01-20"
    assert "updates and hidden system components are left out" in res.note
    with_updates = core.build(REG, None, {"updates": True})
    assert "Security Update for Windows (KB5034441)" in names(with_updates)
    kinds = {r[0]: r[5] for r in with_updates.rows}
    assert kinds["Microsoft Visual C++ Additional Runtime"] == "System component"


def test_sorting_search_and_store_apps():
    by_size = core.build(REG, None, {"sort": core.BY_SIZE})
    assert names(by_size)[:3] == ["Adobe Acrobat (64-bit)", "Zoom Workplace", "7-Zip 23.01 (x64)"]
    by_date = core.build(REG, None, {"sort": core.BY_DATE})
    assert names(by_date)[:3] == ["Zoom Workplace", "Adobe Acrobat (64-bit)", "7-Zip 23.01 (x64)"]
    found = core.build(REG, STORE, {"search": "  microsoft  "})
    assert names(found) == ["Microsoft.WindowsCalculator"]          # publisher read from O=
    assert found.rows[0][2] == "Microsoft Corporation"
    assert dict(found.items)["Programs listed"] == '1 of 6 (matching "microsoft")'
    allapps = core.build(REG, STORE, {})
    whats = next(r for r in allapps.rows if r[0] == "5319275A.WhatsAppDesktop")
    assert whats[5] == "Microsoft Store app" and whats[6] == "Current user"


def test_csv_is_new_safe_and_never_replaces(tmp_path):
    target = tmp_path / "programs"                                   # no extension: .csv is added
    res = core.build(REG, None, {"csv": str(target)})
    out = tmp_path / "programs.csv"
    assert dict(res.items)["CSV file"] == str(out)
    rows = list(csv.reader(out.read_text(encoding="utf-8-sig").splitlines()))
    assert rows[0] == core.COLUMNS
    assert rows[1][0] == "7-Zip 23.01 (x64)"
    assert rows[2][0] == "'=HYPERLINK(\"http://x\")"                 # a formula-like name cannot run in Excel
    again = core.build(REG, None, {"csv": str(out)})                 # same name again: a new file, old one kept
    assert dict(again.items)["CSV file"] == str(tmp_path / "programs (2).csv")
    assert out.read_text(encoding="utf-8-sig").count("\n") == 5


def test_bad_choices_are_refused_kindly(tmp_path):
    with pytest.raises(InputError, match="sort"):
        core.build(REG, None, {"sort": "Colour"})
    with pytest.raises(InputError, match="Folder not found"):
        core.build(REG, None, {"csv": str(tmp_path / "missing" / "x.csv")})
    with pytest.raises(InputError, match="no CSV file was written"):
        core.build(REG, None, {"search": "photoshop", "csv": str(tmp_path / "x.csv")})
    with pytest.raises(InputError, match="too long"):
        core.build(REG, None, {"search": "a" * 500})
    with pytest.raises(InputError, match="could not read"):
        core.build(REG, "not json", {})
    with pytest.raises(InputError, match="no installed programs"):
        core.build([], None, {})
    assert not (tmp_path / "x.csv").exists()
