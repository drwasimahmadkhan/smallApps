"""Contract Clause Finder — search clauses across documents."""
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail

DOCS = [("Documents", "*.docx *.pdf *.txt"), ("All files", "*.*")]
VIEWS = ["Matching paragraphs", "Overview: which documents have each clause"]
MAX_ROWS = 20000


def compute(v: dict) -> Result:
    clauses = core.parse_clauses(v["clauses"])
    if v["view"] not in VIEWS:
        fail("Choose what the table shows.")
    folder = (v["folder"] or "").strip().strip('"')
    paths = core.gather(v["files"], folder, bool(v["subfolders"]))
    root = Path(folder) if folder and not (v["files"] or "").strip() else None
    hits, found, problems = core.search(paths, clauses, bool(v["whole_words"]), root)
    names = [n for n, _ in clauses]
    missing = {doc: [n for n in names if not c[n]] for doc, c in found.items()}
    notes = []
    if problems:
        notes.append(f"{len(problems)} document(s) could not be searched: "
                     + "; ".join(f"{d} ({why})" for d, why in problems[:10]) + ("…" if len(problems) > 10 else ""))
    if v["view"] == VIEWS[0]:
        cols, rows = ["Document", "Where", "Clause no.", "Clause type", "Text"], hits[:MAX_ROWS]
        if len(hits) > MAX_ROWS:
            notes.append(f"Only the first {MAX_ROWS:,} matches are shown.")
    else:
        cols = ["Document"] + names + ["Missing"]
        rows = [[doc] + [c[n] or "—" for n in names] + [", ".join(missing[doc]) or "none"] for doc, c in found.items()]
    gaps = sum(1 for m in missing.values() if m)
    notes.append("Key-word search only: a clause written in other words is not found, so read the contract itself.")
    return Result(items=[("Documents searched", f"{len(found):,}"), ("Matching paragraphs", f"{len(hits):,}"),
                         ("Documents missing a clause type", f"{gaps:,}"), ("Could not be read", f"{len(problems):,}")],
                  columns=cols, rows=rows, note=" ".join(notes))


SPEC = {
    "slug": "contract-clause-finder",
    "name": "Contract Clause Finder",
    "tagline": "Search clauses across documents",
    "button": "Search",
    "inputs": [
        Input("files", "Documents (.docx, .pdf, .txt)", "files", filetypes=DOCS),
        Input("folder", "Or a folder of documents", "folder"),
        Input("subfolders", "Include subfolders", "check", value=True),
        Input("clauses", "Clause types and their key words", "multiline", value=core.DEFAULT_CLAUSES,
              help="One per line: Name: word, phrase. A * at the end matches any ending (terminat*). Edit, delete or add lines"),
        Input("whole_words", "Whole words only (fee does not match coffee)", "check", value=True),
        Input("view", "Show", "select", value=VIEWS[0], options=VIEWS),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
