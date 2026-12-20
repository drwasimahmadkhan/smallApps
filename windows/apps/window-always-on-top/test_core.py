from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
OWN = 4242


def raw():
    """What EnumWindows gives on a typical desktop, in z-order (front first)."""
    return [
        {"hwnd": 0x1001, "title": "Untitled - Notepad", "exe": "notepad.exe", "pid": 10, "cls": "Notepad",
         "topmost": False, "tool": False, "cloaked": False},
        {"hwnd": 0x1002, "title": "Calculator", "exe": "CalculatorApp.exe", "pid": 11, "cls": "ApplicationFrameWindow",
         "topmost": False, "tool": False, "cloaked": False},
        {"hwnd": 0x1003, "title": "Settings", "exe": "ApplicationFrameHost.exe", "pid": 12,
         "cls": "ApplicationFrameWindow", "topmost": False, "tool": False, "cloaked": True},     # suspended, hidden
        {"hwnd": 0x1004, "title": "Program Manager", "exe": "explorer.exe", "pid": 13, "cls": "Progman",
         "topmost": False, "tool": False, "cloaked": False},
        {"hwnd": 0x1005, "title": "Window Always on Top · smallApps", "exe": "python.exe", "pid": OWN, "cls": "TkTopLevel",
         "topmost": False, "tool": False, "cloaked": False},
        {"hwnd": 0x1006, "title": "Meeting notes.docx - Word", "exe": "WINWORD.EXE", "pid": 14, "cls": "OpusApp",
         "topmost": False, "tool": False, "cloaked": False},
        {"hwnd": 0x1007, "title": "Budget.xlsx - Excel", "exe": "EXCEL.EXE", "pid": 15, "cls": "XLMAIN",
         "topmost": True, "tool": False, "cloaked": False},
        {"hwnd": 0x1008, "title": "Notes 2026 - Notepad", "exe": "notepad.exe", "pid": 16, "cls": "Notepad",
         "topmost": False, "tool": False, "cloaked": False},
        {"hwnd": 0x1009, "title": "", "exe": "svchost.exe", "pid": 17, "cls": "Hidden", "topmost": False,
         "tool": False, "cloaked": False},
    ]


def test_offers_only_real_windows_in_a_stable_order():
    ws = core.visible_windows(raw(), OWN)
    # left out: the cloaked Settings frame, Program Manager (the desktop), this app itself, the untitled window
    assert [w["title"] for w in ws] == ["Calculator", "Budget.xlsx - Excel", "Notes 2026 - Notepad",
                                        "Untitled - Notepad", "Meeting notes.docx - Word"]
    assert [w["n"] for w in ws] == [1, 2, 3, 4, 5]


def test_finds_the_window_meant():
    ws = core.visible_windows(raw(), OWN)
    assert core.find(ws, "1")["title"] == "Calculator"
    assert core.find(ws, "#5")["exe"] == "WINWORD.EXE"
    assert core.find(ws, "calculator")["hwnd"] == 0x1002          # whole title, any case
    assert core.find(ws, "excel")["title"] == "Budget.xlsx - Excel"   # program name
    assert core.find(ws, "untitled")["hwnd"] == 0x1001           # start of a title
    assert core.find(ws, "budget")["topmost"] is True


def test_ambiguous_or_missing_windows_are_refused_with_a_message():
    ws = core.visible_windows(raw(), OWN)
    with pytest.raises(InputError, match='2 windows match "notepad"'):
        core.find(ws, "notepad")                                  # two Notepad windows: be exact
    with pytest.raises(InputError, match="no window 9"):
        core.find(ws, "9")
    with pytest.raises(InputError, match="No open window"):
        core.find(ws, "Photoshop")
    with pytest.raises(InputError, match="Type the window"):
        core.find(ws, "  ")
    with pytest.raises(InputError, match="No windows are open"):
        core.find([], "1")


def test_reports_what_happened():
    w = {"topmost": False}
    assert core.outcome(w, True, True, True) == "pinned on top"
    assert core.outcome({"topmost": True}, True, True, True) == "it already was on top"
    assert core.outcome({"topmost": True}, False, True, False) == "unpinned"
    assert core.outcome(w, True, False, False).startswith("not changed: Windows did not allow it")
    assert core.outcome(w, True, True, None) == "the window closed meanwhile"
    res = core.table(core.visible_windows(raw(), OWN))
    assert dict(res.items) == {"Windows open": "5", "On top now": "1"}
    assert res.rows[1] == [2, "Budget.xlsx - Excel", "EXCEL.EXE", "yes"]
