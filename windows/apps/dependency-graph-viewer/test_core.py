from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

FILES = {
    "shop/__init__.py": "",
    "shop/billing.py": "import os\nfrom shop import stock\nfrom .tax import rate\nimport requests\n",
    "shop/stock.py": "from . import billing\nimport numpy as np\nfrom PIL import Image\n",
    "shop/tax.py": ("from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from shop.billing import Bill\n"
                    "rate = 0.18\ndef later():\n    from shop import stock\n"),
    "shop/bad.py": "from ... import nothing\n",
    "tools/run.py": "import helpers\nimport shop.billing\n",
    "tools/helpers.py": "import json\n",
    "broken.py": "def x(:\n    pass\n",
    ".venv/lib/site.py": "import shop\n",          # a venv: skipped
    "build/lib/shop/old.py": "import shop\n",      # build output: skipped
}


@pytest.fixture
def proj(tmp_path):
    for rel, text in FILES.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode())
    return tmp_path


def show(root, **kw):
    v = {"folder": str(root), "view": core.TABLE, "module": "", "format": core.DOT, "external": False, "save": False,
         "save_to": ""}
    v.update(kw)
    return app.compute(v)


def test_modules_links_and_packages_worked_out_by_hand(proj):
    res = show(proj)
    items = dict(res.items)
    # 8 modules; links: billing->stock, billing->tax, stock->billing, tax->billing (typing), tax->stock (lazy),
    # run->helpers (script folder), run->shop.billing = 7
    assert items == {"Modules": "8", "Links between them": "7", "Third-party packages": "3", "Import cycles": "1",
                     "Problems": "2"}
    rows = {r[0]: r for r in res.rows}
    assert sorted(rows) == ["broken", "shop", "shop.bad", "shop.billing", "shop.stock", "shop.tax", "tools.helpers",
                            "tools.run"]
    assert rows["shop.tax"][3] == "shop.billing (typing), shop.stock (lazy)"
    assert rows["tools.run"][3] == "shop.billing, tools.helpers"
    assert rows["shop.billing"][4] == 3 and rows["shop.stock"][5] == "PIL, numpy"
    assert rows["shop.tax"][2] == 6 and "cannot be parsed (line 1)" in rows["broken"][6]
    assert "goes above the project folder" in res.text


def test_cycles_count_only_imports_made_while_loading(proj):
    res = show(proj, view=core.CYCLES)
    assert res.rows == [[1, 2, "shop.billing \u2192 shop.stock \u2192 shop.billing"]]
    third = show(proj, view=core.THIRD)
    assert third.text == "numpy\nPillow\nrequests\n"                # PIL is installed as Pillow
    assert [r[:3] for r in third.rows] == [["numpy", "", 1], ["PIL", "Pillow", 1], ["requests", "", 1]]
    # a longer loop, found with Tarjan and reported as its shortest path
    g = core.Graph({m: None for m in "abcd"}, {"a": {"b": "top"}, "b": {"c": "top"}, "c": {"a": "top", "d": "top"},
                                               "d": {}}, {"stdlib": {}, "third": {}})
    assert core.cycles(g) == [["a", "b", "c", "a"]]


def test_what_one_module_needs_and_what_needs_it(proj):
    res = show(proj, view=core.FOCUS, module="tax.py")
    assert dict(res.items)["Module"] == "shop.tax"
    assert [r[:3] for r in res.rows] == [["needs", "shop.billing", 1], ["needs", "shop.stock", 1],
                                         ["needed by", "shop.billing", 1], ["needed by", "shop.stock", 2],
                                         ["needed by", "tools.run", 2]]
    assert dict(show(proj, view=core.FOCUS, module="shop.stock").items)["In an import cycle"] == \
        "shop.billing \u2192 shop.stock \u2192 shop.billing"


def test_graph_text_and_saving_never_replaces(proj, tmp_path):
    dot = show(proj, view=core.GRAPH).text
    assert '  "shop.billing" -> "shop.stock";' in dot and '  "shop.tax" -> "shop.stock" [style=dashed];' in dot
    assert dot.startswith("digraph imports {") and dot.endswith("}\n")
    mmd = show(proj, view=core.GRAPH, format=core.MERMAID, external=True).text
    assert "  m_shop_billing --> m_shop_stock\n" in mmd and "  m_shop_tax -.-> m_shop_billing\n" in mmd
    assert '  m_ext_numpy(["numpy"])' in mmd
    keep = proj / "graph.dot"
    keep.write_text("mine", encoding="utf-8")
    res = show(proj, view=core.GRAPH, save_to=str(keep))
    out = Path(dict(res.items)["Saved"])
    assert out.name == "graph (2).dot" and keep.read_text(encoding="utf-8") == "mine"
    assert out.read_text(encoding="utf-8") == dot


def test_old_encodings_and_relative_names(tmp_path):
    (tmp_path / "legacy.py").write_bytes(b"# -*- coding: cp1252 -*-\nimport csv\ns = '\xe9'\n")
    (tmp_path / "src" / "app").mkdir(parents=True)                       # src layout
    (tmp_path / "src" / "app" / "__init__.py").write_bytes(b"from .core import run\n")
    (tmp_path / "src" / "app" / "core.py").write_bytes(b"import legacy\n")
    (tmp_path / "shared" / "kit").mkdir(parents=True)                    # a package in a folder put on sys.path
    (tmp_path / "shared" / "kit" / "__init__.py").write_bytes(b"")
    (tmp_path / "shared" / "kit" / "files.py").write_bytes(b"")
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "go.py").write_bytes(b"from kit.files import walk\nimport kit\n")
    res = show(tmp_path)
    rows = {r[0]: r for r in res.rows}
    assert rows["legacy"][6] == "" and rows["app"][3] == "app.core" and rows["app.core"][3] == "legacy"
    assert rows["tools.go"][3] == "shared.kit, shared.kit.files" and rows["tools.go"][5] == ""
    mod = core.Module("a.b.c", Path("x"), False)
    assert core.absolute(mod, "d", 1) == "a.b.d" and core.absolute(mod, "", 2) == "a"
    assert core.absolute(mod, "x", 3) == "" and core.absolute(mod, "", 3) == ""   # beyond the top package
    (tmp_path / "pkgroot").mkdir()                                         # the chosen folder is a package
    (tmp_path / "pkgroot" / "__init__.py").write_bytes(b"")
    (tmp_path / "pkgroot" / "a.py").write_bytes(b"from . import b\n")
    (tmp_path / "pkgroot" / "b.py").write_bytes(b"")
    rows = {r[0]: r for r in show(tmp_path / "pkgroot").rows}
    assert rows["pkgroot.a"][3] == "pkgroot.b" and rows["pkgroot"][6] == ""


def test_bad_input_is_refused_with_a_reason(proj, tmp_path):
    with pytest.raises(InputError, match="Folder not found"):
        show(tmp_path / "nope")
    with pytest.raises(InputError, match="Choose a project folder"):
        show("")
    with pytest.raises(InputError, match="no module \"billng\".*Did you mean"):
        show(proj, view=core.FOCUS, module="billng")
    with pytest.raises(InputError, match="Type the module"):
        show(proj, view=core.FOCUS)
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(InputError, match="no .py files"):
        show(empty)
