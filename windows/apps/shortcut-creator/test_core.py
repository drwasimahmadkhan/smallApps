import base64
import os
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def setup(tmp_path):
    shop = tmp_path / "Shop"
    shop.mkdir()
    (shop / "accounts.xlsx").write_text("x")
    out = tmp_path / "Desk"
    out.mkdir()
    (out / "old.lnk").write_text("already here")
    return shop, out


def v(text, out, create=False):
    return {"targets": text, "where": app.OTHER, "folder": str(out), "create": create}


def test_preview_checks_every_line(tmp_path):
    shop, out = setup(tmp_path)
    text = "\n".join([
        str(shop / "accounts.xlsx"),                 # 1 file
        f"Shop files | {shop}",                      # 2 folder, own name
        "https://www.daraz.pk/orders",               # 3 web page, named after the site
        str(shop / "missing.docx"),                  # 4 not found
        "Shop\\accounts.xlsx",                       # 5 not a full path
        "https://",                                  # 6 not a web address
        f"old | {shop / 'accounts.xlsx'}",           # 7 old.lnk is already there
        f"Shop files | {shop / 'accounts.xlsx'}",    # 8 same name as line 2
        f"a:b | {shop}",                             # 9 bad name
    ])
    plans = core.plan(text, out)
    assert [(p.kind, p.name, p.status) for p in plans[:3]] == [
        ("file", "accounts.xlsx", "ready"), ("folder", "Shop files", "ready"), ("web", "daraz.pk", "ready")]
    assert plans[2].path == out / "daraz.pk.url" and plans[0].path == out / "accounts.xlsx.lnk"
    assert plans[3].status == "the file or folder was not found"
    assert plans[4].status.startswith("give the full path")
    assert plans[5].status.startswith("not a web address")
    assert plans[6].status.startswith("a shortcut with this name is already there")
    assert plans[7].status == "another line makes a shortcut with this name"
    assert plans[8].status.startswith("the name has a character Windows does not allow")
    r = app.compute(v(text, out))
    assert r.items[:2] == [("Ready to make", "3"), ("Problems", "6")]
    assert sorted(p.name for p in out.iterdir()) == ["old.lnk"]          # a preview makes nothing


def test_web_shortcut_file_is_written_and_never_replaced(tmp_path):
    shop, out = setup(tmp_path)
    r = app.compute(v("Bank | https://example.com/a?b=1", out, create=True), runner=lambda s: "")
    assert (out / "Bank.url").read_bytes() == b"[InternetShortcut]\r\nURL=https://example.com/a?b=1\r\n"
    assert r.items[0] == ("Shortcuts made", "1")
    again = app.compute(v("Bank | https://example.org", out, create=True), runner=lambda s: "")
    assert again.rows[0][4].startswith("a shortcut with this name is already there")
    assert b"example.com" in (out / "Bank.url").read_bytes()


def test_powershell_script_quotes_everything_safely(tmp_path):
    assert core.ps_quote("it's") == "'it''s'"
    assert core.ps_quote("Ali\u2019s $HOME `n") == "'Ali\u2019\u2019s $HOME `n'"      # nothing is expanded
    shop, out = setup(tmp_path)
    odd = shop / "Ali's 100% file.txt"
    odd.write_text("y")
    plans = core.plan(f"{odd}\n" + "\n".join(f"n{i} | {shop}" for i in range(15)), out)
    scripts = core.ps_scripts(plans)
    assert [b for _, b in scripts] == [list(range(15)), [15]]                     # batches of 15
    first = scripts[0][0]
    lnk = str(out / "Ali's 100% file.txt.lnk").replace("'", "''")
    tgt = str(odd).replace("'", "''")
    assert (f"[SmallAppsShortcut.Lnk]::Make('{lnk}', '{tgt}', '{str(shop)}'); 'OK|0'") in first
    assert base64.b64decode(core.encoded(first)).decode("utf-16-le") == first


def test_results_from_windows_are_read_back(tmp_path):
    shop, out = setup(tmp_path)
    text = f"A | {shop / 'accounts.xlsx'}\nB | {shop}\nC | {shop}"

    def fake_windows(script):
        (out / "A.lnk").write_bytes(b"L\0\0\0")          # what Windows would have written
        return "OK|0\r\nERR|1|Access is denied.\r\n"   # nothing said about line 3

    r = app.compute(v(text, out, create=True), runner=fake_windows)
    assert [row[4] for row in r.rows] == ["made", "Windows could not make it: Access is denied.",
                                          "not made: PowerShell could not run"]
    assert r.items[:2] == [("Shortcuts made", "1"), ("Not made", "2")]


def test_lnk_needs_windows(tmp_path):
    if os.name == "nt":
        pytest.skip("on Windows the real PowerShell would run")
    shop, out = setup(tmp_path)
    r = app.compute(v(str(shop), out, create=True))
    assert r.rows[0][4] == "shortcuts to files and folders can only be made on Windows"


def test_bad_input_is_refused(tmp_path):
    shop, out = setup(tmp_path)
    with pytest.raises(InputError, match="at least one file, folder or web address"):
        app.compute(v(" \n# only a comment", out))
    with pytest.raises(InputError, match="one \"|\" only"):
        app.compute(v("a | b | c", out))
    with pytest.raises(InputError, match="Folder not found"):
        app.compute(v(str(shop), tmp_path / "nope"))
    with pytest.raises(InputError, match="where to put"):
        app.compute({"targets": str(shop), "where": "Taskbar", "folder": "", "create": False})
    with pytest.raises(InputError, match="at most 300"):
        core.parse_lines("\n".join(f"https://e.com/{i}" for i in range(301)))
