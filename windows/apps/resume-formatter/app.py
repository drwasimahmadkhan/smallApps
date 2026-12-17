"""Resume Formatter — a clean resume (CV) PDF from a simple form."""
import re
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.files import output_file
from smallapps_win.spec import Input, Result

PDF = [("PDF files", "*.pdf")]


def compute(v: dict) -> Result:
    r = core.read_form(v)
    L = core.lay_out(r, v.get("page") or "A4", v.get("size") or "Normal")
    safe = re.sub(r'[<>:"/\\|?*]', "-", r.name).strip(" .") or "My"
    folder = Path.home() / "Documents"
    default = (folder if folder.is_dir() else Path.home()) / f"{safe} - Resume.pdf"
    out = output_file(v.get("out", ""), default, ".pdf")
    saved = core.write_pdf(core.pdf_bytes(L, f"{r.name} - Resume", datetime.now()), out)
    rows = [["Experience", len(r.experience), sum(len(e.bullets) for e in r.experience)],
            ["Education", len(r.education), sum(len(e.bullets) for e in r.education)],
            ["Skills", len(r.skills), ""]] + [[t, 1, len(e.bullets)] for t, e in r.other]
    pages = len(L.pages)
    note = "Open the PDF to check it before sending."
    if pages > 1 and v.get("size") != "Compact":
        note += " It runs over one page: choose Compact text or shorten the bullets to fit one page."
    return Result(items=[("Pages", str(pages)), ("Words", str(core.words(r))), ("Saved as", str(saved))],
                  columns=["Section", "Entries", "Bullet points"], rows=rows, note=note)


SPEC = {
    "slug": "resume-formatter",
    "name": "Resume Formatter",
    "tagline": "Clean resume PDF from a form",
    "button": "Make PDF",
    "inputs": [
        Input("name", "Full name"),
        Input("headline", "Headline", help="Your job title or goal, e.g. Accountant (ACCA) | 4 years in textiles"),
        Input("phone", "Phone"),
        Input("email", "Email"),
        Input("city", "City"),
        Input("link", "LinkedIn or website (optional)"),
        Input("summary", "Profile (2-3 lines about you)", "multiline"),
        Input("experience", "Experience", "multiline",
              help="One job per block, a blank line between jobs. First line: Title | Company | Dates (| City). "
                   "Then one line per point, starting with -"),
        Input("education", "Education", "multiline",
              help="Same layout: Degree | Institution | Year, then optional - lines (grades, projects)"),
        Input("skills", "Skills", "multiline", help="Separated by commas or one per line"),
        Input("other", "Other sections (optional)", "multiline",
              help="Heading on its own line (Languages, Certifications...), its points under it, a blank line "
                   "before the next heading"),
        Input("page", "Paper", "select", value="A4", options=list(core.PAGES)),
        Input("size", "Text size", "select", value="Normal", options=list(core.SIZES)),
        Input("out", "Save as (empty = 'Your Name - Resume.pdf' in Documents)", "savefile", filetypes=PDF),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
