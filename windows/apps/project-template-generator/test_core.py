import json
import subprocess
import sys
import tomllib
from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 17)


def form(parent, **kw):
    v = {i.id: i.value for i in app.SPEC["inputs"]}
    v.update(parent=str(parent), name="Dukaan POS", description='Bills "fast" for corner shops', author="Ayesha Malik")
    v.update(kw)
    return v


def test_names_are_derived_by_hand():
    n = core.Names("  Dukaan   POS_tool ")
    assert (n.title, n.slug, n.module, n.camel) == ("Dukaan POS_tool", "dukaan-pos-tool", "dukaan_pos_tool", "DukaanPosTool")


def test_preview_writes_nothing(tmp_path):
    r = app.compute(form(tmp_path), TODAY)
    assert dict(r.items)["Status"] == "preview only, nothing written yet"
    assert [row[0] for row in r.rows] == [".gitignore", "LICENSE", "README.md", "pyproject.toml",
                                          "src/dukaan_pos/__init__.py", "src/dukaan_pos/__main__.py",
                                          "tests/test_dukaan_pos.py"]
    assert list(tmp_path.iterdir()) == []


def test_python_package_is_created_and_its_own_tests_pass(tmp_path):
    r = app.compute(form(tmp_path, action=core.CREATE), TODAY)
    root = tmp_path / "dukaan-pos"
    assert dict(r.items)["Files"] == "7"
    meta = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    assert meta["project"]["name"] == "dukaan-pos"
    assert meta["project"]["description"] == 'Bills "fast" for corner shops'  # quotes survive TOML
    assert (root / "LICENSE").read_text(encoding="utf-8").splitlines()[2] == "Copyright (c) 2026 Ayesha Malik"
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=root,
                         capture_output=True, text=True, timeout=120)
    assert "2 passed" in run.stdout, run.stdout + run.stderr


def test_other_layouts(tmp_path):
    (tmp_path / "a").mkdir()
    app.compute(form(tmp_path / "a", template=core.NODE, license="No license file", action=core.CREATE), TODAY)
    pkg = json.loads((tmp_path / "a" / "dukaan-pos" / "package.json").read_text(encoding="utf-8"))
    assert pkg["scripts"] == {"start": "node src/index.js", "test": "node --test"}
    assert pkg["license"] == "UNLICENSED" and pkg["private"] is True
    assert not (tmp_path / "a" / "dukaan-pos" / "LICENSE").exists()
    (tmp_path / "b").mkdir()
    r = app.compute(form(tmp_path / "b", template=core.DATA, action=core.CREATE, gitignore=False), TODAY)
    root = tmp_path / "b" / "dukaan-pos"
    assert (root / "data" / "raw" / ".gitkeep").is_file()
    assert dict(r.items)["Files"] == "10"
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=root,
                         capture_output=True, text=True, timeout=120)
    assert "1 passed" in run.stdout, run.stdout + run.stderr


def test_bad_names_and_full_folders_are_refused(tmp_path):
    with pytest.raises(InputError, match="reserved name on Windows"):
        app.compute(form(tmp_path, name="CON"), TODAY)
    with pytest.raises(InputError, match="comes with Python"):
        app.compute(form(tmp_path, name="json"), TODAY)
    with pytest.raises(InputError, match="Use only English letters"):
        app.compute(form(tmp_path, name="my/app"), TODAY)
    (tmp_path / "dukaan-pos").mkdir()
    (tmp_path / "dukaan-pos" / "notes.txt").write_text("mine", encoding="utf-8")
    with pytest.raises(InputError, match="already exists and has files"):
        app.compute(form(tmp_path, action=core.CREATE), TODAY)
    assert [p.name for p in (tmp_path / "dukaan-pos").iterdir()] == ["notes.txt"]
