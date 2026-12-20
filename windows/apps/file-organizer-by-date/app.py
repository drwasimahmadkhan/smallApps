"""File Organizer by Date — move photos and files into year/month folders."""
from collections import Counter
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    folder = (v["folder"] or "").strip().strip('"')
    if not folder:
        fail("Choose a folder.")
    src = Path(folder)
    d = (v["dest"] or "").strip().strip('"')
    dest = Path(d) if d else src
    if dest.exists() and not dest.is_dir():
        fail(f"The destination is a file, not a folder: {dest}")
    stats: dict = {}
    inside = d and dest.resolve() != src.resolve() and src.resolve() in dest.resolve().parents
    moves = core.plan(src, v["layout"], v["exif"], v["recursive"], stats, skip=dest if inside else None)
    extra = []
    if stats["links"]:
        extra.append(f"{stats['links']} link(s) or junction(s) were not followed, so files stored elsewhere stay put.")
    if stats["unreadable"]:
        extra.append(f"{stats['unreadable']} file(s) or folder(s) could not be read and were left where they are.")
    counts = Counter(m[1] for m in moves)
    from_exif = sum(1 for m in moves if m[3] == "date taken")
    rows = [[str(p.relative_to(src)), dt.strftime("%Y-%m-%d"), source, sub] for p, sub, dt, source in moves]
    cols = ["File", "Date", "Date from", "Folder"]
    dates = sorted(m[2] for m in moves)
    span = f"{dates[0]:%Y-%m-%d} to {dates[-1]:%Y-%m-%d}" if dates else "—"
    if v["apply"] and moves:
        failures: list = []
        n, bad = core.apply(dest, moves, v["copy"], failures)
        note = " ".join(([f"{bad} file(s) could not be {'copied' if v['copy'] else 'moved'}: "
                          + "; ".join(failures[:5]) + (" …" if bad > 5 else "")] if bad else []) + extra)
        return Result(items=[("Files " + ("copied" if v["copy"] else "moved"), str(n)), ("Folders", str(len(counts))),
                             ("Dates from photo 'date taken'", str(from_exif)), ("Date range", span)],
                      columns=cols, rows=rows, note=note)
    note = " ".join(["Preview only. Tick 'Organize now' to apply." if moves else "No files found in this folder."] + extra)
    return Result(items=[("Files found", str(len(moves))), ("Folders to create", str(len(counts))),
                         ("Dates from photo 'date taken'", str(from_exif)), ("Date range", span)],
                  columns=cols, rows=rows, note=note)


def confirm(v: dict):
    if v["apply"]:
        return f"{'Copy' if v['copy'] else 'Move'} the files into date folders as shown?"
    return None


SPEC = {
    "slug": "file-organizer-by-date",
    "name": "File Organizer by Date",
    "tagline": "Move photos and files into year/month folders",
    "button": "Organize",
    "inputs": [
        Input("folder", "Source folder", "folder"),
        Input("dest", "Destination folder (optional)", "folder", help="Default: the source folder"),
        Input("layout", "Folder layout", "select", "Year / Month", core.LAYOUTS),
        Input("exif", "Use photo 'date taken' when available", "check", True),
        Input("recursive", "Include subfolders", "check", False),
        Input("copy", "Copy instead of move", "check", False),
        Input("apply", "Organize now", "check", False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
