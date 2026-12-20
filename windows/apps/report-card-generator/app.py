"""Report Card Generator — student report cards from a marks sheet."""
from pathlib import Path

import core
from smallapps_win.files import unique_path
from smallapps_win.spec import Input, Result, fail, number


def compute(v: dict) -> Result:
    headers, rows = core.read_table(v["sheet"], "marks sheet")
    ni, info, subs = core.pick_columns(headers, v["name_col"], v["info_cols"], v["subjects"])
    subjects = [headers[i] for i in subs]
    totals = core.parse_totals(v["totals"], subjects)
    pass_pct = number(v["pass_pct"], "Pass mark", minimum=0, maximum=100)
    scale = core.parse_scale(v["scale"])
    students = core.results(headers, rows, ni, info, subs, totals, pass_pct, scale)
    signers = [x.strip() for x in (v["signers"] or "").split(",") if x.strip()]
    if len(signers) > 4:
        fail("Enter at most 4 signature labels, separated by commas.")
    opts = {"school": " ".join((v["school"] or "").split()), "exam": " ".join((v["exam"] or "").split()),
            "signers": signers, "color": core.parse_color(v["color"], "Colour")}
    out_text = (v["out"] or "").strip().strip('"')
    folder = Path(out_text) if out_text else Path(v["sheet"].strip().strip('"')).parent
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    out = core.make_pdf(students, opts, unique_path(folder / "report cards.pdf"))
    passed = sum(1 for s in students if s["result"] == "Pass")
    avg = sum(s["pct"] for s in students) / len(students)
    table = [[s["position"], s["name"], f"{core.show(s['got'])} / {core.show(s['out_of'])}", f"{s['pct']:.2f}",
              s["grade"], s["result"], ", ".join(s["failed"])] for s in students]
    return Result(items=[("Students", str(len(students))), ("Passed", f"{passed} ({core.pct(passed, len(students)):.1f}%)"),
                         ("Class average", f"{avg:.2f}%"), ("Top score", f"{max(s['pct'] for s in students):.2f}%"),
                         ("Saved as", str(out))],
                  columns=["Position", "Name", "Marks", "%", "Grade", "Result", "Failed or absent in"], rows=table,
                  note=f"Subjects: {', '.join(subjects)}. Pass mark {pass_pct:g}% in each subject. "
                       "Export CSV saves this result sheet.")


SPEC = {
    "slug": "report-card-generator",
    "name": "Report Card Generator",
    "tagline": "Student report cards from marks sheet",
    "button": "Make report cards",
    "inputs": [
        Input("sheet", "Marks sheet (Excel .xlsx or CSV)", "file", filetypes=core.TABLE_TYPES,
              help="One row per student: Name, Roll No, then one column of marks per subject. A = absent"),
        Input("name_col", "Name column", value="Name"),
        Input("info_cols", "Other columns to print (not subjects)", value="Roll No",
              help="e.g. Roll No, Father Name, Class. Every other column is a subject"),
        Input("subjects", "Subject columns (optional)", help="Leave empty to use every other column"),
        Input("totals", "Total marks", value="100", help="One number for all, or e.g. 100, Urdu 75, Islamiat 50"),
        Input("pass_pct", "Pass mark (% in each subject)", value="33"),
        Input("scale", "Grade scale (grade and lowest %)", value=core.DEFAULT_SCALE, help="Below the lowest = F"),
        Input("school", "School name", value=""),
        Input("exam", "Exam", value="Annual Examination"),
        Input("signers", "Signature labels", value="Class Teacher, Principal, Parent"),
        Input("color", "Colour", value="#1F3A93"),
        Input("out", "Save into folder (empty = next to the sheet)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
