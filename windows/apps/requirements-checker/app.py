"""Requirements Checker — find outdated pip packages in requirements.txt or pyproject.toml."""
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail

ORDER = {"mismatch": 0, "missing": 1, "outdated": 2, "held": 3, "unknown": 4, "skip": 5, "ok": 6}


def compute(v: dict, fetch=None) -> Result:
    t = str(v.get("file") or "").strip().strip('"')
    if not t:
        fail("Choose the requirements.txt (or pyproject.toml) file.")
    p = Path(t)
    if p.is_dir():
        for name in ("requirements.txt", "pyproject.toml"):
            if (p / name).is_file():
                p = p / name
                break
        else:
            fail(f"{p} is a folder with no requirements.txt or pyproject.toml in it. Choose the file.")
    if not p.is_file():
        fail(f"File not found: {p}")
    env = core.site_packages(v.get("env"))
    ask = bool(v.get("pypi"))
    if not env and not ask:
        fail("Choose the environment folder to compare with what is installed, or tick Check PyPI, or both.")
    problems: list = []
    reqs = core.read_requirements(p, problems)
    if not reqs:
        fail(f"No packages found in {p.name}." + (f" {len(problems)} line(s) could not be read." if problems else ""))
    if len(reqs) > core.MAX_PACKAGES:
        fail(f"{p.name} lists {len(reqs)} packages; at most {core.MAX_PACKAGES} are checked at once.")
    inst = core.installed(env) if env else None
    names = sorted({r.key for r in reqs if not r.url})
    pypi = core.fetch_all(names, fetch or core.pypi_fetch) if ask else None
    rows = core.check(reqs, inst, pypi, bool(v.get("pre")))
    rows.sort(key=lambda r: (ORDER[r["kind"]], r["name"].lower()))
    count = {k: sum(1 for r in rows if r["kind"] == k) for k in ORDER}
    table = [[r["name"], r["wanted"], r["installed"] or ("-" if inst is not None else ""), r["latest"],
              r["allowed"], r["status"] + (f" (only when {r['marker']})" if r["marker"] else "")] for r in rows]
    table += [[f"line {n} of {src}", line[:60], "", "", "", why] for src, n, line, why in problems]
    items = [("Outdated", str(count["outdated"] + count["held"])),
             ("Not installed or wrong version", str(count["missing"] + count["mismatch"])),
             ("Up to date", str(count["ok"])), ("Packages checked", str(len(rows)))]
    if count["unknown"]:
        items.append(("Could not check", str(count["unknown"])))
    up = sorted(r["name"] for r in rows if r["kind"] == "outdated")
    text = None
    if up:
        text = "To update within your requirements (run in the activated environment):\npython -m pip install --upgrade " + \
               " ".join(up)
    notes = []
    if ask and all(isinstance(pypi.get(n), ConnectionError) for n in names):
        notes.append("PyPI could not be reached (no internet, or a proxy blocks it); only installed versions were compared.")
    if any(r["kind"] == "held" for r in rows):
        notes.append("'Outdated, but kept' rows need a change to the requirement line itself before pip will update them; "
                     "check the package's changelog first.")
    if env:
        notes.append("Installed versions are read from " + "; ".join(str(e) for e in env) + ".")
    notes.append("Environment markers (; python_version ...) are shown but not evaluated.")
    return Result(items=items, text=text,
                  columns=["Package", "Wanted", "Installed", "Newest on PyPI", "Newest allowed", "Status"], rows=table,
                  note=" ".join(notes))


SPEC = {
    "slug": "requirements-checker",
    "name": "Requirements Checker",
    "tagline": "Find outdated pip packages",
    "button": "Check",
    "inputs": [
        Input("file", "requirements.txt or pyproject.toml", "file", filetypes=core.REQ_TYPES,
              help="-r includes are followed; a project folder also works"),
        Input("env", "Python environment folder (optional)", "folder",
              help="Your venv folder (it has Lib\\site-packages) to compare with what is installed"),
        Input("pypi", "Check PyPI for the newest versions (needs internet)", "check", True),
        Input("pre", "Count pre-releases (beta, rc) as newest", "check", False),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
