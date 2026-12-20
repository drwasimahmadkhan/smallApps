import os
import sys
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.files import WalkStats
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

HOME = str(Path(sys.executable).parent)        # a folder that really holds a Python


def form(**kw):
    v = {"action": core.FIND, "folder": "", "depth": 6, "sizes": True, "name": ".venv", "python": "",
         "system": False, "without_pip": False, "upgrade": False, "install": False, "requirements": "requirements.txt"}
    v.update(kw)
    return v


def fake_venv(folder: Path, home: str = HOME, version: str = "3.12.1", pkgs=(), windows=True) -> Path:
    folder.mkdir(parents=True)
    (folder / "pyvenv.cfg").write_bytes(f"home = {home}\ninclude-system-site-packages = false\n"
                                        f"version = {version}\n".encode())
    exe = folder / ("Scripts/python.exe" if windows else "bin/python")
    exe.parent.mkdir()
    exe.write_bytes(b"x" * 100)
    sp = folder / ("Lib/site-packages" if windows else "lib/python3.12/site-packages")
    sp.mkdir(parents=True)
    for name, ver in pkgs:
        d = sp / f"{name.replace('-', '_')}-{ver}.dist-info"
        d.mkdir()
        (d / "METADATA").write_bytes(f"Metadata-Version: 2.1\nName: {name}\nVersion: {ver}\n\nName: not this\n".encode())
    return folder


def test_reading_pyvenv_cfg_and_the_py_launcher_list():
    cfg = core.parse_cfg("home = C:\\Python312\ninclude-system-site-packages = false\n"
                         "version_info = 3.12.1.final.0\n# note = x\nbroken line\n")
    assert cfg == {"home": "C:\\Python312", "include-system-site-packages": "false",
                   "version_info": "3.12.1.final.0"}
    assert core.cfg_version(cfg) == "3.12.1" and core.cfg_version({"version": "3.9"}) == "3.9"
    assert core.cfg_version({}) == "unknown"
    new = (" -V:3.12 *        C:\\Users\\Ali\\AppData\\Local\\Programs\\Python\\Python312\\python.exe\n"
           " -V:3.11          C:\\Python311\\python.exe\n")
    old = "Installed Pythons found by py Launcher for Windows\n -3.9-64 *      C:\\Python39\\python.exe\n"
    assert core.parse_py_list(new) == [
        {"tag": "3.12", "default": True, "path": "C:\\Users\\Ali\\AppData\\Local\\Programs\\Python\\Python312\\python.exe"},
        {"tag": "3.11", "default": False, "path": "C:\\Python311\\python.exe"}]
    assert core.parse_py_list(old) == [{"tag": "3.9-64", "default": True, "path": "C:\\Python39\\python.exe"}]
    assert core.parse_version("Python 3.12.1\r\n") == (3, 12, 1) and core.parse_version("bash: no") is None


def test_finds_venvs_with_their_state_packages_and_size(tmp_path):
    fake_venv(tmp_path / "shop" / ".venv", pkgs=[("requests", "2.32.3"), ("Django", "5.1"), ("typing_extensions", "4.12.2")])
    fake_venv(tmp_path / "old" / "env", home=str(tmp_path / "gone" / "Python38"), version="3.8.10", windows=False)
    fake_venv(tmp_path / "web" / "node_modules" / "venv")                 # skipped folder
    (tmp_path / "shop" / ".venv" / "Lib" / "site-packages" / "x").mkdir()  # not searched inside a venv
    (tmp_path / "shop" / ".venv" / "Lib" / "site-packages" / "x" / "pyvenv.cfg").write_bytes(b"home = x")
    stats = WalkStats()
    found = core.find_venvs(tmp_path, stats)
    assert [f.relative_to(tmp_path).as_posix() for f in found] == ["old/env", "shop/.venv"]
    assert stats.skipped == 1
    shop = core.describe(tmp_path / "shop" / ".venv")
    assert (shop["version"], shop["state"], shop["packages"]) == ("3.12.1", "OK", 3)
    # by hand: python.exe 100 + pyvenv.cfg (62 + home) + METADATA 69 + 64 + 78 (55 + name + version) + x/pyvenv.cfg 8
    assert shop["files"] == 6 and shop["size"] == 100 + 62 + len(HOME.encode()) + 211 + 8
    old = core.describe(tmp_path / "old" / "env")
    assert old["state"] == "broken: the Python it was made from is gone" and old["version"] == "3.8.10"
    assert core.packages(tmp_path / "shop" / ".venv") == [("Django", "5.1"), ("requests", "2.32.3"),
                                                         ("typing_extensions", "4.12.2")]
    res = app.compute(form(folder=str(tmp_path)))
    assert dict(res.items)["Venvs found"] == "2" and dict(res.items)["Broken"] == "1"
    assert res.rows[0][0].endswith(".venv") and res.rows[0][3] == 3          # biggest first
    pk = app.compute(form(action=core.PACKAGES, folder=str(tmp_path / "shop" / ".venv")))
    assert pk.text == "Django==5.1\nrequests==2.32.3\ntyping_extensions==4.12.2\n"


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="no symlinks")
def test_linked_folders_are_not_followed(tmp_path):
    fake_venv(tmp_path / "real" / ".venv")
    try:
        os.symlink(tmp_path / "real", tmp_path / "link", target_is_directory=True)
    except OSError:
        pytest.skip("symlinks not allowed here")
    stats = WalkStats()
    assert [f.name for f in core.find_venvs(tmp_path, stats)] == [".venv"]
    assert stats.links == 1


