"""Document Template Filler — fill placeholders in DOCX templates."""
from pathlib import Path

import core
from smallapps_win.files import unique_path
from smallapps_win.spec import Input, Result, fail

DOCX = [("Word document", "*.docx"), ("All files", "*.*")]
SYNTAX_NAMES = list(core.SYNTAXES)


def compute(v: dict) -> Result:
    t = (v["template"] or "").strip().strip('"')
    if not t:
        fail("Choose the Word template (.docx).")
    template = Path(t)
    if not template.is_file():
        fail(f"File not found: {template}")
    if template.suffix.lower() != ".docx":
        fail(f"{template.name} is not a .docx file. Open it in Word and save it as .docx first.")
    if v["syntax"] not in core.SYNTAXES:
        fail("Choose how the placeholders are written.")
    sheet, typed = (v["sheet"] or "").strip(), (v["values"] or "").strip()
    if sheet and typed:
        fail("Use either a sheet or typed values, not both.")
    if sheet:
        headers, rows = core.read_table(sheet, "sheet")
        records = [{core.key(h): c for h, c in zip(headers, r)} for r in rows]
        available = headers
        name_col = (v["name_col"] or "").strip()
        name_key = core.key(headers[core.find_column(headers, name_col, "file names")]) if name_col else core.key(headers[0])
        if not records:
            fail("The sheet has column names but no rows to fill.")
    else:
        rec = core.parse_values(typed)
        records, available, name_key = [rec], list(rec), None
    used = core.placeholders(template, v["syntax"])
    if not used:
        fail(f"No {v['syntax']} placeholders found in {template.name}. Type them in the template, e.g. "
             f"{v['syntax'].replace('Name', 'Customer Name')}, or choose the matching placeholder style.")
    missing = core.check_fields(used, available, bool(v["leave_unknown"]))
    out_text = (v["out"] or "").strip().strip('"')
    out_dir = Path(out_text) if out_text else unique_path(template.parent / f"{template.stem} filled")
    if out_text and not out_dir.is_dir():
        fail(f"Folder not found: {out_dir}")
    table = core.fill_all(template, records, v["syntax"], out_dir, name_key, used)
    notes = [f"Placeholders in the template: {', '.join(used)}."]
    if missing:
        notes.append(f"Left unfilled (no value): {', '.join(missing)}.")
    if any(r[3] for r in table):
        notes.append("Some rows have empty cells, so those placeholders were filled with nothing.")
    unused = [a for a in available if core.key(a) not in {core.key(u) for u in used}]
    if unused:
        notes.append(f"Not used by the template: {', '.join(unused)}.")
    return Result(items=[("Documents made", f"{len(table):,}"), ("Placeholders", str(len(used))),
                         ("Saved in", str(out_dir))],
                  columns=["#", "File", "Places filled", "Note"], rows=table, note=" ".join(notes))


SPEC = {
    "slug": "document-template-filler",
    "name": "Document Template Filler",
    "tagline": "Fill placeholders in DOCX templates",
    "button": "Fill",
    "inputs": [
        Input("template", "Word template (.docx)", "file", filetypes=DOCX,
              help="Type placeholders in Word, e.g. Dear {{Name}}, your fee of Rs {{Amount}} is due on {{Due Date}}."),
        Input("sheet", "Sheet with one row per document (Excel .xlsx or CSV)", "file", filetypes=core.TABLE_TYPES,
              help="Column names match the placeholders (case does not matter)"),
        Input("values", "Or type the values for one document", "multiline",
              help="One per line: Name = Ali Khan. Use \\n for a line break"),
        Input("syntax", "Placeholders look like", "select", value=SYNTAX_NAMES[0], options=SYNTAX_NAMES),
        Input("name_col", "Name the files by column (sheet)", help="Empty = the first column"),
        Input("leave_unknown", "Leave unknown placeholders as they are", "check", value=False),
        Input("out", "Save into folder (empty = a new folder next to the template)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
