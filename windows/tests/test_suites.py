"""Category suites (windows/suites/<suite>): every Windows app is in exactly one suite of its own catalog
category, loads through the suite's loader without clashing with another member's core.py, opens the way its
own __main__ does, and the suite's .exe gets every member's files, requirements and build options."""
import ast
import json
import re
import sys
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win import suite as S
from smallapps_win.spec import validate_spec

ROOT = Path(__file__).resolve().parents[2]
WIN = ROOT / "windows"
APPS = sorted(p.name for p in (WIN / "apps").iterdir() if p.is_dir())
SUITES = [d.name for d in S.suite_dirs(WIN)]
CATALOG = {i["slug"]: i for i in json.loads((ROOT / "catalog" / "ideas.json").read_text(encoding="utf-8"))["ideas"]
           if i["platform"] == "windows"}
sys.path.insert(0, str(WIN / "tools"))
import suite_build  # noqa: E402


def suite(slug):
    return S.read_suite(slug, WIN)


def test_nine_suites_one_per_category():
    names = {suite(s).name for s in SUITES}
    assert names == {i["category"] for i in CATALOG.values()}
    assert len(SUITES) == 9
    assert names == {"Business", "Developer Tools", "Documents & PDF", "Education", "Files & Folders",
                     "Images & Media", "Productivity", "Security & Privacy", "System & Maintenance"}


def test_every_app_is_in_exactly_one_suite_of_its_category():
    seen = {}
    for s in SUITES:
        su = suite(s)
        for m in su.members:
            assert m not in seen, f"{m} is in {seen.get(m)} and {s}"
            seen[m] = s
            assert (WIN / "apps" / m / "app.py").is_file(), f"{s}: {m} is not an app folder"
            assert CATALOG[m]["category"] == su.name, f"{m} is a {CATALOG[m]['category']} app, not {su.name}"
        assert all(ms for _g, ms in su.groups), f"{s} has an empty group"
    assert sorted(seen) == APPS  # all 300 apps are reachable from a suite


def test_suite_slugs_and_exe_names_do_not_clash_with_apps():
    """build.bat and run.bat take an app or a suite by folder name, and every exe lands in one dist folder."""
    assert not set(SUITES) & set(APPS)
    app_exes = {re.sub(r"[^A-Za-z0-9]+", "", i["name"].title()) for i in CATALOG.values()}
    exes = [S.exe_name(suite(s)) for s in SUITES]
    assert len(set(exes)) == len(exes) and not set(exes) & app_exes
    assert S.exe_name(suite("files-folders")) == "FilesFoldersSuite"
    assert S.exe_name(suite("documents-pdf")) == "DocumentsPdfSuite"


@pytest.mark.parametrize("slug", SUITES)
def test_members_load_without_clashing(slug):
    """Every member's SPEC loads through the suite's loader, and each app's `core` is its OWN core.py: no two
    members share a module, and loading them leaves no global `core` behind for the next one to pick up."""
    su = suite(slug)
    before = sys.modules.get("core")
    members = S.load_members(su, WIN)
    assert sys.modules.get("core") is before
    cores, apps = set(), set()
    for m in members:
        assert not m.error, f"{m.slug}: {m.error}"
        validate_spec(m.spec)
        assert m.spec["slug"] == m.slug
        assert (m.name, m.tagline) == (CATALOG[m.slug]["name"], CATALOG[m.slug]["tagline"])
        assert Path(m.module.__file__).resolve() == (WIN / "apps" / m.slug / "app.py").resolve()
        core = m.module.core
        assert Path(core.__file__).resolve() == (WIN / "apps" / m.slug / "core.py").resolve(), m.slug
        assert core.__name__ == f"smallapp_{m.slug.replace('-', '_')}_core"
        cores.add(id(core))
        apps.add(id(m.module))
    assert len(cores) == len(apps) == len(members)


def test_module_names_are_unique_across_all_apps():
    """The loader names modules after the folder with '-' turned into '_'; no two folders may map to one name."""
    names = [a.replace("-", "_") for a in APPS]
    assert len(set(names)) == len(names)


