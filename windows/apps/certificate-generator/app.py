"""Certificate Generator — bulk certificates from a name list."""
from pathlib import Path

import core
from smallapps_win.images import FILETYPES
from smallapps_win.spec import Input, Result, fail, number

MODES = ["One PDF, a page per name", "A separate PDF for each name"]


def compute(v: dict) -> Result:
    pasted = (v["names"] or "").strip()
    list_file = (v["list_file"] or "").strip()
    if pasted and list_file:
        fail("Use either the typed names or a list file, not both.")
    if list_file:
        headers, rows = core.read_table(list_file, "name list")
        records = core.records_from_table(headers, rows, v["name_col"])
    else:
        records = core.names_from_text(pasted)
    core.check_records(records)
    if v["mode"] not in MODES:
        fail("Choose how to save the certificates.")
    signers = [s.strip() for s in (v["signers"] or "").split(",") if s.strip()]
    if len(signers) > 3:
        fail("Enter at most 3 signature labels, separated by commas.")
    opts = {"org": v["org"].strip(), "title": v["title"].strip(), "above": v["above"].strip(),
            "body": v["body"].strip(), "date": v["date"].strip(), "signers": signers,
            "color": core.parse_color(v["color"], "Accent colour"),
            "name_pos": number(v["name_pos"], "Name position", minimum=45, maximum=60)}
    core.check_layout(records, opts)  # a wrong {placeholder} or over-long text is reported before any file is made
    background = core.load_background(v["background"]) if (v["background"] or "").strip() else None
    out_text = (v["out"] or "").strip().strip('"')
    if out_text:
        folder = Path(out_text)
        if not folder.is_dir():
            fail(f"Folder not found: {folder}")
    elif list_file:
        folder = Path(list_file.strip('"')).parent
    else:
        fail("Choose a folder to save the certificates in.")
    separate = v["mode"] == MODES[1]
    out = core.unique_path(folder / "certificates") if separate else core.unique_path(folder / "certificates.pdf")
    rows = core.make(records, opts, out, separate, background)
    names = [r["name"].lower() for r in records]
    repeats = len(names) - len(set(names))
    note = "Print on A4, landscape, at 100% (actual size)."
    if repeats:
        note += f" {repeats} name(s) appear more than once in the list; each got its own certificate."
    return Result(items=[("Certificates", f"{len(rows):,}"), ("Saved as", str(out)),
                         ("Files", "1 PDF" if not separate else f"{len(rows):,} PDFs")],
                  columns=["#", "Name", "Saved"], rows=rows, note=note)


SPEC = {
    "slug": "certificate-generator",
    "name": "Certificate Generator",
    "tagline": "Bulk certificates from a name list",
    "button": "Make certificates",
    "inputs": [
        Input("names", "Names (one per line)", "multiline", help="Numbering like '1. ' is removed. Or leave empty and choose a list file."),
        Input("list_file", "Or a list file (Excel .xlsx or CSV)", "file", filetypes=core.TABLE_TYPES),
        Input("name_col", "Name column in the list file", value="Name"),
        Input("org", "School or organisation (optional)", value=""),
        Input("title", "Certificate title", value="Certificate of Achievement"),
        Input("above", "Line above the name", value="This certificate is proudly presented to"),
        Input("body", "Text under the name", value="for outstanding performance.",
              help="Use {Column} to fill from the list, e.g. for securing {Position} position in {Event}"),
        Input("date", "Date (optional)", help="Shown at the bottom, e.g. 15 December 2025"),
        Input("signers", "Signature labels", value="Principal, Class Teacher", help="Up to 3, separated by commas"),
        Input("color", "Accent colour", value="#1F3A93", help="A name like navy, maroon, darkgreen, or a code like #1F3A93"),
        Input("background", "Your own background design (optional)", "file", filetypes=FILETYPES,
              help="A wide JPG/PNG; the border is then left out and the text is printed on it"),
        Input("name_pos", "Name position (% from the top)", value="50", help="45 to 60; the lines above and below move with it"),
        Input("mode", "Save as", "select", value=MODES[0], options=MODES),
        Input("out", "Save into folder (empty = next to the list file)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
