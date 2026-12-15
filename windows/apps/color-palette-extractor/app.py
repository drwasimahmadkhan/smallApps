"""Color Palette Extractor — extract main colours from an image."""
import core
from smallapps_win.files import split_paths
from smallapps_win.images import FILETYPES, IMAGE_EXT
from smallapps_win.spec import Input, Result, number


def compute(v: dict) -> Result:
    src = split_paths(v["file"], "image", suffixes=IMAGE_EXT)[0]
    n = int(number(v["count"], "Number of colours", integer=True, minimum=2, maximum=24))
    try:
        cols = core.palette(src, n)
    except ValueError as e:
        from smallapps_win.spec import fail

        fail(f"{src.name}: {e}")
    rows = [[h, f"rgb({r}, {g}, {b})", f"{share:.1f}%"] for h, (r, g, b), share in cols]
    return Result(columns=["Hex", "RGB", "Share"], rows=rows, text=" ".join(h for h, _, _ in cols),
                  items=[("Main colour", cols[0][0]), ("Colours found", str(len(cols)))])


SPEC = {
    "slug": "color-palette-extractor",
    "name": "Color Palette Extractor",
    "tagline": "Extract main colours from an image",
    "button": "Extract",
    "inputs": [
        Input("file", "Image", "file", filetypes=FILETYPES),
        Input("count", "Number of colours", value="6"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
