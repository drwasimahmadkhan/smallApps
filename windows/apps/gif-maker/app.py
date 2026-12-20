"""GIF Maker — make an animated GIF from image frames."""
from pathlib import Path

import core
from smallapps_win.files import output_file
from smallapps_win.images import FILETYPES, collect, size_text
from smallapps_win.spec import Input, Result, fail, number


def compute(v: dict) -> Result:
    order = v.get("order") or core.ORDERS[0]
    if order not in core.ORDERS:
        fail("Choose the frame order.")
    delay = number(v["delay"], "Delay between frames (ms)", minimum=20, maximum=60000)
    delay = int(round(delay / 10) * 10)
    plays = int(number(v["plays"], "Play how many times", integer=True, minimum=0, maximum=100))
    width = int(number(v["width"] or "0", "Width", integer=True, minimum=0, maximum=core.MAX_WIDTH))
    if 0 < width < 16:
        fail("Width must be at least 16 px (or 0 to keep the first frame's size).")
    paths = collect(v["files"], v["folder"], False)
    if order == core.ORDERS[0] or not (v.get("files") or "").strip():
        paths = sorted(paths, key=core.natural_key)
    if len(paths) < 2:
        fail("Choose at least 2 images to make an animation.")
    dest = output_file(v["out"], paths[0].parent / "animation.gif", ".gif")
    size, count, skipped = core.make_gif(paths, dest, delay, plays, width, bool(v["bounce"]))
    seconds = count * delay / 1000
    stored = core.stored_frames(dest)
    rows = [[p.name, "used"] for p in paths if p.name not in {n for n, _ in skipped}]
    rows += [[n, f"Skipped: {why}"] for n, why in skipped]
    return Result(items=[("Saved as", str(dest)), ("Frames", str(count) if stored == count else f"{count} ({stored} after joining repeated frames)"),
                         ("Size", f"{size[0]}×{size[1]}, {size_text(dest.stat().st_size)}"),
                         ("One play lasts", f"{seconds:g} s ({1000 / delay:.3g} frames per second)"),
                         ("Plays", "forever" if plays == 0 else str(plays))],
                  columns=["Image", "Status"], rows=rows,
                  note="Delays are rounded to 10 ms, the step GIF files use. GIFs hold 256 colours per frame, "
                       "so photos look slightly grainy.")


SPEC = {
    "slug": "gif-maker",
    "name": "GIF Maker",
    "tagline": "Make GIFs from image frames",
    "button": "Make GIF",
    "inputs": [
        Input("files", "Frame images (pick files, or a folder below)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of frames", "folder"),
        Input("order", "Frame order", "select", value=core.ORDERS[0], options=core.ORDERS),
        Input("delay", "Delay between frames (ms)", value="200", help="100 = 10 frames per second; at least 20"),
        Input("plays", "Play how many times (0 = forever)", value="0"),
        Input("width", "Width (px, 0 = size of the first frame)", value="480",
              help="The first frame sets the size: a wider one is scaled down, never enlarged"),
        Input("bounce", "Play forwards then backwards", "check", value=False),
        Input("out", "Save as (empty = animation.gif next to the frames)", "savefile",
              filetypes=[("GIF images", "*.gif")]),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
