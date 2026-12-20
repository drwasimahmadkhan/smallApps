"""Passport Photo Maker — crop photos to exact passport and visa photo sizes."""
import core
from smallapps_win.files import unique_path
from smallapps_win.images import FILETYPES, collect, output_dir, size_text
from smallapps_win.spec import Input, Result, fail, number


def compute(v: dict) -> Result:
    label = v.get("size") or next(iter(core.SIZES))
    if label not in core.SIZES:
        fail("Choose a photo size.")
    w, h, rule = core.SIZES[label]
    dpi = int(number(v["dpi"], "DPI", integer=True, minimum=150, maximum=600))
    zoom = number(v["zoom"], "Zoom (%)", minimum=100, maximum=400)
    vpos = number(v["vpos"], "Up/down position", minimum=0, maximum=100)
    max_kb = int(number(v["max_kb"] or "0", "Keep each file under (KB)", integer=True, minimum=0, maximum=10000))
    if 0 < max_kb < 10:
        fail("A file size limit under 10 KB is too small for a usable photo (or use 0 for no limit).")
    paths = collect(v["files"], v["folder"], False)
    out = output_dir(v["out"], paths[0], "passport photos")
    rows, ok, over = [], 0, 0
    target = f"{core.px(w, dpi)}×{core.px(h, dpi)}"
    for p in paths:
        try:
            photo, enlarged = core.make(core.load(p), (w, h), dpi, zoom, vpos)
        except ValueError as e:
            rows.append([p.name, f"Skipped: {e}", "", "", ""])
            continue
        data, q = core.jpeg_bytes(photo, dpi, max_kb)
        dest = unique_path(out / f"{p.stem} passport.jpg")
        tmp = dest.with_name(dest.name + ".part")
        try:
            tmp.write_bytes(data)
            tmp.replace(dest)
        except OSError as e:
            tmp.unlink(missing_ok=True)
            rows.append([p.name, f"Could not save: {e.strerror or e}", "", "", ""])
            continue
        ok += 1
        notes = []
        if enlarged:
            notes.append("photo has too few pixels; enlarged and may look soft")
        if max_kb and len(data) > max_kb * 1024:
            over += 1
            notes.append(f"still over {max_kb} KB at the lowest quality")
        rows.append([p.name, dest.name, size_text(len(data)), f"{q}", "; ".join(notes) or "—"])
    return Result(items=[("Photos made", f"{ok} of {len(paths)}"), ("Size", f"{w:g}×{h:g} mm = {target} px at {dpi} DPI"),
                         ("Check the head size", rule), ("Folder", str(out))],
                  columns=["Photo", "Saved as", "File size", "JPG quality", "Note"], rows=rows,
                  note="Your originals are unchanged. There is no automatic face detection: if the head is too "
                       "small, raise the zoom; if it is cut off, lower the up/down position. Rules differ by "
                       "country and change; check the official requirements before you apply."
                       + (f" {over} photo(s) could not be made small enough." if over else ""))


SPEC = {
    "slug": "passport-photo-maker",
    "name": "Passport Photo Maker",
    "tagline": "Crop photos to passport sizes",
    "button": "Make photos",
    "inputs": [
        Input("files", "Photos (pick files, or a folder below)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of photos", "folder"),
        Input("size", "Photo size", "select", value=next(iter(core.SIZES)), options=list(core.SIZES)),
        Input("zoom", "Zoom (%)", value="100", help="100 = keep as much as fits; 150 = closer, the head looks bigger"),
        Input("vpos", "Up/down position (0 = top, 50 = middle, 100 = bottom)", value="30",
              help="Which part is kept when the photo is taller than the passport shape"),
        Input("dpi", "DPI", value="300", help="300 for printing; 600 for some online forms"),
        Input("max_kb", "Keep each file under (KB, 0 = no limit)", value="0",
              help="Online forms often have a limit, for example 240 KB for a US visa photo"),
        Input("out", "Save into folder (empty = a new 'passport photos' folder next to the photos)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
