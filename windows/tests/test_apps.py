"""Contract tests for EVERY Windows app (run in CI on Linux and Windows).

- app.py defines SPEC matching the catalog and loads without tkinter;
- the GUI is only imported under `if __name__ == "__main__"`;
- where tkinter exists (Windows CI), the window builds and closes cleanly.
"""
import json
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import INPUT_TYPES, validate_spec

ROOT = Path(__file__).resolve().parents[2]
APPS = sorted(p for p in (ROOT / "windows" / "apps").iterdir() if p.is_dir())
CATALOG = {i["slug"]: i for i in json.loads((ROOT / "catalog" / "ideas.json").read_text(encoding="utf-8"))["ideas"]
           if i["platform"] == "windows"}


@pytest.mark.parametrize("app_dir", APPS, ids=[p.name for p in APPS])
def test_spec_matches_catalog(app_dir):
    mod = loader.load(app_dir / "app.py")
    spec = mod.SPEC
    validate_spec(spec)
    idea = CATALOG[app_dir.name]
    assert spec["slug"] == app_dir.name
    assert spec["name"] == idea["name"]
    assert spec["tagline"] == idea["tagline"]
    assert idea["status"] == "built"
    for inp in spec["inputs"]:
        assert inp.type in INPUT_TYPES


@pytest.mark.parametrize("app_dir", APPS, ids=[p.name for p in APPS])
def test_gui_import_is_lazy(app_dir):
    src = (app_dir / "app.py").read_text(encoding="utf-8")
    head = src.split('if __name__ == "__main__":')[0]
    assert "smallapps_win.gui" not in head and "import tkinter" not in head
    assert 'if __name__ == "__main__":' in src


@pytest.mark.parametrize("app_dir", APPS, ids=[p.name for p in APPS])
def test_window_builds(app_dir):
    tk = pytest.importorskip("tkinter")
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    try:
        from smallapps_win.gui import SpecApp
        root.withdraw()
        SpecApp(root, loader.load(app_dir / "app.py").SPEC)
        root.update_idletasks()
    finally:
        root.destroy()


def test_book_files_that_start_new_books_take_a_new_name():
    """A book whose help says a new name starts a new book gets a Browse… dialog that accepts a new name."""
    switched = []
    for app_dir in APPS:
        for inp in loader.load(app_dir / "app.py").SPEC["inputs"]:
            h = inp.help.lower()
            if inp.type == "file" and ("type a new name to start" in h or "start a new book" in h):
                assert inp.new_ok, f"{app_dir.name}: {inp.id} should use new_ok=True"
                switched.append(app_dir.name)
    assert len(switched) >= 20
