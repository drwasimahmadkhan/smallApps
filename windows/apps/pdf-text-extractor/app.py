"""PDF Text Extractor — pull text from PDFs into .txt files."""
from pathlib import Path

import core
from smallapps_win.files import split_paths
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    paths = split_paths(v["files"], "PDF files", suffixes=(".pdf",))
    out_dir = Path(v["out"].strip()) if v["out"].strip() else None
    rows = core.extract(paths, out_dir, bool(v["markers"]))
    empty = sum(r[3] for r in rows)
    note = ""
    if empty:
        note = (f"{empty} page(s) had no text. They are probably scanned images; "
                "text can only be read from them with OCR.")
    preview = rows[0][1].read_text(encoding="utf-8")[:3000] if len(rows) == 1 else None
    return Result(items=[("Files", str(len(rows))), ("Pages", str(sum(r[2] for r in rows)))],
                  columns=["PDF", "Text file", "Pages", "Pages without text"],
                  rows=[[s.name, str(t), n, e] for s, t, n, e in rows], text=preview, note=note)


SPEC = {
    "slug": "pdf-text-extractor",
    "name": "PDF Text Extractor",
    "tagline": "Pull text from PDFs",
    "button": "Extract text",
    "inputs": [
        Input("files", "PDF files", "files", filetypes=[("PDF files", "*.pdf")]),
        Input("markers", "Mark where each page starts", "check", value=True),
        Input("out", "Save .txt files into (empty = next to each PDF)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
