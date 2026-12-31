"""Print Windows app folders changed since a git ref (all apps if shared code changed), then the category
suites (windows/suites/<suite>) to rebuild: a suite whose own folder or any of whose member apps changed, or
every suite when shared code or tools/suite_build.py changed. build.bat builds an app or a suite by its name."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "windows" / "shared"))
from smallapps_win import suite as S  # noqa: E402

apps = sorted(p.name for p in (ROOT / "windows" / "apps").iterdir() if p.is_dir())
suites = {d.name: set(S.read_suite(d.name, ROOT / "windows").members) for d in S.suite_dirs(ROOT / "windows")}


def show(changed_apps, changed_suites) -> None:
    out = sorted(changed_apps) + sorted(s for s, members in suites.items()
                                        if s in changed_suites or members & set(changed_apps))
    print("\n".join(out))


base = sys.argv[1] if len(sys.argv) > 1 else ""
if not base or set(base) == {"0"}:
    show(apps, suites)
    sys.exit()
try:
    out = subprocess.run(["git", "diff", "--name-only", f"{base}...HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
except subprocess.CalledProcessError:
    show(apps, suites)
    sys.exit()
files = [f for f in out.splitlines() if f.startswith("windows/")]
if any(f.startswith(("windows/shared/", "windows/build.bat", "windows/requirements")) for f in files):
    show(apps, suites)
else:
    changed = {f.split("/")[2] for f in files if f.startswith("windows/apps/") and f.split("/")[2] in apps}
    own = {f.split("/")[2] for f in files if f.startswith("windows/suites/") and f.split("/")[2] in suites}
    show(changed, own | (set(suites) if "windows/tools/suite_build.py" in files else set()))
