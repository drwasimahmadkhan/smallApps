"""TODO Comment Finder — find TODO and FIXME across a project."""
from collections import Counter
from pathlib import Path

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    folder = need_folder(v["folder"], "project folder")
    pat = core.make_tag_pattern(v["tags"], bool(v["match_case"]))
    types = core.parse_types(v["types"])
    skip = {s.lower() for s in core.parse_list(v["skip"])}
    res = core.scan(Path(folder), pat, types, skip, bool(v["comments_only"]))
    hits = res["hits"]
    by_tag = Counter(h[2] for h in hits)
    by_file = Counter(h[0] for h in hits)
    rows = [[tag, rel, no, author, note] for rel, no, tag, author, note in hits]
    busiest = by_file.most_common(1)
    notes = []
    if res["truncated"]:
        notes.append(f"Stopped after {len(hits):,} notes.")
    if not hits:
        notes.append("No tagged notes found.")
    if res["skipped"]:
        notes.append(f"{res['skipped']} file(s) were skipped (binary, over 5 MB or unreadable).")
    if v["comments_only"]:
        notes.append("Only tags after a comment mark (#, //, /*, <!--, and -- or ' where the language uses them) on the same line are listed.")
    return Result(items=[("Notes found", f"{len(hits):,}"),
                         ("By tag", ", ".join(f"{t} {n}" for t, n in by_tag.most_common()) or "-"),
                         ("Files with notes", f"{len(by_file):,} of {res['searched']:,} searched"),
                         ("Most notes in", f"{busiest[0][0]} ({busiest[0][1]})" if busiest else "-")],
                  columns=["Tag", "File", "Line", "Who", "Note"], rows=rows, note=" ".join(notes))


SPEC = {
    "slug": "todo-comment-finder",
    "name": "TODO Comment Finder",
    "tagline": "Find TODO and FIXME across a project",
    "button": "Find",
    "inputs": [
        Input("folder", "Project folder", "folder"),
        Input("tags", "Tags to find", value=core.DEFAULT_TAGS, help="Separate with commas. Add your own, e.g. NOTE"),
        Input("types", "File types", value=core.DEFAULT_TYPES, help="Blank = every text file"),
        Input("skip", "Skip folders named", value=core.DEFAULT_SKIP),
        Input("comments_only", "Only in comments", "check", True),
        Input("match_case", "Match case (TODO, not 'todo list')", "check", True),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