def test_creates_a_real_venv_and_never_reuses_a_full_folder(tmp_path):
    res = app.compute(form(action=core.CREATE, folder=str(tmp_path), name="env one", without_pip=True))
    target = tmp_path / "env one"
    items = dict(res.items)
    assert items["Made"] == str(target) and (target / "pyvenv.cfg").is_file()
    assert items["Python"] == ".".join(map(str, sys.version_info[:3]))
    info = core.describe(target)
    assert info["state"] == "OK" and info["packages"] == 0
    with pytest.raises(InputError, match="already exists and has files"):
        app.compute(form(action=core.CREATE, folder=str(tmp_path), name="env one", without_pip=True))
    question = app.confirm(form(action=core.CREATE, folder=str(tmp_path), name="env two", install=True))
    assert question.startswith(f"Make a new virtual environment in {tmp_path / 'env two'}?") and "internet" in question
    assert app.confirm(form()) is None
    assert core.create_command("py.exe", Path("C:/p/.venv"), system_site=True, upgrade_deps=True) == \
        ["py.exe", "-m", "venv", "--system-site-packages", "--upgrade-deps", str(Path("C:/p/.venv"))]


def test_bad_input_is_refused_with_a_reason(tmp_path):
    with pytest.raises(InputError, match="cannot be a folder name"):
        core.venv_name("my:env")
    with pytest.raises(InputError, match="does not allow"):
        core.venv_name("con")
    with pytest.raises(InputError, match="Type a name"):
        core.venv_name("  ")
    with pytest.raises(InputError, match="How deep"):
        app.compute(form(folder=str(tmp_path), depth="lots"))
    with pytest.raises(InputError, match="Folder not found"):
        app.compute(form(folder=str(tmp_path / "missing")))
    with pytest.raises(InputError, match="not a virtual environment"):
        app.compute(form(action=core.PACKAGES, folder=str(tmp_path)))
    with pytest.raises(InputError, match="Python not found"):
        app.compute(form(action=core.CREATE, folder=str(tmp_path), python=str(tmp_path / "nope.exe")))
    with pytest.raises(InputError, match="untick \"Without pip\""):
        (tmp_path / "requirements.txt").write_text("requests\n")
        app.compute(form(action=core.CREATE, folder=str(tmp_path), install=True, without_pip=True))
    with pytest.raises(InputError, match="not a Python program"):
        (tmp_path / "setup.exe").write_bytes(b"MZ")
        app.compute(form(action=core.CREATE, folder=str(tmp_path), python=str(tmp_path / "setup.exe")))
    with pytest.raises(InputError, match="Updating pip needs pip"):
        core.create_command("python", tmp_path, without_pip=True, upgrade_deps=True)
    with pytest.raises(InputError, match="needs Python 3.9"):
        core.create_command("python", tmp_path, upgrade_deps=True, version=(3, 8, 10))
