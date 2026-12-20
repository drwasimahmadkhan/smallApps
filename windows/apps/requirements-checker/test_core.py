from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

REQS = """# web app
Django>=4.2,<5.0
requests==2.31.0   # pinned on purpose
numpy~=1.26
-r dev.txt
flask
git+https://github.com/example/tool.git#egg=tool
pywin32>=306 ; sys_platform == "win32"
"""
INSTALLED = {"Django": "4.2.7", "requests": "2.31.0", "numpy": "1.26.4", "pytest": "8.0.0", "black": "24.1.0",
             "pywin32": "306"}


PYPI = {
    "django": ["4.2.7", "4.2.16", "5.0", "5.1.3", "5.2a1"],
    "requests": ["2.31.0", "2.32.0!yanked", "2.32.3"],
    "numpy": ["1.26.4", "2.0.0", "2.1.3"],
    "pytest": ["7.4.0", "8.0.0", "8.3.4"],
    "black": ["23.1.0", "24.1.0"],
    "flask": ["3.0.0", "3.1.0"],
    "pywin32": ["306", "308"],
}


def fake_pypi(name):
    if name not in PYPI:
        return None
    rel = {}
    for v in PYPI[name]:
        ver, _, flag = v.partition("!")
        rel[ver] = [{"filename": f"{name}-{ver}.whl", "yanked": flag == "yanked"}]
    return {"info": {"version": PYPI[name][-1]}, "releases": rel}


def offline(name):
    raise ConnectionError("no internet")


@pytest.fixture
def project(tmp_path):
    (tmp_path / "requirements.txt").write_text(REQS, encoding="utf-8")
    (tmp_path / "dev.txt").write_text("pytest>=7\nblack==24.1.0\n", encoding="utf-8")
    sp = tmp_path / "venv" / "Lib" / "site-packages"
    sp.mkdir(parents=True)
    for name, ver in INSTALLED.items():
        d = sp / f"{name}-{ver}.dist-info"
        d.mkdir()
        (d / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {name}\nVersion: {ver}\n\nlong text\n", encoding="utf-8")
    return tmp_path


def form(project, **kw):
    v = {"file": str(project / "requirements.txt"), "env": str(project / "venv"), "pypi": True, "pre": False}
    v.update(kw)
    return v


def status(r, name):
    return next(row for row in r.rows if row[0] == name)


def test_pep440_order_and_specifiers():
    order = "1.0.dev1 1.0a1 1.0a2.dev3 1.0b1 1.0rc1 1.0 1.0.post1.dev0 1.0.post1 1.0.1 1.10 1!0.5".split()
    assert sorted(order, key=lambda t: core.Version(t).key) == order
    assert core.Version("1.0") == core.Version("1.0.0")
    ok = lambda spec, vs: [v for v in vs if core.Spec(spec).contains(core.Version(v))]
    assert ok("~=1.4.2", ["1.4.1", "1.4.2", "1.4.9", "1.5"]) == ["1.4.2", "1.4.9"]
    assert ok("==1.4.*", ["1.4", "1.4.7", "1.40", "1.5"]) == ["1.4", "1.4.7"]
    assert ok("<3.0", ["2.9", "3.0rc1", "3.0"]) == ["2.9"]
    assert ok(">1.0", ["1.0.post1", "1.0.1"]) == ["1.0.1"]


def test_installed_against_pypi(project):
    r = app.compute(form(project), fetch=fake_pypi)
    items = dict(r.items)
    # Django, pytest and pywin32 can be upgraded; requests (==) and numpy (~=1.26) are held back by their lines
    assert items["Outdated"] == "5"
    assert items["Not installed or wrong version"] == "1"  # flask
    assert items["Up to date"] == "1"                      # black
    assert items["Packages checked"] == "7"
    assert status(r, "Django")[2:6] == ["4.2.7", "5.1.3", "4.2.16",
                                        "Outdated: 4.2.7 → 4.2.16 allowed by your requirement (newest 5.1.3)"]
    assert status(r, "requests")[3] == "2.32.3"  # the yanked 2.32.0 is skipped
    assert status(r, "numpy")[5] == "Outdated: newest is 2.1.3, but ~=1.26 keeps 1.26.4"
    assert status(r, "pywin32")[5].endswith('(only when sys_platform == "win32")')
    assert r.text.endswith("python -m pip install --upgrade Django pytest pywin32")
    assert any("editable or URL" in row[5] for row in r.rows)


def test_offline_and_pypi_only(project):
    r = app.compute(form(project), fetch=offline)
    assert "could not be reached" in r.note
    assert status(r, "flask")[5] == "Not installed"
    assert status(r, "Django")[5] == "Could not reach PyPI"
    r = app.compute(form(project, env=""), fetch=fake_pypi)
    assert status(r, "requests")[5] == "Pinned 2.31.0; newest is 2.32.3"
    assert status(r, "flask")[5] == "Any version allowed; newest is 3.1.0"
    assert status(r, "Django")[5] == "Newest 5.1.3 is outside >=4.2,<5.0"
    # pre-releases count only when asked
    assert status(app.compute(form(project, env="", pre=True), fetch=fake_pypi), "Django")[3] == "5.2a1"


def test_wrong_installed_version_and_pyproject(project):
    d = project / "venv" / "Lib" / "site-packages" / "numpy-1.26.4.dist-info"
    (d / "METADATA").write_text("Name: numpy\nVersion: 2.1.3\n", encoding="utf-8")
    r = app.compute(form(project, pypi=False))
    assert status(r, "numpy")[5] == "Installed 2.1.3 does not match ~=1.26"
    (project / "pyproject.toml").write_text('[project]\nname = "shop"\ndependencies = ["requests>=2.30", "Black"]\n',
                                            encoding="utf-8")
    r = app.compute(form(project, file=str(project / "pyproject.toml")), fetch=fake_pypi)
    assert [row[0] for row in r.rows] == ["requests", "Black"]
    assert status(r, "requests")[5] == "Outdated: 2.31.0 → 2.32.3 allowed by your requirement"


def test_bad_input_is_refused(project):
    with pytest.raises(InputError, match="tick Check PyPI"):
        app.compute(form(project, env="", pypi=False))
    with pytest.raises(InputError, match="File not found"):
        app.compute(form(project, file=str(project / "nope.txt")))
    with pytest.raises(InputError, match="No installed packages"):
        app.compute(form(project, env=str(project)))
    (project / "bad.txt").write_text("numpy~=1\nrequests>=two\n", encoding="utf-8")
    with pytest.raises(InputError, match="No packages found in bad.txt. 2 line"):
        app.compute(form(project, file=str(project / "bad.txt")), fetch=fake_pypi)
