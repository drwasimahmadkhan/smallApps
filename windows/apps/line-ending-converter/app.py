"""Line Ending Converter — CRLF and LF conversion in bulk."""
from pathlib import Path

import core
from smallapps_win.files import split_paths
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    target_name = v.get("target", list(core.TARGETS)[0])
    if target_name not in core.TARGETS:
        fail("Choose Windows (CRLF) or Unix (LF).")
    eol, lone_cr = core.TARGETS[target_name], bool(v.get("lone_cr"))
    files_value = (v.get("files") or "").strip()
    folder_value = (v.get("folder") or "").strip().strip('"')
    if files_value:
        paths, root = split_paths(files_value, "text files"), None
    elif folder_value:
        root = Path(folder_value)
        paths = core.collect(root, v.get("pattern", core.DEFAULT_PATTERN), bool(v.get("subfolders")))
        if not paths:
            fail("No files in that folder match the pattern.")
    else:
        fail("Choose the files, or a folder that holds them.")
    rows = core.plan(paths, eol, lone_cr)
    if v.get("apply"):
        done, failed = core.apply(rows, eol, lone_cr)
        note = f"Converted {done} file(s) to {target_name}." + (f" {failed} failed (see Status)." if failed else "")
    else:
        todo = sum(r["status"].startswith("convert") for r in rows)
        note = f"Preview only: {todo} file(s) would change. Tick 'Convert the files' to rewrite them." if todo \
            else f"Every file already uses {target_name}."
    table = [[str(r["path"].relative_to(root)) if root else str(r["path"]), r["found"], r["lines"], r["status"]]
             for r in rows]
    return Result(items=[("Files checked", str(len(rows))),
                         ("Converted" if v.get("apply") else "Would change",
                          str(sum(r["status"].startswith("convert") for r in rows))),
                         ("Already OK", str(sum(r["status"].startswith("already") for r in rows))),
                         ("Skipped or failed", str(sum(r["status"].startswith(("skip", "failed")) for r in rows)))],
                  columns=["File", "Line endings found", "Line breaks", "Status"], rows=table, note=note)


def confirm(v: dict):
    if v.get("apply"):
        return f"Rewrite the matching files with {v.get('target')} line endings? Only the line breaks change."
    return None


SPEC = {
    "slug": "line-ending-converter",
    "name": "Line Ending Converter",
    "tagline": "CRLF and LF conversion in bulk",
    "button": "Run",
    "inputs": [
        Input("files", "Files", "files", help="Pick files, or leave blank and choose a folder below."),
        Input("folder", "Or files in a folder", "folder"),
        Input("pattern", "Only files matching (folder)", value=core.DEFAULT_PATTERN, help="Separate with ;"),
        Input("subfolders", "Include subfolders (skips .git and node_modules)", "check", True),
        Input("target", "Convert to", "select", list(core.TARGETS)[0], list(core.TARGETS)),
        Input("lone_cr", "Also convert lone CR (old Mac) line breaks", "check", False),
        Input("apply", "Convert the files", "check", False),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
