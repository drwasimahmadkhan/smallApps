"""Mind Map Maker — type an indented outline, get a mind map as PNG, SVG, FreeMind .mm and a text outline."""
from pathlib import Path

import core
from smallapps_win.images import size_text
from smallapps_win.spec import Input, Result, fail

OPEN_TYPES = [("Outlines and mind maps", "*.txt *.md *.mm"), ("All files", "*.*")]
SAVE_TYPES = [("Mind map picture", "*.png"), ("All files", "*.*")]
EXAMPLE = """Shop opening plan
Stock
  Grocery
  Cold drinks
Money
  Bank loan
  Savings
Shop
  Rent in Gulberg
  Shelves and counter
People
  Two helpers"""


def compute(v: dict) -> Result:
    outline = v.get("outline", "")
    if str(v.get("file") or "").strip() and outline.strip() == EXAMPLE:
        outline = ""                     # the example was left in the box: open the chosen file
    root = core.load(outline, v.get("file", ""))
    kinds = [k for k in ("png", "svg", "mm", "txt") if v.get(k)]
    if not kinds:
        fail("Tick at least one kind of file to save.")
    fonts = core.Fonts()
    w, h = core.lay_out(root, fonts)
    o = str(v.get("out") or "").strip().strip('"')
    if o:
        base = Path(o)
        if base.suffix.lower() in (".png", ".svg", ".mm", ".txt"):
            base = base.with_suffix("")
    else:
        f = str(v.get("file") or "").strip().strip('"')
        folder = Path(f).parent if f else (Path.home() / "Documents")
        if not folder.is_dir():
            folder = Path.home()
        safe = "".join("-" if c in '<>:"/\\|?*' else c for c in root.text).strip(" .")[:60] or "Mind map"
        base = folder / safe
    if not base.parent.is_dir():
        fail(f"Folder not found: {base.parent}")
    saved = []
    for k in kinds:
        if k == "png":
            import io
            buf = io.BytesIO()
            core.png(root, w, h, fonts).save(buf, "PNG", optimize=True)
            data = buf.getvalue()
        elif k == "svg":
            data = core.svg(root, w, h).encode("utf-8")
        elif k == "mm":
            data = core.freemind(root).encode("utf-8")
        else:
            data = core.outline_text(root).encode("utf-8-sig")
        p = core.write_new(base.with_name(base.name + "." + k), data)
        saved.append([p.name, {"png": "Picture", "svg": "Drawing for any browser", "mm": "FreeMind / XMind",
                               "txt": "Outline to edit and open again"}[k], size_text(p.stat().st_size)])
    nodes = list(root.walk())
    right, left = core.split_sides(root)
    note = "Open the .txt (or .mm) file in this app again to change the map."
    if any(not c.isascii() for n in nodes for c in n.text):
        note += (" Urdu and other joined scripts show correctly in the SVG; in the PNG their letters may not "
                 "join, because the picture is drawn without a text-shaping engine.")
    return Result(items=[("Ideas", str(len(nodes))), ("Main branches", f"{len(root.children)} "
                                                                      f"({len(right)} right, {len(left)} left)"),
                         ("Deepest level", str(max(n.depth for n in nodes))), ("Saved in", str(base.parent))],
                  columns=["File", "What it is", "Size"], rows=saved, note=note)


SPEC = {
    "slug": "mind-map-maker",
    "name": "Mind Map Maker",
    "tagline": "Simple mind maps saved as files",
    "button": "Make mind map",
    "inputs": [
        Input("outline", "Outline", "multiline", value=EXAMPLE,
              help="First line: the central idea. Then one idea per line; indent a line (spaces or Tab) to put "
                   "it under the line above"),
        Input("file", "Or open an outline file (.txt, .md or FreeMind .mm)", "file", filetypes=OPEN_TYPES,
              help="Empty the outline box to use a file"),
        Input("png", "Save a picture (PNG)", "check", value=True),
        Input("svg", "Save a drawing for any browser (SVG)", "check", value=True),
        Input("mm", "Save a FreeMind file (.mm)", "check", value=False),
        Input("txt", "Save the outline (.txt) to edit later", "check", value=True),
        Input("out", "Save as (empty = named after the central idea, in Documents)", "savefile",
              filetypes=SAVE_TYPES),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
