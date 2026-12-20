"""Long Path Finder — find paths longer than Windows limits."""
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail, number

LIMITS = {"Windows standard (259 characters)": 259, "OneDrive / SharePoint (400 characters)": 400,
          "Custom": None}


def compute(v: dict) -> Result:
    raw = (v.get("folder") or "").strip().strip('"')
    if not raw:
        fail("Choose a folder to check.")
    folder = Path(raw)
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    choice = v.get("limit", list(LIMITS)[0])
    if choice not in LIMITS:
        fail("Choose a path length limit.")
    limit = LIMITS[choice]
    if limit is None:
        limit = number(v.get("custom"), "Custom limit", integer=True, minimum=10, maximum=32767)
    new_base = (v.get("target") or "").strip().strip('"')
    if new_base and not (len(new_base) >= 2 and (new_base[1] == ":" or new_base.startswith(("\\\\", "/")))):
        fail("Enter the destination as a full path, for example D:\\Backup.")
    over, stats = core.scan(folder, limit, new_base)
    rows = [[r["length"], r["over"], r["kind"], r["path"], core.shorten_hint(r, limit)] for r in over]
    where = f"after copying into {new_base}" if new_base else "where they are now"
    note = (f"{len(over)} item(s) are over {limit} characters {where}. Programs that do not support long paths "
            "(including many backup tools and older Office versions) cannot open or copy them.") if over else \
        f"Every path is within {limit} characters {where}."
    if stats["unreadable"]:
        note += f" {stats['unreadable']} folder(s) could not be read (no permission)."
    return Result(items=[("Too long", f"{len(over):,}"), ("Checked", f"{stats['items']:,} files and folders"),
                         ("Longest path", f"{stats['longest']} characters"), ("Limit used", f"{limit} characters")],
                  columns=["Length", "Over by", "Type", "Path", "What to do"], rows=rows, note=note)


SPEC = {
    "slug": "long-path-finder",
    "name": "Long Path Finder",
    "tagline": "Find paths longer than Windows limits",
    "button": "Find",
    "inputs": [
        Input("folder", "Folder to check", "folder"),
        Input("limit", "Limit", "select", list(LIMITS)[0], list(LIMITS),
              help="Windows MAX_PATH is 260 including an end marker, so 259 characters is the longest full path."),
        Input("custom", "Custom limit (characters)", value="259", help="Only used when Limit is Custom."),
        Input("target", "Check as if copied into (optional)", value="",
              help="Example: D:\\Backup\\2024. Shows what would be too long after copying the folder there."),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
