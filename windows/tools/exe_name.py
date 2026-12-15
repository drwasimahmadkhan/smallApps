"""Print a file-system friendly exe name for an app slug (used by build.bat)."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
slug = sys.argv[1]
ideas = json.loads((ROOT / "catalog" / "ideas.json").read_text(encoding="utf-8"))["ideas"]
name = next(i["name"] for i in ideas if i["platform"] == "windows" and i["slug"] == slug)
print(re.sub(r"[^A-Za-z0-9]+", "", name.title()) or slug)