def test_two_apps_with_core_py_keep_their_own(tmp_path):
    """Two apps whose core.py define the same names: each app.py sees its own, whichever loads first."""
    for slug, word in (("app-one", "one"), ("app-two", "two")):
        d = tmp_path / "apps" / slug
        d.mkdir(parents=True)
        (d / "core.py").write_text(f"WORD = {word!r}\n", encoding="utf-8")
        (d / "app.py").write_text(
            "import core\n\nSPEC = {'slug': %r, 'name': %r, 'tagline': 'x', 'inputs': [], "
            "'compute': lambda v: core.WORD}\n" % (slug, word.title()), encoding="utf-8")
    one = S.load_member("app-one", "G", tmp_path)
    two = S.load_member("app-two", "G", tmp_path)
    assert (one.spec["compute"]({}), two.spec["compute"]({})) == ("one", "two")
    assert one.module.core is not two.module.core
    for m in (one, two):
        sys.modules.pop(m.module.__name__, None)
        sys.modules.pop(m.module.core.__name__, None)


def test_a_broken_member_is_reported_not_fatal(tmp_path):
    d = tmp_path / "apps" / "bad-app"
    d.mkdir(parents=True)
    (d / "app.py").write_text("raise RuntimeError('boom')\n", encoding="utf-8")
    m = S.load_member("bad-app", "G", tmp_path)
    assert m.module is None and "boom" in m.error
    with pytest.raises(RuntimeError, match="could not be loaded"):
        S.prepare(m)
    sys.modules.pop("smallapp_bad_app_app", None)


def test_parse_suite_rules():
    su = S.parse_suite("# c\nname: Demo\n[A]\nx-1\n\n[B]\ny\nz\n", "demo")
    assert su.name == "Demo" and su.groups == [("A", ["x-1"]), ("B", ["y", "z"])] and su.members == ["x-1", "y", "z"]
    for bad, msg in (("[A]\nx\n", "no 'name:'"), ("name: D\nx\n", "before any"),
                     ("name: D\n[A]\nx\n[B]\nx\n", "twice"), ("name: D\n[A]\nNot an app\n", "not an app")):
        with pytest.raises(ValueError, match=msg):
            S.parse_suite(bad)


def _m(slug, name, tagline, group):
    return S.Member(slug, group, name, tagline)


def test_search_matching():
    ms = [_m("pdf-merger", "PDF Merger", "Combine PDFs in any order", "PDF pages"),
          _m("pdf-password-protect", "PDF Password Protect", "Add a password to a PDF", "PDF passwords"),
          _m("password-generator-desktop", "Password Generator (desktop)", "Strong passwords offline", "Keys"),
          _m("csv-merger", "CSV Merger", "Combine CSV files with the same columns", "Merge")]
    slugs = lambda q: [m.slug for m in S.search(q, ms)]  # noqa: E731
    assert slugs("") == [m.slug for m in ms]                         # empty: everything, in suite order
    assert slugs("   ") == [m.slug for m in ms]
    assert slugs("pdf pass") == ["pdf-password-protect"]           # every word must match
    assert slugs("PASSWORD") == ["pdf-password-protect", "password-generator-desktop"]  # any case
    assert slugs("merg") == ["pdf-merger", "csv-merger"]           # word starts
    assert slugs("erger") == []                                     # not the middle of a word
    assert slugs("combine") == ["pdf-merger", "csv-merger"]        # tagline
    assert slugs("keys") == ["password-generator-desktop"]         # group name
    assert slugs("offline") == ["password-generator-desktop"]
    # a name match comes before a tagline-only match
    assert slugs("pdf") == ["pdf-merger", "pdf-password-protect"]
    assert slugs("columns csv") == ["csv-merger"]
    assert slugs("xyz") == []


def test_search_finds_real_members():
    members = S.load_members(suite("documents-pdf"), WIN)
    hits = [m.slug for m in S.search("pdf password", members)]
    assert hits[0] == "pdf-password-protect"                      # the name matches both words: first
    assert set(hits) == {"pdf-password-protect", "pdf-unlocker-own-files", "pdf-metadata-editor",
                         "pdf-text-extractor", "table-extractor-from-pdf"}  # the rest: by group "PDF passwords"
    assert "pdf-unlocker-own-files" in [m.slug for m in S.search("unlock", members)]
    found = S.search("barcode", S.load_members(suite("business"), WIN))
    assert [m.slug for m in found] == ["barcode-scanner-billing"]


