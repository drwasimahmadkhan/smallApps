from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
NOW = datetime(2026, 12, 17, 10, 0, 0)
ENV = {"SystemRoot": r"C:\Windows", "USERPROFILE": r"C:\Users\ali"}
REAL = {r"c:\windows\system32", r"c:\windows", r"c:\users\ali\bin", r"c:\python313"}


def exists(p):
    return p.rstrip("\\").lower() in REAL


def store():
    return core.DictStore({
        core.SYSTEM: {"Path": (r"%SystemRoot%\system32;%SystemRoot%;C:\Python313", core.EXPAND)},
        core.USER: {"Path": (r"C:\Users\ali\bin;;C:\Old\tool;c:\users\ALI\bin\;C:\Python313\;", core.PLAIN),
                    "TEMP": (r"%USERPROFILE%\AppData\Local\Temp", core.EXPAND)},
    })


def V(tmp_path, **kw):
    v = {"action": core.PATHS, "scope": core.USER, "name": "", "value": "", "folder": "", "where": core.WHERE[0],
         "drop_missing": False, "backup": str(tmp_path / "backup.txt")}
    v.update(kw)
    return v


def test_path_check_finds_repeats_empty_and_missing_folders(tmp_path):
    res = core.run(V(tmp_path), store(), NOW, ENV, exists)
    assert res.rows == [[1, r"C:\Users\ali\bin", "OK"], [2, "", "empty entry"],
                        [3, r"C:\Old\tool", "folder does not exist"],
                        [4, "c:\\users\\ALI\\bin\\", "same folder as entry 1"],
                        [5, "C:\\Python313\\", "also in the System PATH (listed twice)"]]
    assert dict(res.items)["With a problem"] == "4"
    sys_rows = core.run(V(tmp_path, scope=core.SYSTEM), store(), NOW, ENV, exists).rows
    assert [r[2] for r in sys_rows] == ["OK", "OK", "OK"]      # %SystemRoot% expanded before checking


def test_add_and_remove_a_folder_keep_the_rest_and_back_up(tmp_path):
    s = store()
    res = core.run(V(tmp_path, action=core.ADD, folder=r"C:\Tools\bin", where="At the start"), s, NOW, ENV, exists)
    assert s.data[core.USER]["Path"] == ("C:\\Tools\\bin;C:\\Users\\ali\\bin;;C:\\Old\\tool;c:\\users\\ALI\\bin\\;C:\\Python313\\",
                                         core.PLAIN)
    assert res.rows == [["Added", r"C:\Tools\bin (note: this folder does not exist yet)"]]
    # adding it again (different case, trailing backslash) changes nothing
    again = core.run(V(tmp_path, action=core.ADD, folder="c:\\tools\\BIN\\"), s, NOW, ENV, exists)
    assert "already has this folder (entry 1)" in again.items[0][1]
    core.run(V(tmp_path, action=core.REMOVE, folder=r"C:\Users\ali\bin"), s, datetime(2026, 12, 17, 10, 5), ENV, exists)
    assert s.data[core.USER]["Path"][0] == "C:\\Tools\\bin;;C:\\Old\\tool;C:\\Python313\\"   # both spellings gone
    lines = (tmp_path / "backup.txt").read_text(encoding="utf-8-sig").splitlines()
    assert lines[0] == "When\tScope\tName\tType\tOld value"
    assert lines[1] == "2026-12-17 10:00:00\tUser\tPath\tREG_SZ\tC:\\Users\\ali\\bin;;C:\\Old\\tool;c:\\users\\ALI\\bin\\;C:\\Python313\\;"
    assert len(lines) == 3                                   # one line per change, nothing overwritten


def test_clean_up_removes_empty_repeats_and_optionally_missing(tmp_path):
    s = store()
    res = core.run(V(tmp_path, action=core.CLEAN, drop_missing=True), s, NOW, ENV, exists)
    assert s.data[core.USER]["Path"][0] == "C:\\Users\\ali\\bin;C:\\Python313\\"
    assert [r[0] for r in res.rows] == ["Removed empty entry", "Removed missing folder", "Removed repeat"]
    assert dict(res.items)["User Path"] == "saved with 2 folders (was 5)"


def test_set_and_delete_variables(tmp_path):
    s = store()
    core.run(V(tmp_path, action=core.SET, name="java_home", value=r"C:\Java\jdk-21"), s, NOW, ENV, exists)
    assert s.data[core.USER]["java_home"] == (r"C:\Java\jdk-21", core.PLAIN)
    core.run(V(tmp_path, action=core.SET, name="JAVA_HOME", value=r"%USERPROFILE%\jdk"), s, NOW, ENV, exists)
    assert s.data[core.USER]["java_home"] == (r"%USERPROFILE%\jdk", core.EXPAND)   # same variable, now expandable
    res = core.run(V(tmp_path, action=core.DELETE, name="Java_Home"), s, NOW, ENV, exists)
    assert "java_home" not in s.data[core.USER]
    assert res.rows == [["Old value", r"%USERPROFILE%\jdk"]]
    shown = core.run(V(tmp_path, action=core.SHOW), s, NOW, ENV, exists)
    assert [r[0] for r in shown.rows] == ["Path", "TEMP"]


def test_bad_input_is_refused_with_a_message(tmp_path):
    s = store()
    with pytest.raises(InputError, match="may not contain '='"):
        core.run(V(tmp_path, action=core.SET, name="A=B", value="x"), s, NOW, ENV, exists)
    with pytest.raises(InputError, match="Type the value"):
        core.run(V(tmp_path, action=core.SET, name="X", value="  "), s, NOW, ENV, exists)
    with pytest.raises(InputError, match="whole PATH"):
        core.run(V(tmp_path, action=core.DELETE, name="path"), s, NOW, ENV, exists)
    with pytest.raises(InputError, match="one folder at a time"):
        core.run(V(tmp_path, action=core.ADD, folder=r"C:\a;C:\b"), s, NOW, ENV, exists)
    with pytest.raises(InputError, match="not a full folder path"):
        core.run(V(tmp_path, action=core.ADD, folder="tools"), s, NOW, ENV, exists)
    with pytest.raises(InputError, match="not in the User PATH"):
        core.run(V(tmp_path, action=core.REMOVE, folder=r"D:\nothing"), s, NOW, ENV, exists)
    with pytest.raises(InputError, match="Folder not found"):
        core.run(V(tmp_path, action=core.SET, name="X", value="1", backup=str(tmp_path / "no" / "b.txt")), s, NOW,
                 ENV, exists)
    assert "X" not in s.data[core.USER]                     # no backup, no change
