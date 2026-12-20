"""File Type Statistics — count files and size by extension."""
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail, human_size, number

SORTS = ["Total size", "File count", "Name"]


def compute(v: dict) -> Result:
    folder = (v.get("folder") or "").strip().strip('"')
    if not folder:
        fail("Choose a folder or drive.")
    limit = number(v.get("limit", "50"), "Rows to show", integer=True, minimum=1, maximum=10000)
    stats, skipped = core.scan(Path(folder), bool(v.get("subfolders", True)), bool(v.get("hidden", True)))
    grouped = v.get("group") == "Type group"
    if grouped:
        stats = core.by_group(stats)
    total_files = sum(s[0] for s in stats.values())
    total_bytes = sum(s[1] for s in stats.values())
    rows_all = core.ordered(stats, v.get("sort", SORTS[0]))
    shown, rest = rows_all[:limit], rows_all[limit:]
    table = [[key, f"{n:,}", human_size(size), _share(size, total_bytes), human_size(size / n),
              Path(path).name] for key, (n, size, big, path) in shown]
    if rest:
        rn, rs = sum(s[0] for _, s in rest), sum(s[1] for _, s in rest)
        table.append([f"({len(rest)} more types)", f"{rn:,}", human_size(rs), _share(rs, total_bytes),
                      human_size(rs / rn), ""])
    top = core.ordered(stats, "Total size")[0] if stats else None
    note = "No files found." if not total_files else ""
    if skipped:
        note = (note + " " if note else "") + f"{skipped} item(s) could not be read (no permission) and are not counted."
    return Result(items=[("Files", f"{total_files:,}"), ("Total size", human_size(total_bytes)),
                         ("Groups" if grouped else "File types", str(len(stats))),
                         ("Biggest share", f"{top[0]} ({_share(top[1][1], total_bytes)})" if top else "—")],
                  columns=["Type group" if grouped else "Extension", "Files", "Total size", "Share of size",
                           "Average size", "Largest file"], rows=table, note=note)


def _share(part: float, total: float) -> str:
    return f"{part / total * 100:.1f}%" if total else "0.0%"


SPEC = {
    "slug": "file-type-statistics",
    "name": "File Type Statistics",
    "tagline": "Count files and size by extension",
    "button": "Count",
    "inputs": [
        Input("folder", "Folder or drive", "folder"),
        Input("subfolders", "Include subfolders", "check", True),
        Input("hidden", "Include hidden files", "check", True),
        Input("group", "Count by", "select", "Extension", ["Extension", "Type group"],
              help="Type group adds up e.g. .jpg + .png + .heic as Images."),
        Input("sort", "Sort by", "select", SORTS[0], SORTS),
        Input("limit", "Rows to show", value="50", help="The rest are added up in one line."),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
