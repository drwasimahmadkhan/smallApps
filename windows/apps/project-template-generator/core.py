"""Project Template Generator core: the files of a new project, ready to open in an editor.

Each layout follows the usual conventions of its tools (PEP 621 pyproject.toml with a src/ folder for a
Python package, package.json with node --test for Node.js, CMakeLists.txt for C++ ...) and comes with a
README, a .gitignore and a first test that passes, so the project starts in a working state. Nothing is
ever written into a folder that already has files in it.
"""
from __future__ import annotations

import html
import json
import keyword
import re
import sys
from datetime import date
from pathlib import Path

from smallapps_win.files import is_write_error, write_error_message
from smallapps_win.spec import fail

PY_PKG, PY_CLI, FLASK, WEB, NODE, DATA, CPP = ("Python package (src layout)", "Python script / command-line tool",
                                               "Python web app (Flask)", "Static website (HTML, CSS, JS)",
                                               "Node.js app", "Data analysis project", "C++ program (CMake)")
TEMPLATES = [PY_PKG, PY_CLI, FLASK, WEB, NODE, DATA, CPP]
LICENSES = ["MIT", "No license file"]
PREVIEW, CREATE = "Preview the files", "Create the project"
RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}

MIT = """MIT License

Copyright (c) {year} {author}

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

GI_PY = """# Python
__pycache__/
*.py[cod]
*.egg-info/
.eggs/
build/
dist/
.venv/
venv/
env/
.pytest_cache/
.mypy_cache/
.coverage
htmlcov/
.ipynb_checkpoints/
"""
GI_NODE = """# Node.js
node_modules/
npm-debug.log*
yarn-error.log*
dist/
coverage/
.env
"""
GI_COMMON = """# Editors and systems
.vscode/
.idea/
.vs/
*.swp
.DS_Store
Thumbs.db
desktop.ini
"""


class Names:
    def __init__(self, value):
        t = " ".join(str(value or "").split())
        if not t:
            fail("Type the project name, e.g. Dukaan POS or invoice-tool.")
        if len(t) > 60:
            fail("The project name is too long (at most 60 characters).")
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9 _-]*", t):
            fail("Use only English letters, digits, spaces, - and _ in the project name, starting with a letter.")
        self.title = t
        self.slug = re.sub(r"[ _-]+", "-", t).strip("-").lower()       # folder, npm and pip name
        self.module = self.slug.replace("-", "_")                       # Python import name
        self.camel = "".join(w.capitalize() for w in self.slug.split("-"))
        if self.slug in RESERVED or self.slug.split(".")[0] in RESERVED:
            fail(f'"{self.slug}" is a reserved name on Windows. Choose another name.')

    def check_python(self) -> None:
        if keyword.iskeyword(self.module):
            fail(f'"{self.module}" is a Python keyword, so it cannot be a package name.')
        if self.module in getattr(sys, "stdlib_module_names", ()) or self.module in ("test", "tests"):
            fail(f'"{self.module}" is the name of a module that comes with Python; a package with that name '
                 "would hide it. Choose another name.")


def _readme(n: Names, desc: str, install: list[str], run: list[str], test: list[str], extra: str = "") -> str:
    def block(cmds):
        return "```bash\n" + "\n".join(cmds) + "\n```\n"
    out = f"# {n.title}\n\n{desc}\n\n"
    if extra:
        out += extra + "\n"
    out += "## Set up\n\n" + block(install) + "\n## Run\n\n" + block(run) + "\n## Test\n\n" + block(test)
    return out


VENV = ["python -m venv .venv", ".venv\\Scripts\\activate      # on macOS/Linux: source .venv/bin/activate"]


def files_for(template: str, n: Names, desc: str, author: str, license_: str, year: int, tests: bool,
              gitignore: bool) -> dict[str, str]:
    """relative path -> file text. A path ending in / is an empty folder (kept with a .gitkeep file)."""
    if template not in TEMPLATES:
        fail("Choose a project layout.")
    m = n.module
    f: dict[str, str] = {}
    doc = desc.replace("\\", "/").replace('"', "'")   # safe inside a Python docstring
    hdesc = html.escape(desc).replace("{", "&#123;").replace("}", "&#125;")  # safe in HTML and Jinja
    py = template in (PY_PKG, PY_CLI, FLASK, DATA)
    if py:
        n.check_python()
    if template == PY_PKG:
        f["pyproject.toml"] = (
            '[build-system]\nrequires = ["setuptools>=64"]\nbuild-backend = "setuptools.build_meta"\n\n'
            f'[project]\nname = "{n.slug}"\nversion = "0.1.0"\ndescription = {json.dumps(desc, ensure_ascii=False)}\n'
            'readme = "README.md"\nrequires-python = ">=3.9"\n'
            + (f'authors = [{{ name = {json.dumps(author, ensure_ascii=False)} }}]\n' if author else "")
            + ('license = { text = "MIT" }\n' if license_ == "MIT" else "")
            + "dependencies = []\n\n[project.optional-dependencies]\ndev = [\"pytest\"]\n\n"
            f'[project.scripts]\n{n.slug} = "{m}.__main__:main"\n\n'
            '[tool.setuptools.packages.find]\nwhere = ["src"]\n\n'
            '[tool.pytest.ini_options]\npythonpath = ["src"]\ntestpaths = ["tests"]\n')
        f[f"src/{m}/__init__.py"] = (f'"""{n.title}: {doc}"""\n\n__version__ = "0.1.0"\n\n\n'
                                     'def greet(name: str) -> str:\n    """A first function to replace with your own."""\n'
                                     '    return f"Hello, {name}!"\n')
        f[f"src/{m}/__main__.py"] = (f'"""Run with: python -m {m}"""\nimport sys\n\nfrom {m} import greet\n\n\n'
                                     'def main() -> int:\n    name = sys.argv[1] if len(sys.argv) > 1 else "world"\n'
                                     '    print(greet(name))\n    return 0\n\n\nif __name__ == "__main__":\n'
                                     '    raise SystemExit(main())\n')
        if tests:
            f[f"tests/test_{m}.py"] = (f"from {m} import __version__, greet\n\n\ndef test_version():\n"
                                       '    assert __version__ == "0.1.0"\n\n\ndef test_greet():\n'
                                       '    assert greet("Ali") == "Hello, Ali!"\n')
        f["README.md"] = _readme(n, desc, VENV + ['pip install -e ".[dev]"'], [f"python -m {m} Ali"], ["pytest"])
    elif template == PY_CLI:
        f["main.py"] = (f'"""{n.title}: {doc}"""\nimport argparse\n\n\ndef run(name: str, times: int = 1) -> list[str]:\n'
                        '    """The work of the tool, kept apart from the command line so it is easy to test."""\n'
                        '    if times < 1:\n        raise ValueError("times must be 1 or more")\n'
                        '    return [f"Hello, {name}!"] * times\n\n\ndef main(argv=None) -> int:\n'
                        f'    parser = argparse.ArgumentParser(prog="{n.slug}", description={desc!r})\n'
                        '    parser.add_argument("name", help="who to greet")\n'
                        '    parser.add_argument("-n", "--times", type=int, default=1, help="how many times")\n'
                        '    args = parser.parse_args(argv)\n    try:\n        lines = run(args.name, args.times)\n'
                        '    except ValueError as e:\n        parser.error(str(e))\n    print("\\n".join(lines))\n'
                        '    return 0\n\n\nif __name__ == "__main__":\n    raise SystemExit(main())\n')
        f["requirements.txt"] = "# one package per line, e.g.\n# requests>=2.31\n"
        if tests:
            f["tests/test_main.py"] = ("import sys\nfrom pathlib import Path\n\nimport pytest\n\n"
                                       "sys.path.insert(0, str(Path(__file__).resolve().parent.parent))\n\n"
                                       "from main import run  # noqa: E402\n\n\ndef test_run():\n"
                                       '    assert run("Sara", 2) == ["Hello, Sara!", "Hello, Sara!"]\n\n\n'
                                       "def test_times_must_be_positive():\n    with pytest.raises(ValueError):\n"
                                       '        run("Sara", 0)\n')
            f["requirements-dev.txt"] = "-r requirements.txt\npytest\n"
        f["README.md"] = _readme(n, desc, VENV + ["pip install -r requirements" + ("-dev" if tests else "") + ".txt"],
                                 ["python main.py Ali --times 2"], ["pytest"])
    elif template == FLASK:
        f["app.py"] = ('from flask import Flask, render_template\n\napp = Flask(__name__)\n\n\n@app.route("/")\n'
                       f'def home():\n    return render_template("index.html", title="{n.title}")\n\n\n'
                       '@app.route("/health")\ndef health():\n    return {"status": "ok"}\n\n\n'
                       'if __name__ == "__main__":\n    app.run(debug=True)\n')
        f["templates/index.html"] = ('<!DOCTYPE html>\n<html lang="en">\n<head>\n  <meta charset="utf-8">\n'
                                     '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
                                     "  <title>{{ title }}</title>\n"
                                     "  <link rel=\"stylesheet\" href=\"{{ url_for('static', filename='style.css') }}\">\n"
                                     f"</head>\n<body>\n  <h1>{{{{ title }}}}</h1>\n  <p>{hdesc}</p>\n</body>\n</html>\n")
        f["static/style.css"] = "body {\n  font-family: system-ui, sans-serif;\n  margin: 2rem auto;\n  max-width: 40rem;\n}\n"
        f["requirements.txt"] = "flask>=3.0\n"
        if tests:
            f["tests/test_app.py"] = ("import sys\nfrom pathlib import Path\n\n"
                                      "sys.path.insert(0, str(Path(__file__).resolve().parent.parent))\n\n"
                                      "from app import app  # noqa: E402\n\n\ndef test_home_and_health():\n"
                                      "    client = app.test_client()\n    assert client.get(\"/\").status_code == 200\n"
                                      '    assert client.get("/health").get_json() == {"status": "ok"}\n')
            f["requirements-dev.txt"] = "-r requirements.txt\npytest\n"
        f["README.md"] = _readme(n, desc, VENV + ["pip install -r requirements" + ("-dev" if tests else "") + ".txt"],
                                 ["python app.py", "# then open http://127.0.0.1:5000"], ["pytest"])
    elif template == WEB:
        f["index.html"] = ('<!DOCTYPE html>\n<html lang="en">\n<head>\n  <meta charset="utf-8">\n'
                           '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
                           f"  <title>{n.title}</title>\n  <link rel=\"stylesheet\" href=\"css/style.css\">\n</head>\n"
                           f"<body>\n  <main>\n    <h1>{n.title}</h1>\n    <p>{hdesc}</p>\n"
                           '    <button id="hello">Say hello</button>\n    <p id="out"></p>\n  </main>\n'
                           '  <script src="js/main.js"></script>\n</body>\n</html>\n')
        f["css/style.css"] = (":root {\n  --accent: #0b7a55;\n}\n\nbody {\n  font-family: system-ui, sans-serif;\n"
                              "  margin: 2rem auto;\n  max-width: 40rem;\n  padding: 0 1rem;\n}\n\nbutton {\n"
                              "  background: var(--accent);\n  color: white;\n  border: 0;\n  padding: 0.5rem 1rem;\n"
                              "  border-radius: 6px;\n}\n")
        f["js/main.js"] = ('document.getElementById("hello").addEventListener("click", () => {\n'
                           '  document.getElementById("out").textContent = "Hello!";\n});\n')
        f["images/"] = ""
        f["README.md"] = _readme(n, desc, ["# nothing to install"], ["# open index.html in a browser, or:",
                                                                      "python -m http.server 8000"],
                                 ["# open the page and click the button"])
    elif template == NODE:
        pkg = {"name": n.slug, "version": "0.1.0", "description": desc, "type": "module", "main": "src/index.js",
               "scripts": {"start": "node src/index.js", "test": "node --test"}, "author": author,
               "license": "MIT" if license_ == "MIT" else "UNLICENSED", "engines": {"node": ">=18"}}
        if license_ != "MIT":
            pkg["private"] = True
        f["package.json"] = json.dumps(pkg, indent=2, ensure_ascii=False) + "\n"
        f["src/index.js"] = ("import { fileURLToPath } from 'node:url';\n\nexport function greet(name) {\n"
                             "  return `Hello, ${name}!`;\n}\n\n"
                             "// run only when started as `node src/index.js`, not when a test imports it\n"
                             "if (process.argv[1] === fileURLToPath(import.meta.url)) {\n"
                             "  console.log(greet(process.argv[2] ?? 'world'));\n}\n")
        if tests:
            f["test/index.test.js"] = ("import { test } from 'node:test';\nimport assert from 'node:assert/strict';\n"
                                       "import { greet } from '../src/index.js';\n\ntest('greet', () => {\n"
                                       "  assert.equal(greet('Ali'), 'Hello, Ali!');\n});\n")
        f["README.md"] = _readme(n, desc, ["npm install"], ["npm start -- Ali"], ["npm test"])
    elif template == DATA:
        for d in ("data/raw/", "data/processed/", "notebooks/", "reports/figures/"):
            f[d] = ""
        f[f"src/{m}/__init__.py"] = f'"""Helpers for {n.title}."""\n'
        f[f"src/{m}/clean.py"] = ('"""Turn raw data into tidy data. Keep data/raw unchanged; write to data/processed."""\n'
                                  "from pathlib import Path\n\nROOT = Path(__file__).resolve().parents[2]\n"
                                  'RAW = ROOT / "data" / "raw"\nPROCESSED = ROOT / "data" / "processed"\n\n\n'
                                  "def tidy_name(text: str) -> str:\n"
                                  '    """\'  Total Sales (Rs) \' -> \'total_sales_rs\' for column names."""\n'
                                  '    out = "".join(c.lower() if c.isalnum() else " " for c in text)\n'
                                  '    return "_".join(out.split())\n')
        f["requirements.txt"] = "pandas>=2.0\nmatplotlib>=3.7\njupyterlab>=4.0\n"
        if tests:
            f["tests/test_clean.py"] = ("import sys\nfrom pathlib import Path\n\n"
                                        "sys.path.insert(0, str(Path(__file__).resolve().parent.parent / \"src\"))\n\n"
                                        f"from {m}.clean import tidy_name  # noqa: E402\n\n\ndef test_tidy_name():\n"
                                        '    assert tidy_name("  Total Sales (Rs) ") == "total_sales_rs"\n')
        f["README.md"] = _readme(n, desc, VENV + ["pip install -r requirements.txt" + (" pytest" if tests else "")],
                                 ["jupyter lab"], ["pytest"],
                                 extra="## Folders\n\n- `data/raw` the data as received; never edit it\n"
                                       "- `data/processed` cleaned data made by code\n- `notebooks` exploration\n"
                                       f"- `src/{m}` code reused by the notebooks\n- `reports/figures` charts for reports\n")
    elif template == CPP:
        exe = n.module
        f["CMakeLists.txt"] = (f"cmake_minimum_required(VERSION 3.16)\nproject({n.camel} VERSION 0.1.0 LANGUAGES CXX)\n\n"
                               "set(CMAKE_CXX_STANDARD 17)\nset(CMAKE_CXX_STANDARD_REQUIRED ON)\n\n"
                               f"add_library({exe}_lib src/greet.cpp)\ntarget_include_directories({exe}_lib PUBLIC include)\n\n"
                               f"add_executable({exe} src/main.cpp)\ntarget_link_libraries({exe} PRIVATE {exe}_lib)\n"
                               + (f"\nenable_testing()\nadd_executable({exe}_tests tests/test_greet.cpp)\n"
                                  f"target_link_libraries({exe}_tests PRIVATE {exe}_lib)\nadd_test(NAME greet COMMAND {exe}_tests)\n"
                                  if tests else ""))
        f["include/greet.hpp"] = "#pragma once\n#include <string>\n\nstd::string greet(const std::string& name);\n"
        f["src/greet.cpp"] = '#include "greet.hpp"\n\nstd::string greet(const std::string& name) {\n    return "Hello, " + name + "!";\n}\n'
        f["src/main.cpp"] = ('#include <iostream>\n#include "greet.hpp"\n\nint main(int argc, char* argv[]) {\n'
                             '    std::cout << greet(argc > 1 ? argv[1] : "world") << "\\n";\n    return 0;\n}\n')
        if tests:
            f["tests/test_greet.cpp"] = ('#include <cstdlib>\n#include <iostream>\n#include "greet.hpp"\n\nint main() {\n'
                                        '    if (greet("Ali") != "Hello, Ali!") {\n        std::cerr << "greet failed\\n";\n'
                                        "        return EXIT_FAILURE;\n    }\n    return EXIT_SUCCESS;\n}\n")
        f["README.md"] = _readme(n, desc, ["cmake -S . -B build", "cmake --build build"],
                                 [f"build/{exe} Ali      # Visual Studio: build\\Debug\\{exe}.exe Ali"],
                                 ["ctest --test-dir build" + ("" if not tests else " -C Debug")])
    if license_ == "MIT":
        f["LICENSE"] = MIT.format(year=year, author=author or n.title + " authors")
    if gitignore:
        extra = {PY_PKG: GI_PY, PY_CLI: GI_PY, FLASK: GI_PY + "instance/\n", DATA: GI_PY + "data/raw/*\n!data/raw/.gitkeep\n",
                 NODE: GI_NODE, CPP: "# C++\nbuild/\nout/\n*.o\n*.obj\n*.exe\n", WEB: ""}[template]
        f[".gitignore"] = (extra + "\n" if extra else "") + GI_COMMON
    return f


def create(target: Path, files: dict[str, str]) -> list[tuple[str, int]]:
    """Write every file under target (which must be missing or empty). Returns (path, bytes) written."""
    if target.exists():
        if not target.is_dir():
            fail(f"{target} is a file. Choose another project name.")
        if any(target.iterdir()):
            fail(f"{target} already exists and has files in it. Choose another name or an empty folder; "
                 "nothing was written.")
    written = []
    try:
        target.mkdir(parents=False, exist_ok=True)
        for rel, text in files.items():
            p = target / (rel + ".gitkeep" if rel.endswith("/") else rel)
            p.parent.mkdir(parents=True, exist_ok=True)
            data = text.encode("utf-8")
            with open(p, "xb") as fh:
                fh.write(data)
            written.append((p.relative_to(target).as_posix(), len(data)))
    except FileExistsError as e:
        fail(f"{e.filename} appeared while writing; stopped. {len(written)} file(s) were written in {target}.")
    except OSError as e:
        if is_write_error(e):
            fail(write_error_message(Path(e.filename or target), e) + f" {len(written)} file(s) were written before this.")
        raise
    return written
