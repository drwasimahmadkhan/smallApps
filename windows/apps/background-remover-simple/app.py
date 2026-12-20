"""Background Remover (simple) — take a plain background out of photos (colour keying, not AI)."""
import core
from smallapps_win.files import WalkStats, unique_path
from smallapps_win.images import FILETYPES, collect, open_image, output_dir, save_image, size_text
from smallapps_win.spec import Input, InputError, Result, fail


def compute(v: dict) -> Result:
    opt = core.options(v)
    fmt = v.get("format") or "PNG"
    if fmt not in ("PNG", "JPG"):
        fail("Choose PNG or JPG.")
    if fmt == "JPG" and opt["colour"] is None:
        fail("JPG cannot be transparent. Choose PNG, or pick a colour to put in place of the background.")
    st = WalkStats()
    chosen_out = str(v.get("out") or "").strip().strip('"')
    paths = collect(v.get("files", ""), v.get("folder", ""), bool(v.get("subfolders")), skip=[chosen_out],
                    skip_names=[core.OUT_NAME], stats=st)  # earlier results are not processed again
    out = output_dir(v.get("out", ""), paths[0], core.OUT_NAME)
    rows, ok, warned = [], 0, 0
    for p in paths:
        try:
            img = open_image(p)
            res, bg, share, warn = core.remove(img, opt["tolerance"], opt["edges_only"], opt["feather"], opt["colour"])
            dest = save_image(res, unique_path(out / (p.stem + (".png" if fmt == "PNG" else ".jpg"))), quality=92)
            ok += 1
            warned += bool(warn)
            rows.append([p.name, dest.name, "#%02X%02X%02X" % bg, f"{share * 100:.1f}%",
                         size_text(dest.stat().st_size), warn or "OK"])
        except (ValueError, InputError) as e:  # InputError: this picture could not be saved; go on with the rest
            rows.append([p.name, "", "", "", "", f"Skipped: {e}"])
    note = ("Works on plain, even backgrounds (a wall, a sheet, a table top). It is colour keying, not AI, so it "
            "cannot cut a person out of a busy scene. Originals are never changed.")
    if st.links:
        note += f" {st.links} linked folder(s) or file(s) were not followed."
    return Result(items=[("Pictures done", f"{ok} of {len(paths)}"), ("Need a look", str(warned)),
                         ("Saved in", str(out))],
                  columns=["Picture", "Saved as", "Background colour", "Removed", "Size", "Check"], rows=rows,
                  note=note)


SPEC = {
    "slug": "background-remover-simple",
    "name": "Background Remover (simple)",
    "tagline": "Remove plain backgrounds",
    "button": "Remove background",
    "inputs": [
        Input("files", "Pictures (separated by ;)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of pictures", "folder"),
        Input("subfolders", "Include subfolders", "check", value=False),
        Input("tolerance", "Tolerance (0-100)", "number", value=25,
              help="How far a colour may be from the background and still be removed. Raise it for shadows "
                   "or uneven light, lower it if parts of the subject disappear"),
        Input("edges_only", "Only remove background that touches the edges", "check", value=True,
              help="Keeps background-coloured areas inside the subject (a white shirt on a white wall)"),
        Input("feather", "Soften edge (pixels, 0-10)", "number", value=1),
        Input("fill", "Put in place of the background", "select", value=core.TRANSPARENT, options=core.REPLACE),
        Input("colour", "Custom colour (hex)", value="#FFFFFF"),
        Input("format", "Save as", "select", value="PNG", options=["PNG", "JPG"]),
        Input("out", "Save in folder (empty = a 'No background' folder next to the first picture)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
