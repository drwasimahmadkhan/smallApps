"""Bulk Document Renamer — rename documents by title inside."""
import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result, fail, number

ACTIONS = ["Preview", "Rename files", "Undo last rename"]
TYPES = {"Word, PDF and text files": core.DOC_EXT, "Word files only": (".docx",), "PDF files only": (".pdf",)}


def compute(v: dict) -> Result:
    folder = need_folder(v["folder"])
    if v["action"] not in ACTIONS:
        fail("Choose what to do.")
    if v["action"] == ACTIONS[2]:
        n, missing = core.undo(folder)
        return Result(items=[("Files given their old names back", str(n)),
                             ("Not found (left as they are)", str(len(missing))), ("Folder", str(folder))],
                      columns=["Name in the log not found"] if missing else [], rows=[[m] for m in missing],
                      note="Documents moved, renamed again or deleted since the rename could not be given their "
                           "old names." if missing else "")
    if v["source"] not in core.SOURCES or v["types"] not in TYPES:
        fail("Choose where the title comes from and which files to rename.")
    max_len = number(v["max_len"], "Longest title", integer=True, minimum=10, maximum=150)
    template = (v["template"] or "").strip() or "{title}"
    stats = core.WalkStats()
    paths = core.list_docs(folder, bool(v["subfolders"]), TYPES[v["types"]], stats)
    if not paths:
        fail("No documents found in this folder (.docx, .pdf, .txt, .md).")
    rows = core.plan(paths, template, v["source"] == core.SOURCES[0], max_len)
    table = [[str(r["path"].relative_to(folder)), r["new"] or "—", r["title"][:120], r["source"], r["status"]] for r in rows]
    to_do = sum(1 for r in rows if r["status"] == "ok")
    skipped = sum(1 for r in rows if r["status"].startswith("skipped"))
    items = [("Documents", str(len(rows))), ("To rename", str(to_do)), ("Skipped (no title found)", str(skipped))]
    cols = ["Document", "New name", "Title found", "From", "Status"]
    walk_note = " ".join(x for x in (
        f"{stats.links} link(s) or junction(s) were not followed." if stats.links else "",
        f"{stats.unreadable} folder(s) could not be read and were left out." if stats.unreadable else "") if x)
    if v["action"] == ACTIONS[1]:
        if not to_do:
            fail("Nothing to rename: every document already has its title as its name, or no title was found.")
        if (folder / core.LOG).exists() and not core.is_own_log(folder / core.LOG):
            fail(f"A file named {core.LOG} is already in the folder and is not this app's undo log. "
                 "Rename or move it first, so it is not replaced.")
        n = core.apply(rows, folder / core.LOG)
        return Result(items=[("Renamed", str(n))] + items[2:], columns=cols, rows=table,
                      note=f"An undo log was saved as {core.LOG} in the folder; choose 'Undo last rename' to go back. "
                      + walk_note)
    return Result(items=items, columns=cols, rows=table,
                  note="Preview only: nothing was renamed. Check the titles, then choose 'Rename files'. " + walk_note)


def confirm(v: dict):
    if v["action"] == ACTIONS[1]:
        return "Rename the documents as shown in the preview? An undo log will be saved."
    if v["action"] == ACTIONS[2]:
        return "Give the documents back the names they had before the last rename?"
    return None


SPEC = {
    "slug": "bulk-document-renamer",
    "name": "Bulk Document Renamer",
    "tagline": "Rename documents by title inside",
    "button": "Run",
    "inputs": [
        Input("folder", "Folder of documents", "folder"),
        Input("types", "Files to rename", "select", value=list(TYPES)[0], options=list(TYPES)),
        Input("source", "Take the title from", "select", value=core.SOURCES[0], options=core.SOURCES,
              help="The title property is often stale (e.g. copied from an old document); choose the second to ignore it"),
        Input("template", "New name", value="{title}", help="Tokens: {title}, {name} = old name, {date} = modified date"),
        Input("max_len", "Longest title (characters)", value="80"),
        Input("subfolders", "Include subfolders", "check", value=False),
        Input("action", "Action", "select", value=ACTIONS[0], options=ACTIONS),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