def _main_block(slug):
    src = (WIN / "apps" / slug / "app.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in tree.body:
        if isinstance(node, ast.If) and "__main__" in ast.unparse(node.test):
            return [ast.unparse(n) for n in node.body]
    raise AssertionError(f"{slug} has no __main__ block")


PLAIN = {"from smallapps_win.gui import run", "run(SPEC)", "from smallapps_win.gui import run as run_window",
         "run_window(SPEC)"}


def test_every_main_block_is_one_the_suite_reproduces():
    """The suite opens an app with gui.run's own steps. Anything else an app's __main__ does must be known to the
    suite (REAL_FLAG, RUN_FLAG), so no app works differently inside a suite."""
    real, run_flag = set(), set()
    for a in APPS:
        extra = [line for line in _main_block(a) if line not in PLAIN]
        if not extra:
            continue
        if extra == ["REAL = True"]:
            real.add(a)
        elif "--run" in extra[0] and "core.cli(sys.argv[1:], datetime.now())" in extra[0]:
            run_flag.add(a)
        else:
            raise AssertionError(f"{a}: the suite does not know what its __main__ does: {extra}")
    assert real == set(S.REAL_FLAG) and run_flag == set(S.RUN_FLAG)


def test_prepare_sets_real_like_the_app_itself():
    for a in S.REAL_FLAG:
        m = S.load_member(a, "", WIN)
        old = m.module.REAL
        try:
            m.module.REAL = False
            assert S.prepare(m) is m.module.SPEC
            assert m.module.REAL is True
        finally:
            m.module.REAL = old
    m = S.load_member("alarm-clock", "", WIN)
    assert S.prepare(m) is m.module.SPEC and not hasattr(m.module, "REAL")


def test_run_flag_goes_to_the_backup_scheduler():
    su = suite("files-folders")
    assert "backup-scheduler" in su.members
    assert S.run_flag_member(su, ["FilesFoldersSuite.exe"]) is None
    assert S.run_flag_member(su, ["x.exe", "--run", "--source", "a"]) == "backup-scheduler"
    assert S.run_flag_member(suite("business"), ["x.exe", "--run"]) is None
    # the member's own command-line entry is reachable through the suite's loader
    code, msg = S.load_member("backup-scheduler", "", WIN).module.core.cli(["--run", "--bogus"], None)
    assert code == 2 and "--bogus" in msg


def test_requirements_union(tmp_path):
    for slug, lines in (("a", "Pillow==13.0.0\n# note\n\npypdf==7.4.0\n"), ("b", "pillow==13.0.0\n"),
                        ("c", "numpy==2.5.3\nPillow==13.0.0\n"), ("d", None)):
        d = tmp_path / "apps" / slug
        d.mkdir(parents=True)
        if lines is not None:
            (d / "requirements.txt").write_text(lines, encoding="utf-8")
    assert S.requirements_union(["a", "c", "d"], tmp_path) == ["numpy==2.5.3", "Pillow==13.0.0", "pypdf==7.4.0"]
    assert S.requirements_union(["d"], tmp_path) == []
    with pytest.raises(ValueError, match="pillow==13.0.0"):  # same package, written another way
        S.requirements_union(["a", "b"], tmp_path)
    (tmp_path / "apps" / "b" / "requirements.txt").write_text("Pillow==12.0.0\n", encoding="utf-8")
    with pytest.raises(ValueError, match="12.0.0"):
        S.requirements_union(["a", "b"], tmp_path)


@pytest.mark.parametrize("slug", SUITES)
def test_suite_requirements_file_is_the_union(slug):
    su = suite(slug)
    want = sorted({ln for m in su.members for ln in S.read_requirements(WIN / "apps" / m / "requirements.txt")},
                  key=str.lower)
    assert S.requirements_union(su.members, WIN) == want
    assert (WIN / "suites" / slug / "requirements.txt").read_text(encoding="utf-8") == S.requirements_text(su, WIN), \
        "run: python windows/tools/suite_build.py --write-requirements"
    pinned = set(S.read_requirements(WIN / "requirements.txt"))
    assert set(want) <= pinned  # build.bat installs these pins too


def test_build_extra_union(tmp_path):
    for slug, text in (("a", "--collect-submodules cv2\n"), ("b", "--collect-submodules cv2 --hidden-import x\n"),
                       ("c", "--collect-submodules PIL\n")):
        d = tmp_path / "apps" / slug
        d.mkdir(parents=True)
        (d / "build_extra.txt").write_text(text, encoding="utf-8")
    (tmp_path / "apps" / "d").mkdir()
    assert S.build_extra_union(["a", "b", "c", "d"], tmp_path) == [
        "--collect-submodules", "cv2", "--hidden-import", "x", "--collect-submodules", "PIL"]


@pytest.mark.parametrize("slug", SUITES)
def test_build_command_holds_every_member(slug):
    su = suite(slug)
    args = suite_build.pyinstaller_args(slug, WIN)
    assert args[-1].endswith(str(Path("suites") / slug / "app.py"))
    assert args[args.index("--name") + 1] == S.exe_name(su)
    datas = [args[i + 1] for i, a in enumerate(args) if a == "--add-data"]
    for m in su.members:
        for f in ("app.py", "core.py"):
            src = str(WIN / "apps" / m / f)
            assert any(d.startswith(src) and d.endswith(f"apps/{m}") for d in datas), f"{m}/{f} not bundled"
        assert not any(f"{m}{'/'}test_" in d.replace("\\", "/") for d in datas)
    assert any(d.endswith(f"suites/{slug}") and "suite.txt" in d for d in datas)
    hidden = {args[i + 1] for i, a in enumerate(args) if a == "--hidden-import"}
    assert {"smallapps_win.suite_gui", "smallapps_win.gui", "smallapps_win.live"} <= hidden
    assert "core" not in hidden and "__future__" not in hidden
    # every build_extra option of a member is in the suite's command
    for m in su.members:
        p = WIN / "apps" / m / "build_extra.txt"
        if p.is_file():
            extra = p.read_text(encoding="utf-8").split()
            assert any(args[i:i + len(extra)] == extra for i in range(len(args))), f"{m}: {extra}"


def test_hidden_imports_cover_lazy_imports(tmp_path):
    d = tmp_path / "apps" / "x"
    d.mkdir(parents=True)
    (d / "core.py").write_text("import json\n", encoding="utf-8")
    (d / "app.py").write_text("from __future__ import annotations\nimport core\nfrom PIL import Image, ImageOps\n"
                              "def f():\n    import wave\n    from datetime import datetime\n", encoding="utf-8")
    (d / "test_core.py").write_text("import pytest\n", encoding="utf-8")
    mods = S.hidden_imports(["x"], tmp_path, exists=lambda n: n in ("PIL.Image", "PIL.ImageOps"))
    assert mods == ["PIL", "PIL.Image", "PIL.ImageOps", "datetime", "json", "wave"]


def test_images_suite_bundles_its_libraries():
    hidden = set(S.hidden_imports(suite("images-media").members, WIN, exists=lambda n: True))
    assert {"PIL", "cv2", "numpy", "smallapps_win.images"} <= hidden
    assert "pypdf" in set(S.hidden_imports(suite("documents-pdf").members, WIN, exists=lambda n: True))


def test_suite_app_files_are_small_and_lazy():
    for s in SUITES:
        src = (WIN / "suites" / s / "app.py").read_text(encoding="utf-8")
        assert f'SUITE = "{s}"' in src
        head = src.split('if __name__ == "__main__":')[0]
        assert "tkinter" not in head and "suite_gui" not in head
    logic = S.imported_modules(WIN / "shared" / "smallapps_win" / "suite.py")
    assert not {m for m in logic if m.split(".")[0] == "tkinter" or m.endswith("suite_gui")}


def test_suite_window_builds(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from smallapps_win import live
    monkeypatch.setattr(live, "app_data_dir", lambda slug: tmp_path / slug)  # a live window saves its state
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    try:
        from smallapps_win.suite_gui import SuiteWindow, open_app
        root.withdraw()
        su = suite("productivity")
        w = SuiteWindow(root, su, S.load_members(su, WIN))
        root.update_idletasks()
        assert len(list(w._app_rows())) == len(su.members)
        w.query.set("alarm")
        assert [r[4:] for r in w._app_rows()] == ["alarm-clock"]
        for slug in ("alarm-clock", "calculator-with-history"):  # a live-window app and a form app
            top = open_app(root, S.prepare(w.by_slug[slug]))
            root.update_idletasks()
            top.destroy()
    finally:
        root.destroy()
