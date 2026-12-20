"""Batch Watermark — add a text or logo watermark to many photos at once."""
import core
from smallapps_win.files import split_paths, unique_path
from smallapps_win.images import FILETYPES, collect, output_dir, save_image, size_text
from smallapps_win.spec import Input, InputError, Result, fail, number


def options(v: dict) -> dict:
    kind = v.get("kind") or core.KINDS[0]
    if kind not in core.KINDS:
        fail("Choose a text or logo watermark.")
    position = v.get("position") or core.POSITIONS[0]
    if position not in core.POSITIONS:
        fail("Choose where to put the watermark.")
    colour = v.get("colour") or next(iter(core.COLOURS))
    if colour not in core.COLOURS:
        fail("Choose a text colour.")
    opts = dict(kind=kind, position=position, colour=colour,
                size_pct=number(v["size"], "Watermark width (% of photo width)", minimum=1, maximum=100),
                opacity=int(number(v["opacity"], "Opacity (%)", integer=True, minimum=1, maximum=100)),
                margin_pct=number(v["margin"], "Margin (% of photo width)", minimum=0, maximum=25))
    if kind == core.KINDS[0]:
        text = " ".join((v.get("text") or "").split())
        if not text:
            fail("Type the watermark text, for example © Ali Photography 2026.")
        if len(text) > core.MAX_TEXT:
            fail(f"The watermark text is too long ({core.MAX_TEXT} characters at most).")
        opts["text"] = text
    else:
        logo = split_paths(v.get("logo") or "", "logo image", suffixes=(".png", ".jpg", ".jpeg", ".webp", ".bmp",
                                                                        ".gif", ".tif", ".tiff"))[0]
        opts["logo"] = core.load_logo(logo)
    return opts


def compute(v: dict) -> Result:
    opts = options(v)
    paths = collect(v["files"], v["folder"], bool(v["recursive"]))
    out = output_dir(v["out"], paths[0], "watermarked")
    rows, ok = [], 0
    for p in paths:
        try:
            img, exif = core.stamp(p, **opts)
            dest = save_image(img, unique_path(out / (p.stem + p.suffix.lower())), 92, exif)
        except (ValueError, InputError) as e:  # a failed save (InputError) skips this photo, not the batch
            rows.append([p.name, f"Skipped: {e}", "", ""])
            continue
        ok += 1
        rows.append([p.name, dest.name, f"{img.width}×{img.height}", size_text(dest.stat().st_size)])
    what = f'"{opts["text"]}"' if opts["kind"] == core.KINDS[0] else "logo"
    return Result(items=[("Photos watermarked", f"{ok} of {len(paths)}"), ("Watermark", what),
                         ("Placed", f'{opts["position"]}, {opts["opacity"]}% opacity'), ("Folder", str(out))],
                  columns=["Photo", "Saved as", "Size", "File size"], rows=rows,
                  note="Your originals are unchanged. For a logo, a PNG with a transparent background looks best. "
                       "Urdu text may show with unjoined letters on some PCs; use a logo image for Urdu.")


SPEC = {
    "slug": "batch-watermark",
    "name": "Batch Watermark",
    "tagline": "Add text or logo watermarks to many photos",
    "button": "Add watermark",
    "inputs": [
        Input("files", "Photos (pick files, or a folder below)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of photos", "folder"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("kind", "Watermark", "select", value=core.KINDS[0], options=core.KINDS),
        Input("text", "Text", value="© My Shop", help="Used for a text watermark"),
        Input("logo", "Logo image", "file", filetypes=FILETYPES, help="Used for a logo watermark"),
        Input("position", "Position", "select", value=core.POSITIONS[0], options=core.POSITIONS),
        Input("size", "Watermark width (% of photo width)", value="25"),
        Input("opacity", "Opacity (%)", value="60", help="100 = solid, lower lets the photo show through"),
        Input("margin", "Margin from the edge (% of photo width)", value="3"),
        Input("colour", "Text colour", "select", value=next(iter(core.COLOURS)), options=list(core.COLOURS)),
        Input("out", "Save into folder (empty = a new 'watermarked' folder next to the photos)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
