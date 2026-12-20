"""Python Venv Manager — find, inspect and create Python virtual environments."""
from pathlib import Path

import core
from smallapps_win.files import WalkStats, need_folder
from smallapps_win.spec import Input, Result, fail


def confirm(v: dict):
    if v.get("action") != core.CREATE:
        return None
    where = Path(str(v.get("folder") or "").strip().strip('"')) / " ".join(str(v.get("name") or "").split())
    extra = (" Then pip will download and install the packages in the requirements file from the internet."
             if v.get("install") else "")
    return f"Make a new virtual environment in {where}?{extra}"


def compute(v: dict) -> Result:
    action = v.get("action") or core.FIND
    if action == core.FIND:
        root = need_folder(v.get("folder"), "folder to search")
        depth = core.max_depth_value(v.get("depth"))
        stats = WalkStats()
        found = core.find_venvs(root, stats, depth)
        infos = [core.describe(f, with_size=bool(v.get("sizes"))) for f in found]
        infos.sort(key=lambda i: (-i["size"], str(i["folder"]).casefold()))
        broken = sum(1 for i in infos if i["state"] != "OK")
        rows = [[str(i["folder"]), i["version"], i["state"], i["packages"],
                 core.size_text(i["size"]) if v.get("sizes") else "-", core.when(i["made"]),
                 "yes" if i["system"] else "no", i["home"]] for i in infos]
        skipped = []
        if stats.links:
            skipped.append(f"{stats.links} linked folder(s) not followed")
        if stats.unreadable:
            skipped.append(f"{stats.unreadable} folder(s) could not be read")
        if stats.skipped:
            skipped.append(f"{stats.skipped} folder(s) such as .git and node_modules skipped")
        return Result(items=[("Venvs found", str(len(infos))), ("Broken", str(broken)),
                             ("Total size", core.size_text(sum(i["size"] for i in infos)) if v.get("sizes") else "not counted"),
                             ("Searched", str(root))],
                      columns=["Folder", "Python", "State", "Packages", "Size", "Made", "Sees system packages",
                               "Made from"], rows=rows,
                      note=("Biggest first. A broken venv cannot be repaired: make a new one and reinstall its "
                            "packages. " + "; ".join(skipped) + ("." if skipped else "")).strip())
    if action == core.PACKAGES:
        folder = need_folder(v.get("folder"), "venv folder")
        if not (folder / "pyvenv.cfg").is_file():
            fail(f"{folder} is not a virtual environment (it has no pyvenv.cfg). Choose the venv folder itself, "
                 "such as myproject\\.venv.")
        info = core.describe(folder, with_size=False)
        pk = core.packages(folder)
        return Result(items=[("Packages", str(len(pk))), ("Python", info["version"]), ("State", info["state"]),
                             ("Made from", info["home"] or "?")],
                      columns=["Package", "Version"], rows=[list(p) for p in pk],
                      text="\n".join(f"{n}=={ver}" for n, ver in pk) + ("\n" if pk else ""),
                      note="The text box is a requirements list (name==version) you can copy into requirements.txt.")
    if action == core.PYTHONS:
        pys = core.installed_pythons()
        if not pys:
            fail("No Python was found. Install Python from python.org and tick \"Add python.exe to PATH\".")
        return Result(items=[("Pythons found", str(len(pys))),
                             ("Default", next((p["path"] for p in pys if p["default"]), pys[0]["path"]))],
                      columns=["Version", "Default", "Path"],
                      rows=[[p["tag"], "yes" if p["default"] else "", p["path"]] for p in pys],
                      note="Copy a path into \"Python to use\" to make a venv with that version.")
    if action == core.CREATE:
        target = core.check_target(v.get("folder"), v.get("name"))
        req = core.requirements(v.get("requirements"), target.parent) if v.get("install") else None
        if v.get("install") and v.get("without_pip"):
            fail("Packages are installed with pip: untick \"Without pip\" to install from requirements.txt.")
        python, ver = core.choose_python(v.get("python"))
        cmd = core.create_command(python, target, bool(v.get("system")), bool(v.get("without_pip")),
                                  bool(v.get("upgrade")), ver)
        code, out = core.run_cmd(cmd, core.CREATE_TIMEOUT, cwd=target.parent)
        if code != 0 or not (target / "pyvenv.cfg").is_file():
            fail(f"The venv was not made (exit code {code}).\n{core.tail(out)}")
        items = [("Made", str(target)), ("Python", ".".join(map(str, ver)))]
        installed = "not asked"
        if req:
            vpy = core.venv_python(target)
            code, out = core.run_cmd([str(vpy), "-m", "pip", "install", "-r", str(req)], core.INSTALL_TIMEOUT,
                                     cwd=req.parent)
            if code != 0:
                fail(f"The venv {target} was made, but installing from {req.name} failed (exit code {code}). "
                     f"Fix the file or the connection and run pip again.\n{core.tail(out)}")
            installed = f"{len(core.packages(target))} packages from {req.name}"
        items += [("Packages", installed)] + core.activate_lines(target)
        return Result(items=items, text=core.tail(out, 40) or None,
                      note="Add the venv folder to .gitignore; it is rebuilt from requirements.txt, never copied.")
    fail("Choose what to do.")


SPEC = {
    "slug": "python-venv-manager",
    "name": "Python Venv Manager",
    "tagline": "Create and list virtual environments",
    "button": "Go",
    "inputs": [
        Input("action", "What to do", "select", value=core.FIND, options=core.ACTIONS),
        Input("folder", "Folder", "folder", value=str(Path.home()),
              help="Find: where to look. Packages: the venv folder. Create: the project folder to make it in"),
        Input("depth", "How deep to look (folders)", "number", value=6),
        Input("sizes", "Add up each venv's size (slower)", "check", value=True),
        Input("name", "New venv folder name", value=".venv"),
        Input("python", "Python to use (python.exe, optional)", "file",
              filetypes=[("Python", "python*.exe"), ("All files", "*.*")],
              help="Empty = the default Python. See \"List the Pythons installed on this PC\""),
        Input("system", "Let the venv see the Python's own installed packages", "check", value=False),
        Input("without_pip", "Without pip (faster, but no package installs)", "check", value=False),
        Input("upgrade", "Update pip to the newest version while creating (needs internet)", "check", value=False),
        Input("install", "Then install packages from requirements.txt (needs internet)", "check", value=False),
        Input("requirements", "Requirements file", value="requirements.txt",
              help="A path, or a name inside the project folder"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
