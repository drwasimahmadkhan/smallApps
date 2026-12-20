"""Photo Print Layout — fit passport photos or 4×6 prints on one page at their real size."""
import core
from smallapps_win.files import unique_path
from smallapps_win.images import FILETYPES, collect, output_dir, size_text
from smallapps_win.spec import Input, Result, fail, number


def compute(v: dict) -> Result:
    size_label = v.get("size") or next(iter(core.SIZES))
    paper_label = v.get("paper") or next(iter(core.PAPERS))
    fmt = v.get("format") or core.FORMATS[0]
    if size_label not in core.SIZES:
        fail("Choose a print size.")
    if paper_label not in core.PAPERS:
        fail("Choose the paper.")
    if fmt not in core.FORMATS:
        fail("Choose PDF or JPG.")
    copies = int(number(v["copies"], "Copies of each photo", integer=True, minimum=0, maximum=500))
    margin = number(v["margin"], "Page margin (mm)", minimum=0, maximum=50)
    gap = number(v["gap"], "Gap between photos (mm)", minimum=0, maximum=30)
    dpi = int(number(v["dpi"], "Print quality (DPI)", integer=True, minimum=100, maximum=600))
    if not (v.get("files") or "").strip():
        fail("Choose one or more photos.")
    paths = collect(v["files"], "", False)
    item, paper = core.SIZES[size_label], core.PAPERS[paper_label]
    lay = core.plan(item, paper, margin, gap, dpi)
    photos, skipped, small = [], [], []
    for p in paths:
        try:
            img = core.load(p)
        except ValueError as e:
            skipped.append([p.name, f"Skipped: {e}", ""])
            continue
        prepared, too_small = core.prepare(img, item[0], item[1], item[2], lay["cell_px"])
        photos.append((p.name, prepared))  # only the print-sized copy is kept in memory
        if too_small:
            small.append(p.name)
    if not photos:
        fail("None of the chosen files could be opened as a photo.")
    out = output_dir(v["out"], paths[0], "print layout")
    pages, rows = [], []
    for k, (page, placed) in enumerate(core.pages(photos, lay, copies, dpi, bool(v.get("cut_lines"))), 1):
        names = ", ".join(sorted(set(placed), key=placed.index))
        if fmt == core.FORMATS[0]:
            pages.append(page)
            rows.append([f"page {k}", len(placed), names])
        else:
            dest = unique_path(out / f"print page {k:02d}.jpg")
            _save(page, dest, "JPEG", dpi, quality=95)
            rows.append([dest.name, len(placed), names])
    saved = ""
    if pages:
        dest = unique_path(out / "print layout.pdf")
        _save(pages[0], dest, "PDF", dpi, save_all=True, append_images=pages[1:])
        saved = f"{dest.name} ({size_text(dest.stat().st_size)})"
    note = "Print at 100% / actual size (turn off 'fit to page'). Cut along the grey lines."
    if small:
        note += f" These photos have fewer pixels than {dpi} DPI needs and may print soft: {', '.join(small)}."
    w, h = lay["cell"]
    return Result(items=[("Photos per page", f'{lay["per_page"]} ({lay["cols"]} × {lay["rows"]}'
                          + (", turned sideways)" if lay["turned"] else ")")),
                         ("Pages", str(len(rows))), ("Each print", f"{w:g} × {h:g} mm"),
                         ("Saved in", f"{out}" + (f" as {saved}" if saved else ""))],
                  columns=["Page", "Photos", "Which"], rows=rows + skipped, note=note)


def _save(img, dest, fmt, dpi, **kw):
    tmp = dest.with_name(dest.name + ".part")
    try:
        img.save(tmp, fmt, resolution=dpi, dpi=(dpi, dpi), **kw)
        tmp.replace(dest)
    except OSError as e:
        tmp.unlink(missing_ok=True)
        fail(f"Cannot write {dest}: {e.strerror or e}. Choose another folder.")


SPEC = {
    "slug": "photo-print-layout",
    "name": "Photo Print Layout",
    "tagline": "Fit passport and 4x6 prints on a page",
    "button": "Make page",
    "inputs": [
        Input("files", "Photos", "files", filetypes=FILETYPES),
        Input("size", "Print size", "select", value=next(iter(core.SIZES)), options=list(core.SIZES)),
        Input("paper", "Paper", "select", value=next(iter(core.PAPERS)), options=list(core.PAPERS)),
        Input("copies", "Copies of each photo (0 = fill a page)", value="0"),
        Input("margin", "Page margin (mm)", value="5", help="Most home printers need about 3 to 5 mm"),
        Input("gap", "Gap between photos (mm)", value="2"),
        Input("dpi", "Print quality (DPI)", value="300"),
        Input("cut_lines", "Draw thin grey cut lines", "check", value=True),
        Input("format", "Save as", "select", value=core.FORMATS[0], options=core.FORMATS),
        Input("out", "Save into folder (empty = a new 'print layout' folder next to the photos)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
