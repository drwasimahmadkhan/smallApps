from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.live import Tick
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
T = Tick.at(datetime(2026, 12, 17, 9, 15, 0), mono=5)


def V(book, **kw):
    v = {"book": str(book), "action": core.SHOW, "hotkey": "", "target": "", "args": ""}
    v.update(kw)
    return v


def exists(p):
    return Path(p).exists()


def test_add_change_and_remove_keep_one_entry_per_hotkey(tmp_path):
    book = tmp_path / "Hotkeys.csv"
    tool = tmp_path / "tool.exe"
    tool.write_bytes(b"MZ")
    core.run(V(book, action=core.ADD, hotkey="ctrl+alt+n", target=str(tool), args="-v --x"), exists)
    assert "'-v --x" in book.read_text(encoding="utf-8-sig")        # stored safe from Excel formulas...
    assert core.read_book(book)[0]["args"] == "-v --x"              # ...and read back as typed
    core.run(V(book, action=core.ADD, hotkey="Win+Shift+G", target="https://mail.google.com"), exists)
    res = core.run(V(book, action=core.ADD, hotkey="Alt+Ctrl+N", target=f'"{tmp_path}"'), exists)
    assert dict(res.items)["Replaced"] == str(tool)           # the same keys written another way
    rows = core.run(V(book), exists).rows
    assert [r[:2] for r in rows] == [["Win+Shift+G", "https://mail.google.com"], ["Ctrl+Alt+N", str(tmp_path)]]
    assert [r[4] for r in rows] == ["ready", "ready"]
    core.run(V(book, action=core.REMOVE, hotkey="Win+Shift+G"), exists)
    show = core.run(V(book), exists)
    assert dict(show.items)["Hotkeys"] == "1"
    # the file is only added to: 4 rows after the header
    lines = book.read_text(encoding="utf-8-sig").splitlines()
    assert lines[0] == "Hotkey,Opens,Arguments" and len(lines) == 5
    assert core.read_book(book)[0]["args"] == ""


def test_targets_and_arguments_are_checked(tmp_path):
    assert core.kind("https://example.com/a?b=1") == "web page"
    assert core.kind("mailto:ali@example.com") == "unsupported"
    assert core.kind("C:\\Program Files\\App\\app.EXE") == "program"
    assert core.kind("C:\\Users\\Ali\\Desktop\\Zoom.lnk") == "shortcut"
    assert core.check_target("notepad.exe", exists).startswith("give the full path")
    assert core.check_target(str(tmp_path / "gone.exe"), exists).startswith("not found")
    assert core.launch_plan({"target": "C:\\Tools\\app.exe", "kind": "program",
                             "args": '--open "C:\\My file.txt" -v'}) == \
        ("run", ["C:\\Tools\\app.exe", "--open", "C:\\My file.txt", "-v"])
    assert core.launch_plan({"target": "D:\\Notes", "kind": "file or folder", "args": ""}) == ("open", ["D:\\Notes"])
    with pytest.raises(InputError, match="only be given to a program"):
        core.launch_plan({"target": "D:\\a.pdf", "kind": "file or folder", "args": "-x"})
    with pytest.raises(InputError, match="unclosed"):
        core.split_args('"C:\\open')


def test_bad_rows_hotkeys_and_lists_are_reported_plainly(tmp_path):
    book = tmp_path / "Hotkeys.csv"
    book.write_text("Hotkey,Opens,Arguments\r\nCtrl+C,C:\\x.exe,\r\n", encoding="utf-8")
    rows = core.run(V(book), exists).rows
    assert rows[0][0] == "Ctrl+C" and "already used" in rows[0][4]
    with pytest.raises(InputError, match="already used"):
        core.run(V(book, action=core.ADD, hotkey="Ctrl+V", target="https://x.com"), exists)
    with pytest.raises(InputError, match="not in the list"):
        core.run(V(book, action=core.REMOVE, hotkey="Ctrl+Alt+Q"), exists)
    with pytest.raises(InputError, match="only web addresses"):
        core.run(V(book, action=core.ADD, hotkey="Ctrl+Alt+Q", target="ftp://files.example.com"), exists)
    other = tmp_path / "other.csv"
    other.write_text("Name,Phone\r\nAli,0300\r\n", encoding="utf-8")
    with pytest.raises(InputError, match="not a hotkey list"):
        core.run(V(other), exists)


class FakeListener:
    made = []

    def __init__(self, hotkeys):
        self.hotkeys, self.presses, self.stopped = hotkeys, [], False
        FakeListener.made.append(self)

    def start(self):
        return {"Win+Shift+G": "Win+Shift+G is already taken by Windows or another program."}

    def poll(self):
        out, self.presses = self.presses, []
        return out

    def stop(self):
        self.stopped = True


def test_launcher_window_opens_on_hotkeys_and_reports_taken_ones(tmp_path):
    book = tmp_path / "Hotkeys.csv"
    core.run(V(book, action=core.ADD, hotkey="Ctrl+Alt+N", target=str(tmp_path)), exists)
    core.run(V(book, action=core.ADD, hotkey="Win+Shift+G", target="https://mail.google.com"), exists)
    opened = []
    view = core.LauncherView(book, listener_factory=FakeListener, launch=opened.append, exists=exists)
    d = view.render(T)
    assert d.big == "Listening for 1 hotkey" and d.tone == "warn"
    assert any("✗ Win+Shift+G is already taken" in line for line in d.lines)
    view.listener.presses = ["Ctrl+Alt+N"]
    d = view.render(T)
    assert [e["target"] for e in opened] == [str(tmp_path)]
    assert d.lines[-1] == f"09:15:00  Ctrl+Alt+N opened {tmp_path.name}"
    first = view.listener
    view.press("pause", T)
    assert first.stopped and view.render(T).big == "Paused"
    view.press("resume", T)
    assert view.listener is not first and view.render(T).big.startswith("Listening")
    plain = core.LauncherView(tmp_path / "none.csv")       # no list yet, no listener: says what to do
    d = plain.render(T)
    assert d.big == "Not listening" and "No hotkey list" in d.sub
