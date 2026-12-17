"""PDF Text Extractor — pull text from PDFs into .txt files."""
from pathlib import Path

import core
from smallapps_win.files import split_paths
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    paths = split_paths(v["files"], "PDF files", suffixes=(".pdf",))
    out = (v["out"] or "").strip().strip('"')
    out_dir = Path(out) if out else None
    rows = core.extract(paths, out_dir, bool(v["markers"]), v.get("password") or None, bool(v.get("layout")))
    done = [r for r in rows if r[1] is not None]
    empty = sum(r[3] for r in done)
    broken = sum(len(r[6]) for r in done)
    notes = []
    if empty:
        notes.append(f"{empty} page(s) had no text. They are probably scanned images; "
                     "text can only be read from them with OCR.")
    if broken:
        notes.append(f"The text of {broken} page(s) could not be read (damaged page or unusual font); "
                     "those pages are left empty in the .txt file.")
    skipped = len(rows) - len(done)
    if skipped:
        notes.append(f"{skipped} file(s) could not be read (see the table).")
    preview = done[0][1].read_text(encoding="utf-8")[:3000] if len(done) == 1 else None
    return Result(items=[("Files", f"{len(done)} of {len(rows)}"), ("Pages", str(sum(r[2] for r in done))),
                         ("Words", f"{sum(r[4] for r in done):,}")],
                  columns=["PDF", "Text file", "Pages", "Pages without text"],
                  rows=[[s.name, str(t) if t else f"Skipped: {why}", n, e] for s, t, n, e, _, why, _ in rows],
                  text=preview, note=" ".join(notes))


SPEC = {
    "slug": "pdf-text-extractor",
    "name": "PDF Text Extractor",
    "tagline": "Pull text from PDFs",
    "button": "Extract text",
    "inputs": [
        Input("files", "PDF files", "files", filetypes=[("PDF files", "*.pdf")]),
        Input("markers", "Mark where each page starts", "check", value=True),
        Input("layout", "Keep the page layout (columns and tables)", "check", value=False),
        Input("password", "Password (only for protected PDFs)", "password"),
        Input("out", "Save .txt files into (empty = next to each PDF)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
