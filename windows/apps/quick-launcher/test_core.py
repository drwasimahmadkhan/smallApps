from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.files import walk_files
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))

# Get-StartApps | Select Name, AppID | ConvertTo-Json -Compress, as Windows 11 gives it (Urdu keyboard app included)
START_APPS = ('\ufeff[{"Name":"Calculator","AppID":"Microsoft.WindowsCalculator_8wekyb3d8bbwe!App"},'
              '{"Name":"Visual Studio Code","AppID":"Microsoft.VisualStudioCode"},'
              '{"Name":"Notepad","AppID":"Microsoft.WindowsNotepad_8wekyb3d8bbwe!App"},'
              '{"Name":"اردو کی بورڈ","AppID":"{6D809377-6AF0-444B-8957-A3773F02200E}\\\\Urdu\\\\keyboard.exe"},'
              '{"Name":"Zoom Workplace","AppID":"zoom.us.Zoom.Video.Meetings"},'
              '{"Name":"Uninstall Zoom","AppID":"{7C5A40EF-A0FB-4BFC-874A-C0F2E0B9FA8E}\\\\Zoom\\\\bin\\\\Installer.exe"},'
              '{"Name":"Company portal","AppID":"https://portal.example.com/"},'
              '{"Name":"Bad","AppID":"x\\" & calc"}]')


def shortcuts(tmp_path: Path) -> list[dict]:
    menu = tmp_path / "Programs"
    for rel in ("Word.lnk", "WordPad.lnk", "Microsoft Office/Excel.lnk", "7-Zip/7-Zip File Manager.lnk",
                "7-Zip/7-Zip Help.lnk", "Notepad++/Notepad++.lnk", "desktop.ini", "Notepad++/readme.txt"):
        p = menu / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"L\x00\x00\x00")
    return core.from_files(list(walk_files(menu)), "Start menu (you)")


def all_entries(tmp_path):
    return core.merge(shortcuts(tmp_path), core.parse_start_apps(START_APPS))


def test_reads_start_menu_and_store_apps(tmp_path):
    files = shortcuts(tmp_path)
    assert sorted(e["name"] for e in files) == ["7-Zip File Manager", "7-Zip Help", "Excel", "Notepad++", "Word",
                                                "WordPad"]         # desktop.ini and readme.txt are not apps
    apps = core.parse_start_apps(START_APPS)
    names = [a["name"] for a in apps]
    assert "Company portal" not in names and "Bad" not in names     # a web link and an unsafe AppID are left out
    assert "اردو کی بورڈ" in names and len(apps) == 6
    assert core.launch_command(apps[0]) == ["explorer.exe", "shell:AppsFolder\\Microsoft.WindowsCalculator_8wekyb3d8bbwe!App"]
    assert core.parse_start_apps('{"Name":"Paint","AppID":"Microsoft.Paint_8wekyb3d8bbwe!App"}')[0]["name"] == "Paint"


def test_ranking_by_hand(tmp_path):
    entries = all_entries(tmp_path)
    assert core.best(core.rank(entries, "calc"))["name"] == "Calculator"            # start of the name
    assert core.best(core.rank(entries, "code"))["name"] == "Visual Studio Code"    # start of a word
    assert core.best(core.rank(entries, "vsc"))["name"] == "Visual Studio Code"     # first letters
    assert core.best(core.rank(entries, "ntpd"))["name"] == "Notepad"              # letters in order, shortest
    assert core.best(core.rank(entries, "word"))["name"] == "Word"                 # whole name beats WordPad
    hits = core.rank(entries, "zoom")
    assert [h["name"] for h in hits] == ["Zoom Workplace", "Uninstall Zoom"]       # the uninstaller comes last
    assert core.best(hits)["name"] == "Zoom Workplace"
    assert core.best(core.rank(entries, "7"))["name"] == "7-Zip File Manager"      # help files rank below
    twins = [{"name": n, "kind": "shortcut", "target": n + ".lnk", "where": "x"} for n in ("Paint 3D", "Paint XP")]
    assert core.best(core.rank(twins, "pai")) is None          # equally good and as long: not guessed


def test_aliases_and_numbers(tmp_path):
    entries = all_entries(tmp_path)
    al = core.aliases("# my short names\nxl = Excel\n\nvs = Visual Studio Code")
    assert al == {"xl": "excel", "vs": "visual studio code"}
    assert core.best(core.rank(entries, "xl", al))["name"] == "Excel"
    hits = core.rank(entries, "note")
    assert [h["name"] for h in hits[:2]] == ["Notepad", "Notepad++"]
    assert core.pick(hits, "2")["name"] == "Notepad++"
    assert core.pick(hits, "") is None


def test_uninstallers_are_asked_about(tmp_path):
    entries = all_entries(tmp_path)
    un = core.rank(entries, "uninstall zoom")
    assert un[0]["name"] == "Uninstall Zoom"
    assert core.needs_question(un[0]).startswith('"Uninstall Zoom" looks like an uninstaller')
    assert core.needs_question({"name": "unins000", "target": r"C:\Program Files\X\unins000.exe"}) is not None
    assert core.needs_question({"name": "Calculator", "target": "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App"}) is None


def test_bad_input_is_refused_with_a_message(tmp_path):
    entries = all_entries(tmp_path)
    with pytest.raises(InputError, match="Type a few letters"):
        core.rank(entries, "   ")
    with pytest.raises(InputError, match="needs an equals sign"):
        core.aliases("ch Google Chrome")
    with pytest.raises(InputError, match="must be one word"):
        core.aliases("g c = Google Chrome")
    with pytest.raises(InputError, match="only 2 matches"):
        core.pick(core.rank(entries, "note"), "9")
    with pytest.raises(InputError, match="valid number"):
        core.pick(core.rank(entries, "note"), "first")
    with pytest.raises(InputError, match="could not read"):
        core.parse_start_apps("[{broken")
    assert core.rank(entries, "qqqq") == [] and core.best([]) is None
