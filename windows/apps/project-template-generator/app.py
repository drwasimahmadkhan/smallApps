"""Project Template Generator — scaffold common project layouts."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result, fail

PURPOSE = {".gitignore": "files Git should not track", "README.md": "what the project is and how to run it",
           "LICENSE": "the MIT license text", "pyproject.toml": "package name, version and settings",
           "package.json": "package name, scripts and dependencies", "requirements.txt": "packages to install",
           "requirements-dev.txt": "extra packages for testing", "CMakeLists.txt": "how to build the program"}


def compute(v: dict, today: date | None = None) -> Result:
    today = today or date.today()
    parent = need_folder(v.get("parent"), "folder to create the project in")
    names = core.Names(v.get("name"))
    desc = " ".join(str(v.get("description") or "").split()) or f"{names.title} project."
    if len(desc) > 200:
        fail("The description is too long (at most 200 characters); one sentence is enough.")
    author = " ".join(str(v.get("author") or "").split())
    if len(author) > 80:
        fail("The author name is too long (at most 80 characters).")
    lic = v.get("license") or "MIT"
    if lic not in core.LICENSES:
        fail("Choose a license.")
    files = core.files_for(v.get("template") or core.PY_PKG, names, desc, author, lic, today.year,
                           bool(v.get("tests")), bool(v.get("gitignore")))
    target = parent / names.slug
    action = v.get("action") or core.PREVIEW
    if action not in (core.PREVIEW, core.CREATE):
        fail("Choose Preview or Create.")
    if action == core.CREATE:
        written = core.create(target, files)
        state = "created"
    else:
        if target.exists() and (not target.is_dir() or any(target.iterdir())):
            fail(f"{target} already exists and has files in it. Choose another name.")
        written = [((k + ".gitkeep") if k.endswith("/") else k, len(t.encode("utf-8"))) for k, t in files.items()]
        state = "preview only, nothing written yet"
    folders = sorted({str(Path(p).parent.as_posix()) for p, _ in written if "/" in p})
    rows = [[p, size, PURPOSE.get(p, "empty folder kept in Git" if p.endswith(".gitkeep") else
                       "a first test that passes" if "test" in p.lower() else "starting code")] for p, size in sorted(written)]
    readme = files["README.md"]
    steps = readme[readme.index("## Set up"):]
    return Result(items=[("Project folder", str(target)), ("Status", state), ("Files", str(len(written))),
                         ("Folders", str(len(folders))), ("Package name", names.slug)],
                  text=f"Next steps (also in README.md), from inside {names.slug}:\n\n" + steps.replace("```bash\n", "").replace("```\n", ""),
                  columns=["File", "Bytes", "What it is for"], rows=rows,
                  note="" if action == core.CREATE else "Choose Create the project to write these files.")


SPEC = {
    "slug": "project-template-generator",
    "name": "Project Template Generator",
    "tagline": "Scaffold common project layouts",
    "button": "Go",
    "inputs": [
        Input("parent", "Create the project in", "folder", help="A new folder named after the project is made here"),
        Input("name", "Project name", help="e.g. Dukaan POS -> folder dukaan-pos, Python package dukaan_pos"),
        Input("template", "Layout", "select", value=core.PY_PKG, options=core.TEMPLATES),
        Input("description", "One-line description"),
        Input("author", "Author"),
        Input("license", "License", "select", value="MIT", options=core.LICENSES),
        Input("tests", "Add a first test", "check", True),
        Input("gitignore", "Add a .gitignore", "check", True),
        Input("action", "Action", "select", value=core.PREVIEW, options=[core.PREVIEW, core.CREATE]),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
