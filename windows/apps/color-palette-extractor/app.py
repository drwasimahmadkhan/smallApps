"""Color Palette Extractor — extract main colours from an image."""
import core
from smallapps_win.files import split_paths
from smallapps_win.images import FILETYPES, IMAGE_EXT
from smallapps_win.spec import Input, Result, fail, number


def compute(v: dict) -> Result:
    n = int(number(v["count"], "Number of colours", integer=True, minimum=2, maximum=24))
    src = split_paths(v["file"], "image", suffixes=IMAGE_EXT)[0]
    try:
        cols = core.palette(src, n, bool(v.get("ignore_bw", False)))
    except ValueError as e:
        fail(f"{src.name}: {e}")
    rows = [[h, f"rgb({r}, {g}, {b})", f"{share:.1f}%", core.text_on((r, g, b))] for h, (r, g, b), share in cols]
    css = "\n".join(f"--color-{i}: {h};" for i, (h, _, _) in enumerate(cols, 1))
    return Result(columns=["Hex", "RGB", "Share", "Text on it"], rows=rows,
                  text=" ".join(h for h, _, _ in cols) + "\n\nCSS:\n" + css,
                  items=[("Main colour", cols[0][0]), ("Colours found", str(len(cols))),
                         ("Image", src.name)])


SPEC = {
    "slug": "color-palette-extractor",
    "name": "Color Palette Extractor",
    "tagline": "Extract main colours from an image",
    "button": "Extract",
    "inputs": [
        Input("file", "Image", "file", filetypes=FILETYPES),
        Input("count", "Number of colours", value="6", help="2 to 24"),
        Input("ignore_bw", "Ignore plain white and black (backgrounds)", "check", value=False),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
