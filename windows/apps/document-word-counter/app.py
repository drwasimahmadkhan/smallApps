"""Document Word Counter — count words in many Word (.docx) files at once."""
import core
from smallapps_win.files import split_paths
from smallapps_win.spec import Input, Result, fail

FILETYPES = [("Word documents", "*.docx *.docm"), ("All files", "*.*")]
MAX_FILES = 5000


def compute(v: dict) -> Result:
    files = (v.get("files") or "").strip()
    folder = (v.get("folder") or "").strip()
    if not files and not folder:
        fail("Choose some Word files or a folder of them.")
    picked = split_paths(files, "Word files") if files else []
    docs = core.find_documents(picked, folder, bool(v.get("recursive")))
    if not docs:
        fail("No Word .docx files found in that folder.")
    if len(docs) > MAX_FILES:
        fail(f"Found {len(docs):,} files; choose at most {MAX_FILES:,} at a time.")
    total = core.Counts()
    rows, ok = [], 0
    for p in docs:
        try:
            c, pages = core.analyse(p, bool(v.get("notes")), bool(v.get("headers")))
        except ValueError as e:
            rows.append([p.name, f"Skipped: {e}", "", "", "", ""])
            continue
        ok += 1
        total.add(c)
        rows.append([p.name, c.words, c.chars_no_spaces, c.chars_with_spaces, c.paragraphs, pages or "—"])
    if ok > 1:
        rows.append(["Total", total.words, total.chars_no_spaces, total.chars_with_spaces, total.paragraphs, ""])
    return Result(items=[("Total words", f"{total.words:,}"), ("Documents counted", f"{ok} of {len(docs)}"),
                         ("Characters (no spaces)", f"{total.chars_no_spaces:,}"),
                         ("Average words per document", f"{round(total.words / ok):,}" if ok else "—")],
                  columns=["Document", "Words", "Characters (no spaces)", "Characters (with spaces)",
                           "Paragraphs", "Pages (as saved by Word)"],
                  rows=rows,
                  note="Files are only read, never changed. Counts can differ from Word by a few words on "
                       "unusual symbols; pages are the number Word stored when the file was last saved.")


SPEC = {
    "slug": "document-word-counter",
    "name": "Document Word Counter",
    "tagline": "Count words in many DOCX files",
    "button": "Count words",
    "inputs": [
        Input("files", "Word files (pick files, or a folder below)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of Word files", "folder"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("notes", "Count footnotes, endnotes and text boxes (as Word does)", "check", value=True),
        Input("headers", "Also count headers and footers", "check", value=False,
              help="Word's own count leaves headers and footers out"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
