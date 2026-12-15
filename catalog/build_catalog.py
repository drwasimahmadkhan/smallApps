#!/usr/bin/env python3
"""Build catalog/ideas.json from catalog/source/*.txt and the apps on disk.

An idea is marked "built" only when its app folder exists with the files the
platform's test suite needs. CI runs those tests, so a merged "built" app is
always a tested app. Exit code 1 on any inconsistency (duplicates, orphans).
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = {"web": "web.txt", "windows": "windows.txt", "android": "android.txt"}
PLATFORM_LABEL = {"web": "Web", "windows": "Windows", "android": "Android"}

# Files an app folder must contain to count as built.
REQUIRED = {
    "web": ["logic.js", "logic.test.js", "index.html", "README.md"],
    "windows": ["core.py", "app.py", "test_core.py", "README.md"],
    "android": ["README.md"],
}


def slugify(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    s = s.replace("&", " and ").replace("+", " plus ").replace("/", " ")
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return re.sub(r"-{2,}", "-", s)


def parse_source(platform: str, path: Path) -> list[dict]:
    ideas, category = [], None
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("## "):
            category = line[3:].strip()
            continue
        if "|" not in line:
            raise SystemExit(f"{path.name}:{lineno}: expected 'Name | tagline'")
        name, tagline = (p.strip() for p in line.split("|", 1))
        if not category:
            raise SystemExit(f"{path.name}:{lineno}: idea before any '## Category'")
        if not name or not tagline:
            raise SystemExit(f"{path.name}:{lineno}: empty name or tagline")
        ideas.append({"platform": platform, "category": category, "name": name, "tagline": tagline,
                      "slug": slugify(name)})
    return ideas


def android_built(app_dir: Path) -> bool:
    has_logic = any((app_dir / "src/main/logic").rglob("*.kt"))
    has_test = any((app_dir / "src/test").rglob("*Test.kt"))
    has_ui = any((app_dir / "src/main/java").rglob("MainActivity.kt"))
    return has_logic and has_test and has_ui


def is_built(platform: str, app_dir: Path) -> bool:
    if not app_dir.is_dir():
        return False
    if not all((app_dir / f).is_file() for f in REQUIRED[platform]):
        return False
    if platform == "android":
        return android_built(app_dir)
    return True


def build() -> dict:
    errors: list[str] = []
    all_ideas: list[dict] = []
    for platform, fname in SOURCES.items():
        ideas = parse_source(platform, ROOT / "catalog" / "source" / fname)
        seen: dict[str, str] = {}
        for idea in ideas:
            if idea["slug"] in seen:
                errors.append(f"duplicate {platform} slug '{idea['slug']}' ({idea['name']} / {seen[idea['slug']]})")
            seen[idea["slug"]] = idea["name"]
            app_dir = ROOT / platform / "apps" / idea["slug"]
            idea["path"] = f"{platform}/apps/{idea['slug']}"
            idea["status"] = "built" if is_built(platform, app_dir) else "planned"
            if app_dir.is_dir() and idea["status"] != "built":
                errors.append(f"{idea['path']} exists but is missing required files")
        # App folders on disk without an idea are orphans.
        apps_root = ROOT / platform / "apps"
        if apps_root.is_dir():
            for d in sorted(p for p in apps_root.iterdir() if p.is_dir()):
                if d.name not in seen:
                    errors.append(f"{platform}/apps/{d.name} has no idea in catalog/source/{fname}")
        all_ideas.extend(ideas)

    for i, idea in enumerate(all_ideas, 1):
        idea["id"] = i
    if errors:
        print("\n".join("ERROR: " + e for e in errors), file=sys.stderr)
        raise SystemExit(1)

    summary = {"total": len(all_ideas), "built": sum(i["status"] == "built" for i in all_ideas),
               "by_platform": {}}
    for p in SOURCES:
        items = [i for i in all_ideas if i["platform"] == p]
        summary["by_platform"][p] = {"label": PLATFORM_LABEL[p], "total": len(items),
                                     "built": sum(i["status"] == "built" for i in items)}
    keys = ["id", "slug", "name", "platform", "category", "tagline", "status", "path"]
    return {"summary": summary, "ideas": [{k: i[k] for k in keys} for i in all_ideas]}


README_START = "<!-- counts:start -->"
README_END = "<!-- counts:end -->"


def readme_with_counts(readme: str, summary: dict) -> str:
    """Replace the counts table between the markers in the root README."""
    if README_START not in readme or README_END not in readme:
        return readme
    rows = ["| Platform | Ideas | Built and tested |", "|---|---:|---:|"]
    for v in summary["by_platform"].values():
        rows.append(f"| {v['label']} | {v['total']} | {v['built']} |")
    rows.append(f"| **Total** | **{summary['total']}** | **{summary['built']}** |")
    head, rest = readme.split(README_START, 1)
    _, tail = rest.split(README_END, 1)
    return head + README_START + "\n" + "\n".join(rows) + "\n" + README_END + tail


def main() -> None:
    data = build()
    out = ROOT / "catalog" / "ideas.json"
    text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    readme_path = ROOT / "README.md"
    readme = readme_path.read_text(encoding="utf-8") if readme_path.exists() else ""
    new_readme = readme_with_counts(readme, data["summary"])
    if "--check" in sys.argv:
        if not out.exists() or out.read_text(encoding="utf-8") != text:
            raise SystemExit("catalog/ideas.json is out of date: run python catalog/build_catalog.py")
        if new_readme != readme:
            raise SystemExit("README.md counts are out of date: run python catalog/build_catalog.py")
        print("catalog up to date:", data["summary"]["built"], "built of", data["summary"]["total"])
        return
    out.write_text(text, encoding="utf-8")
    if new_readme != readme:
        readme_path.write_text(new_readme, encoding="utf-8")
    s = data["summary"]
    print(f"{s['total']} ideas, {s['built']} built:",
          ", ".join(f"{v['label']} {v['built']}/{v['total']}" for v in s["by_platform"].values()))


if __name__ == "__main__":
    main()
