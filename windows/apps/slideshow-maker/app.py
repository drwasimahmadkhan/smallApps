"""Slideshow Maker — a video slideshow (MP4 or AVI, no sound) from photos, with fades and a gentle zoom."""
import core
from smallapps_win.files import WalkStats, output_file
from smallapps_win.images import FILETYPES, collect, open_image
from smallapps_win.spec import Input, Result, fail

VIDEO = [("Video", "*.mp4 *.avi")]


def compute(v: dict) -> Result:
    st = WalkStats()
    paths = collect(v.get("files", ""), v.get("folder", ""), bool(v.get("subfolders")), stats=st)
    if len(paths) > core.MAX_PHOTOS:
        fail(f"That is {len(paths):,} photos. Use at most {core.MAX_PHOTOS:,} in one slideshow.")
    order = v.get("order") or "As listed"
    if order not in core.ORDERS:
        fail("Choose the order of the photos.")
    if order == "By file name":
        import re
        paths = sorted(paths, key=lambda p: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", p.name.lower())])
    elif order.startswith("By date"):
        paths = sorted(paths, key=core.taken)
    fmt = v.get("format") or "MP4"
    if fmt not in core.FORMATS:
        fail("Choose MP4 or AVI.")
    images, skipped = [], []
    for p in paths:
        try:
            img = open_image(p)
            img.thumbnail((4000, 4000))    # plenty for 1080p; keeps memory low for 50-megapixel photos
            images.append((p, img))
        except ValueError as e:
            skipped.append([p.name, f"Skipped: {e}"])
    if not images:
        fail("None of the photos could be read.")
    pl = core.plan(v, len(images))
    ext = core.FORMATS[fmt][0]
    out = output_file(v.get("out", ""), images[0][0].with_name("Slideshow" + ext), ext)
    dest, n = core.write_video([img for _, img in images], pl, out, fmt)
    rows = [[i, p.name, "Shown"] for i, (p, _) in enumerate(images, 1)] + [["-", *s] for s in skipped]
    note = "The video has no sound (the video library used cannot add music)."
    if st.links:
        note += f" {st.links} linked folder(s) or file(s) were not followed."
    secs = n / pl.fps
    return Result(items=[("Video length", f"{int(secs // 60)}:{secs % 60:04.1f}"), ("Photos", str(len(images))),
                         ("Frames", f"{n:,} at {pl.fps} per second"), ("Saved as", str(dest))],
                  columns=["#", "Photo", "Result"], rows=rows, note=note)


SPEC = {
    "slug": "slideshow-maker",
    "name": "Slideshow Maker",
    "tagline": "Make a video slideshow from photos",
    "button": "Make video",
    "inputs": [
        Input("files", "Photos (separated by ;)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of photos", "folder"),
        Input("subfolders", "Include subfolders", "check", value=False),
        Input("order", "Order", "select", value="As listed", options=core.ORDERS),
        Input("seconds", "Seconds per photo", "number", value=4),
        Input("fade", "Fade between photos (seconds, 0 = cut)", "number", value=1),
        Input("zoom", "Gentle zoom on each photo", "check", value=True),
        Input("size", "Video size", "select", value=list(core.SIZES)[0], options=list(core.SIZES)),
        Input("fit", "Photos that do not match the frame", "select", value=core.FIT, options=core.FITS),
        Input("fps", "Frames per second", "number", value=25),
        Input("format", "Format", "select", value="MP4", options=list(core.FORMATS),
              help="MP4 (MPEG-4 Part 2) plays in Windows Media Player, VLC and most phones; some sharing apps convert it. "
                   "AVI (Motion-JPEG) makes larger files"),
        Input("out", "Save as (empty = Slideshow.mp4 next to the first photo)", "savefile", filetypes=VIDEO),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
