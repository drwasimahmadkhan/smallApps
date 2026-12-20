"""File Search by Content — search text inside files in a folder."""
import os

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result, number

TEXT_TYPES = "txt, csv, log, md, ini, json, xml, html, htm, py, js, css, sql, bat, cfg, srt"


def compute(v: dict) -> Result:
    folder = need_folder(v["folder"])
    pattern = core.make_pattern(v["text"], bool(v["match_case"]), bool(v["whole_word"]), bool(v["regex"]))
    types = core.parse_types(v["types"])
    max_mb = number(v["max_mb"], "Skip files bigger than (MB)", positive=True, maximum=500)
    res = core.search(folder, pattern, types, bool(v["recursive"]), int(max_mb * 1024 * 1024))
    rows = [[os.path.relpath(p, folder), no, n, line] for p, no, line, n in res["hits"]]
    notes = []
    if res["truncated"]:
        notes.append(f"Only the first {len(rows):,} matching lines are listed.")
    skipped = []
    if res["binary"]:
        skipped.append(f"{res['binary']} binary file(s) such as pictures or .docx/.xlsx/.pdf")
    if res["big"]:
        skipped.append(f"{res['big']} file(s) over {max_mb:g} MB")
    if res["errors"]:
        skipped.append(f"{res['errors']} item(s) that could not be read")
    if skipped:
        notes.append("Skipped " + ", ".join(skipped) + ".")
    if not res["hits"]:
        notes.append("No matches found.")
    notes.append("Word, Excel and PDF files store text compressed, so they cannot be searched here.")
    return Result(items=[("Files with matches", f"{len(res['files']):,}"), ("Matching lines", f"{res['lines']:,}"),
                         ("Matches", f"{res['matches']:,}"), ("Files searched", f"{res['searched']:,}")],
                  columns=["File", "Line", "Matches", "Text"], rows=rows, note=" ".join(notes))


SPEC = {
    "slug": "file-search-by-content",
    "name": "File Search by Content",
    "tagline": "Search text inside files in a folder",
    "button": "Search",
    "inputs": [
        Input("folder", "Folder", "folder"),
        Input("text", "Text to find", help="A word or phrase. Urdu and other languages work in UTF-8 files."),
        Input("types", "Only these file types (optional)", value=TEXT_TYPES, help="Blank = every file that is text"),
        Input("match_case", "Match case", "check", value=False),
        Input("whole_word", "Whole words only", "check", value=False),
        Input("regex", "Text is a regular expression", "check", value=False),
        Input("recursive", "Include subfolders", "check", value=True),
        Input("max_mb", "Skip files bigger than (MB)", value="20"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
