"""Scanned Page Cleaner — straighten crooked scans, whiten the paper and remove specks (images or scanned PDFs)."""
import os
from pathlib import Path

import core
from smallapps_win.files import WalkStats, split_paths, unique_path, walk_files
from smallapps_win.images import IMAGE_EXT, open_image, output_dir, save_image
from smallapps_win.spec import Input, InputError, Result, fail

TYPES = [("Scans", " ".join("*" + e for e in IMAGE_EXT + (".pdf",))), ("All files", "*.*")]


def sources(v: dict, st: WalkStats) -> list[Path]:
    ok = IMAGE_EXT + (".pdf",)
    out: list[Path] = []
    if (v.get("files") or "").strip():
        out += split_paths(v["files"], "scans", suffixes=ok)
    f = (v.get("folder") or "").strip().strip('"')
    if f:
        d = Path(f)
        if not d.is_dir():
            fail(f"Folder not found: {d}")
        out += sorted((p for p in walk_files(d, bool(v.get("subfolders")), skip_names=[core.OUT_NAME], stats=st)
                       if p.suffix.lower() in ok), key=lambda p: str(p).lower())
    if not (v.get("files") or "").strip() and not f:
        fail("Choose scanned pages (pictures or PDFs) or a folder of them.")
    seen, uniq = set(), []
    for p in out:
        k = os.path.normcase(os.path.abspath(p))
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    if not uniq:
        fail("No scans found there (JPG, PNG, TIFF, BMP, WebP, GIF or PDF).")
    return uniq


def compute(v: dict) -> Result:
    opt = core.options(v)
    st = WalkStats()
    paths = sources(v, st)
    out = output_dir(v.get("out", ""), paths[0], core.OUT_NAME)
    rows, pdf_pages, done = [], [], 0
    for p in paths:
        try:
            pages = core.pdf_pages(p) if p.suffix.lower() == ".pdf" else [(p.name, open_image(p))]
        except (ValueError, InputError) as e:  # a locked or broken PDF skips that file, not the batch
            rows.append([p.name, "", "", "", f"Skipped: {e}"])
            continue
        for n, (label, img) in enumerate(pages, 1):
            if isinstance(img, str):
                rows.append([label, "", "", "", f"Skipped: {img}"])
                continue
            try:
                res, angle, ink = core.clean(img, opt["mode"], opt["straighten"], opt["max_angle"], opt["speck"])
                if opt["output"] == core.PDF_OUT:
                    pdf_pages.append(core.page_pdf(res))
                    saved = f"page {len(pdf_pages)} of the PDF"
                else:
                    stem = p.stem if len(pages) == 1 else f"{p.stem} page {n}"
                    saved = save_image(res, unique_path(out / (stem + ".png"))).name
                done += 1
                rows.append([label, saved, f"{angle:+.2f}°" if angle else "level", f"{ink * 100:.1f}%", "OK"])
            except (ValueError, InputError) as e:  # a failed save (InputError) skips this page, not the batch
                rows.append([label, "", "", "", f"Skipped: {e}"])
    items = [("Pages cleaned", str(done)), ("Pages skipped", str(len(rows) - done))]
    if pdf_pages:
        pdf = core.save_pdf(pdf_pages, out / (paths[0].stem + " cleaned.pdf"))
        items.append(("Saved as", str(pdf)))
    else:
        items.append(("Saved in", str(out)))
    note = ("Tilt is the turn that was undone (+ anticlockwise). Ink is the share of the page that is text after "
            "cleaning. Pages that are upside down or sideways are not turned. Originals are never changed.")
    if st.links:
        note += f" {st.links} linked folder(s) or file(s) were not followed."
    return Result(items=items, columns=["Page", "Saved as", "Tilt fixed", "Ink", "Result"], rows=rows, note=note)


SPEC = {
    "slug": "scanned-page-cleaner",
    "name": "Scanned Page Cleaner",
    "tagline": "Straighten and clean scanned pages",
    "button": "Clean pages",
    "inputs": [
        Input("files", "Scanned pages: pictures or scanned PDFs (separated by ;)", "files", filetypes=TYPES),
        Input("folder", "Or a folder of scans", "folder"),
        Input("subfolders", "Include subfolders", "check", value=False),
        Input("mode", "Result", "select", value=core.BW, options=core.MODES,
              help="Black and white makes the smallest, crispest files for printing and sharing"),
        Input("straighten", "Straighten crooked pages", "check", value=True),
        Input("max_angle", "Largest tilt to fix (degrees)", "number", value=10),
        Input("speck", "Remove dark specks up to (pixels)", "number", value=8,
              help="0 keeps every dot. At 300 dpi a full stop is about 15-30 pixels, so stay below that"),
        Input("output", "Save as", "select", value=core.PNG_OUT, options=core.OUTPUTS),
        Input("out", "Save in folder (empty = a 'Cleaned' folder next to the first scan)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
