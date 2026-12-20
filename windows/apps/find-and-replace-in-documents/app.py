"""Find and Replace in Documents — replace text across DOCX files."""
from pathlib import Path

import core
from smallapps_win.files import unique_path
from smallapps_win.spec import Input, Result, fail

DOCX = [("Word documents", "*.docx"), ("All files", "*.*")]


def compute(v: dict) -> Result:
    if v["mode"] not in core.MODES:
        fail("Choose what to do.")
    pairs = core.parse_pairs(v["find"], v["replace"], v["more"])
    folder = (v["folder"] or "").strip().strip('"')
    out_dir = None
    if v["mode"] == core.MODES[1]:
        out_text = (v["out"] or "").strip().strip('"')
        if out_text:
            out_dir = Path(out_text)
            if not out_dir.is_dir():
                fail(f"Folder not found: {out_dir}")
    stats = core.WalkStats()
    paths = core.gather(v["files"], folder, bool(v["subfolders"]), out_dir, stats)
    common = Path(folder) if folder and not (v["files"] or "").strip() else None
    if v["mode"] == core.MODES[1] and out_dir is None:
        if common:  # beside the chosen folder, so a later run over that folder does not pick the copies up
            out_dir = unique_path(common.with_name(f"{common.name} (replaced)"))
        else:
            out_dir = unique_path(paths[0].parent / "replaced copies")
    rows, counts = core.process(paths, pairs, bool(v["match_case"]), bool(v["whole_words"]), v["mode"], out_dir, common)
    changed = sum(1 for r in rows if r[1])
    skipped = sum(1 for r in rows if r[2].startswith("skipped"))
    if out_dir is not None and not changed and out_dir.is_dir() and not any(out_dir.iterdir()):
        out_dir.rmdir()  # nothing to save: do not leave an empty folder behind
    notes = ["; ".join(f'"{a}" → "{b}": {n}' for (a, b), n in zip(pairs, counts))]
    if v["mode"] == core.MODES[0]:
        notes.append("Preview only: no file was changed.")
    elif v["mode"] == core.MODES[1] and changed:
        notes.append(f"Changed copies are in {out_dir}; the originals are untouched.")
    if skipped:
        notes.append(f"{skipped} file(s) could not be read or changed (see the table).")
    if stats.links:
        notes.append(f"{stats.links} link(s) or junction(s) were not followed.")
    if stats.unreadable:
        notes.append(f"{stats.unreadable} folder(s) could not be read and were left out.")
    return Result(items=[("Files searched", f"{len(rows):,}"), ("Files with matches", f"{changed:,}"),
                         ("Matches", f"{sum(r[1] for r in rows):,}"), ("Skipped", f"{skipped:,}")],
                  columns=["File", "Matches", "Result"], rows=rows, note=" ".join(notes))


def confirm(v: dict):
    if v["mode"] == core.MODES[2]:
        return "Change the original files? A .bak copy of each changed file is kept next to it."
    return None


SPEC = {
    "slug": "find-and-replace-in-documents",
    "name": "Find and Replace in Documents",
    "tagline": "Replace text across DOCX files",
    "button": "Run",
    "inputs": [
        Input("files", "Word files (.docx)", "files", filetypes=DOCX),
        Input("folder", "Or a folder of Word files", "folder"),
        Input("subfolders", "Include subfolders", "check", value=True),
        Input("find", "Find"),
        Input("replace", "Replace with", help="Leave empty to delete the found text"),
        Input("more", "More replacements (optional)", "multiline", help="One per line: old => new, e.g. 2024-25 => 2025-26"),
        Input("match_case", "Match case", "check", value=False),
        Input("whole_words", "Whole words only", "check", value=True),
        Input("mode", "Action", "select", value=core.MODES[0], options=core.MODES),
        Input("out", "Save copies into folder (empty = a new folder beside them)", "folder"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
