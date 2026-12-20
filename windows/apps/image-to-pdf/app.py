"""Image to PDF — combine images into one PDF."""
import core
from smallapps_win.files import output_file
from smallapps_win.images import FILETYPES, collect
from smallapps_win.spec import Input, Result, fail, number


def compute(v: dict) -> Result:
    if v["page"] not in core.PAGES:
        fail("Choose a page size.")
    if v["orientation"] not in core.ORIENTATIONS:
        fail("Choose the orientation: Auto, Portrait or Landscape.")
    dpi = core.QUALITY.get(v.get("quality") or next(iter(core.QUALITY)))
    if dpi is None:
        fail("Choose a quality.")
    margin = number(v["margin"] or "0", "Margin (mm)", minimum=0, maximum=50)
    paths = collect(v["files"], v["folder"], False)
    if v["order"] == "By file name":
        paths = sorted(paths, key=core.natural_key)
    out = output_file(v["out"], paths[0].with_name(f"{paths[0].stem} and more.pdf" if len(paths) > 1
                                                    else f"{paths[0].stem}.pdf"), ".pdf")
    n, skipped = core.build(paths, out, v["page"], margin, v["orientation"], dpi)
    from smallapps_win.images import size_text
    return Result(items=[("Pages", str(n)), ("Saved as", str(out)), ("File size", size_text(out.stat().st_size)),
                         ("Skipped", str(len(skipped)))],
                  rows=[[s] for s in skipped], columns=["Skipped"] if skipped else [])


SPEC = {
    "slug": "image-to-pdf",
    "name": "Image to PDF",
    "tagline": "Combine images into one PDF",
    "button": "Make PDF",
    "inputs": [
        Input("files", "Images (in page order)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of images", "folder"),
        Input("order", "Page order", "select", value="As listed", options=["As listed", "By file name"],
              help="By file name puts page2 before page10"),
        Input("page", "Page size", "select", value="A4", options=list(core.PAGES),
              help="Same as each image: a scan keeps its own size (its saved dpi); otherwise the Quality dpi"),
        Input("orientation", "Orientation", "select", value="Auto", options=core.ORIENTATIONS),
        Input("margin", "Margin (mm)", value="10"),
        Input("quality", "Quality", "select", value=next(iter(core.QUALITY)), options=list(core.QUALITY)),
        Input("out", "Save as (empty = next to the first image)", "savefile", filetypes=[("PDF files", "*.pdf")]),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
