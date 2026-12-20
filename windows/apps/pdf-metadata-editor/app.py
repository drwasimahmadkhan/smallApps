"""PDF Metadata Editor — edit a PDF's title and author."""
import core
from smallapps_win.files import output_file, split_paths
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    mode = v["mode"]
    if mode not in core.MODES:
        fail("Choose what to do.")
    src = split_paths(v["file"], "PDF", suffixes=(".pdf",))[0]
    old = core.read_meta(src)
    if mode == core.MODES[0]:
        return Result(items=[(k.title(), old[k] or "(empty)") for k in core.FIELDS])
    typed = {k: (v.get(k) or "").strip() for k in core.FIELDS}
    if mode == core.MODES[1] and not any(typed.values()):
        fail("Type at least one new value, or choose 'Set exactly as typed' to clear the details.")
    out = output_file(v["out"], src.with_name(f"{src.stem} edited.pdf"), ".pdf")
    restricted = core.is_restricted(src)
    new = core.write_meta(src, out, typed, mode == core.MODES[1])
    changed = sum(1 for k in core.FIELDS if old[k] != new[k])
    note = "The original file is unchanged."
    if restricted:
        note += (" The original had printing or copying restrictions (opens without a password); the edited copy "
                 "has none. Keep the original if those restrictions matter.")
    return Result(columns=["Field", "Before", "After"],
                  rows=[[k.title(), old[k], new[k]] for k in core.FIELDS],
                  items=[("Saved as", str(out)), ("Fields changed", str(changed)),
                         ("Restrictions", "removed in the copy" if restricted else "none")],
                  note=note)


SPEC = {
    "slug": "pdf-metadata-editor",
    "name": "PDF Metadata Editor",
    "tagline": "Edit title and author",
    "button": "Apply",
    "inputs": [
        Input("file", "PDF file", "file", filetypes=[("PDF files", "*.pdf")]),
        Input("mode", "What to do", "select", value=core.MODES[0], options=core.MODES),
        Input("title", "Title"),
        Input("author", "Author", help="Separate several authors with ;"),
        Input("subject", "Subject"),
        Input("keywords", "Keywords"),
        Input("out", "Save as (empty = '<name> edited.pdf')", "savefile", filetypes=[("PDF files", "*.pdf")]),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
