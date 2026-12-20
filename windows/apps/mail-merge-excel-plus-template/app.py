"""Mail Merge (Excel + Template) — personalised letters from a sheet, without Word's mail merge wizard."""
import core
from smallapps_win.spec import Input

TEMPLATES = [("Word or text template", "*.docx *.txt"), ("All files", "*.*")]


def compute(v: dict):
    return core.run(v)


SPEC = {
    "slug": "mail-merge-excel-plus-template",
    "name": "Mail Merge (Excel + Template)",
    "tagline": "Personalised letters from a sheet",
    "button": "Merge",
    "inputs": [
        Input("template", "Template (Word .docx or .txt)", "file", filetypes=TEMPLATES,
              help="Word merge fields (Mailings > Insert Merge Field) or typed placeholders like {{Name}}. "
                   'Formats: {{Fee \\# "#,##0"}}, {{Due \\@ "d MMMM yyyy"}}, {{Name \\* Upper}}'),
        Input("sheet", "Sheet with one row per letter (Excel .xlsx or CSV)", "file", filetypes=core.TABLE_TYPES,
              help="First row = column names, matching the fields (case does not matter; First_Name = First Name)"),
        Input("filter", "Only rows where (optional)", help="e.g. City = Lahore, Fee Due > 0, Status != Paid"),
        Input("mode", "Save the letters as", "select", value=core.ONE, options=core.MODES),
        Input("name_col", "Name the files by column (one file per row)", help="Empty = the first column"),
        Input("out", "Save into folder (empty = next to the template)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
