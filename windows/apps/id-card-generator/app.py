"""ID Card Generator — staff or student ID cards from a sheet."""
from pathlib import Path

import core
from smallapps_win.files import unique_path
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    headers, rows = core.read_table(v["sheet"], "sheet")
    people, fields, has_photo_col = core.build_records(headers, rows, v["name_col"], v["id_col"], v["fields"], v["photo_col"])
    org = " ".join((v["org"] or "").split())
    if not org:
        fail("Enter the school or organisation name for the top of the card.")
    if v["orientation"] not in core.ORIENTATIONS:
        fail("Choose landscape or portrait cards.")
    opts = {"org": org, "title": " ".join((v["title"] or "").split()), "footer": " ".join((v["footer"] or "").split()),
            "id_label": " ".join((v["id_label"] or "").split()), "orientation": v["orientation"],
            "color": core.parse_color(v["color"], "Card colour")}
    for p in people:
        core.fill_in(opts["footer"], p["rec"])  # a wrong {placeholder} is reported before the PDF is made
    photos = core.photo_index(v["photos"])
    out_text = (v["out"] or "").strip().strip('"')
    folder = Path(out_text) if out_text else Path(v["sheet"].strip().strip('"')).parent
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    out = unique_path(folder / "ID cards.pdf")
    table = core.make(people, opts, photos, has_photo_col, out)
    per_page = len(core.sheet_grid(v["orientation"])[1])
    missing = sum(1 for r in table if not r[3].startswith("photo;") and r[3] != "photo")
    notes = [f"Print on A4 at 100% (actual size, not 'fit to page'); each card is 85.6 × 54 mm, {per_page} per page."]
    if photos and missing:
        notes.append(f"{missing} card(s) have no photo: grey box with initials. Check the file names in the photo folder.")
    if not has_photo_col and photos:
        notes.append("No photo column, so photos were matched by ID (e.g. 1023.jpg).")
    return Result(items=[("Cards", f"{len(table):,}"), ("Pages", f"{-(-len(table) // per_page):,}"),
                         ("Without photo", f"{missing:,}"), ("Saved as", str(out))],
                  columns=["#", "Name", "ID", "Photo", "Page"], rows=table, note=" ".join(notes))


SPEC = {
    "slug": "id-card-generator",
    "name": "ID Card Generator",
    "tagline": "Staff or student ID cards from a sheet",
    "button": "Make ID cards",
    "inputs": [
        Input("sheet", "Sheet of people (Excel .xlsx or CSV)", "file", filetypes=core.TABLE_TYPES,
              help="First row = column names, e.g. Name, Roll No, Class, Blood Group, Photo"),
        Input("photos", "Photo folder (optional)", "folder", help="Photos are matched by the Photo column, or by the ID"),
        Input("org", "School or organisation", help="Printed in the coloured band at the top"),
        Input("title", "Card title", value="STUDENT ID CARD"),
        Input("name_col", "Name column", value="Name"),
        Input("id_col", "ID / roll number column (optional)", value="Roll No"),
        Input("id_label", "Label printed before the ID", value="Roll No"),
        Input("fields", "Other columns to print", value="Class, Blood Group",
              help="Up to 5, separated by commas, e.g. Father Name, Class, Blood Group, Phone"),
        Input("photo_col", "Photo file name column (optional)", value="Photo"),
        Input("footer", "Footer line (optional)", value="", help="e.g. Valid till 31-03-2026, or {Phone}"),
        Input("color", "Card colour", value="#0B5345", help="A name like navy or maroon, or a code like #0B5345"),
        Input("orientation", "Card shape", "select", value=core.ORIENTATIONS[0], options=core.ORIENTATIONS),
        Input("out", "Save into folder (empty = next to the sheet)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
