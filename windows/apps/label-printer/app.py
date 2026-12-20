"""Label Printer — address labels from a list."""
from pathlib import Path

import core
from smallapps_win.files import output_file
from smallapps_win.spec import Input, Result, fail, number

SHEET_NAMES = list(core.SHEETS)
PDF = [("PDF file", "*.pdf")]


def compute(v: dict) -> Result:
    typed = (v["addresses"] or "").strip()
    list_file = (v["list_file"] or "").strip()
    if typed and list_file:
        fail("Use either the typed addresses or a list file, not both.")
    if list_file:
        headers, rows = core.read_table(list_file, "address list")
        addresses = core.addresses_from_table(headers, rows, v["columns"])
    else:
        addresses = core.addresses_from_text(typed)
    core.check_addresses(addresses)
    if v["sheet"] not in core.SHEETS:
        fail("Choose a label sheet.")
    sheet = core.SHEETS[v["sheet"]] or core.parse_custom(v["custom"])
    per_page = sheet[1] * sheet[2]
    start = number(v["start"], "Start at label number", integer=True, minimum=1, maximum=per_page)
    copies = number(v["copies"], "Copies of each label", integer=True, minimum=1, maximum=100)
    size = number(v["size"], "Text size", minimum=6, maximum=36)
    if not list_file and not (v["out"] or "").strip():
        fail("Choose where to save the labels PDF.")
    default = Path(list_file.strip('"')).with_name("labels.pdf") if list_file else Path("labels.pdf")
    out = output_file(v["out"], default, ".pdf")
    table, pages = core.make(addresses, sheet, out, start, copies, size, bool(v["first_bold"]), bool(v["outlines"]))
    used = start - 1 + len(table)
    left = pages * per_page - used
    smaller = sum(1 for r in table if r[5])
    notes = ["Print at 100% / actual size (not 'fit to page'). Try one page on plain paper held against a sheet first."]
    if smaller:
        notes.append(f"{smaller} label(s) needed smaller text or were shortened; see the last column.")
    return Result(items=[("Labels", f"{len(table):,}"), ("Pages", f"{pages:,}"),
                         ("Empty labels on the last page", f"{left:,}"), ("Saved as", str(out))],
                  columns=["#", "First line", "Page", "Row", "Column", "Note"], rows=table, note=" ".join(notes))


SPEC = {
    "slug": "label-printer",
    "name": "Label Printer",
    "tagline": "Address labels from a list",
    "button": "Make labels",
    "inputs": [
        Input("addresses", "Addresses (a blank line between addresses)", "multiline",
              help="Each line of an address becomes a line on the label"),
        Input("list_file", "Or a list file (Excel .xlsx or CSV)", "file", filetypes=core.TABLE_TYPES),
        Input("columns", "Columns to print, one line each (list file)", value="",
              help="e.g. Name, Address, City + Postcode, Phone. Empty = every column"),
        Input("sheet", "Label sheet", "select", value=SHEET_NAMES[0], options=SHEET_NAMES),
        Input("custom", "Custom sheet: columns, rows, width, height, gap across, gap down (mm)", value="3, 7, 63.5, 38.1, 2.54, 0"),
        Input("start", "Start at label number", value="1", help="To use a part-used sheet: 4 = skip the first 3 labels"),
        Input("copies", "Copies of each label", value="1"),
        Input("size", "Text size (points)", value="11", help="Shrinks by itself when an address is too long"),
        Input("first_bold", "First line in bold (the name)", "check", value=True),
        Input("outlines", "Draw label outlines (for a test print on plain paper)", "check", value=False),
        Input("out", "Save PDF as (empty = labels.pdf next to the list file)", "savefile", filetypes=PDF),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
