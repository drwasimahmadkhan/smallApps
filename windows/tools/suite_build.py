"""Build one portable .exe for a category suite (used by build.bat), or write the suites' requirements.txt.

  python tools/suite_build.py files-folders          build windows/dist/FilesFoldersSuite.exe
  python tools/suite_build.py files-folders --print  print the PyInstaller command instead of running it
  python tools/suite_build.py --list                 the suite folder names, one per line
  python tools/suite_build.py --write-requirements   write suites/<suite>/requirements.txt (union of members)

The suite's app.py loads its members from their files at run time (so two members' core.py never clash), so
PyInstaller cannot follow their imports by itself. The command therefore bundles each member's code files
under apps/<slug>/ and names every module they import as a hidden import, and adds the union of the members'
build_extra.txt options. PyInstaller runs as a child process with a list of arguments, so the long command line
never passes through cmd's 8191-character limit or `set /p`'s 1023.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

WIN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WIN / "shared"))
from smallapps_win import suite as S  # noqa: E402


def pyinstaller_args(slug: str, root: Path = WIN) -> list[str]:
    suite = S.read_suite(slug, root)
    work = root / "build" / f"suite-{slug}"
    args = ["--noconfirm", "--clean", "--onefile", "--windowed", "--name", S.exe_name(suite),
            "--paths", str(root / "shared"), "--distpath", str(root / "dist"),
            "--workpath", str(work), "--specpath", str(work),
            "--add-data", f"{root / 'suites' / slug / 'suite.txt'}{os.pathsep}suites/{slug}"]
    for m in suite.members:
        for f in S.bundled_files(m, root):
            args += ["--add-data", f"{f}{os.pathsep}apps/{m}"]
    mods = ["smallapps_win.suite_gui", "smallapps_win.gui", "smallapps_win.live", *S.hidden_imports(suite.members, root)]
    for mod in dict.fromkeys(mods):
        args += ["--hidden-import", mod]
    args += S.build_extra_union(suite.members, root)
    args.append(str(root / "suites" / slug / "app.py"))
    return args


def write_requirements(root: Path = WIN) -> int:
    n = 0
    for d in S.suite_dirs(root):
        text = S.requirements_text(S.read_suite(d.name, root), root)
        p = d / "requirements.txt"
        if not p.exists() or p.read_text(encoding="utf-8") != text:
            p.write_text(text, encoding="utf-8")
            n += 1
    return n


def main(argv: list[str]) -> int:
    if "--list" in argv:
        print("\n".join(d.name for d in S.suite_dirs(WIN)))
        return 0
    if "--write-requirements" in argv:
        print(f"wrote {write_requirements()} suite requirements.txt file(s)")
        return 0
    names = [a for a in argv if not a.startswith("--")]
    if len(names) != 1 or not (WIN / "suites" / names[0] / "suite.txt").is_file():
        print("Usage: python tools/suite_build.py <suite> [--print] | --list | --write-requirements", file=sys.stderr)
        return 2
    args = pyinstaller_args(names[0])
    if "--print" in argv:
        print(subprocess.list2cmdline([sys.executable, "-m", "PyInstaller", *args]))
        return 0
    return subprocess.call([sys.executable, "-m", "PyInstaller", *args], cwd=WIN)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
