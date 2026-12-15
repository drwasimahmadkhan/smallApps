"""Print Windows app folders changed since a git ref (all apps if shared code changed)."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
apps = sorted(p.name for p in (ROOT / "windows" / "apps").iterdir() if p.is_dir())
base = sys.argv[1] if len(sys.argv) > 1 else ""
if not base or set(base) == {"0"}:
    print("\n".join(apps))
    sys.exit()
try:
    out = subprocess.run(["git", "diff", "--name-only", f"{base}...HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
except subprocess.CalledProcessError:
    print("\n".join(apps))
    sys.exit()
files = [f for f in out.splitlines() if f.startswith("windows/")]
if any(f.startswith(("windows/shared/", "windows/build.bat", "windows/requirements")) for f in files):
    print("\n".join(apps))
else:
    print("\n".join(sorted({f.split("/")[2] for f in files if f.startswith("windows/apps/") and f.split("/")[2] in apps})))
