"""Path Copier — copy full paths of selected files."""
import core
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    if v["format"] not in core.FORMATS:
        fail("Choose a path format.")
    paths, root = core.collect(v["files"], v["folder"], v["pattern"], bool(v["recursive"]))
    paths = core.order(paths, v["sort"])
    text = core.build(paths, v["format"], v["separator"], root)
    copied = core.to_clipboard(text) if v["clipboard"] else False
    clip = ("Yes" if copied else "No: select the list below and press Ctrl+C" if v["clipboard"]
            else "No (not asked)")
    longest = max(len(core.render(p, core.FORMATS[0], None)) for p in paths)
    items = [("Paths", f"{len(paths):,}"), ("On the clipboard", clip), ("Characters", f"{len(text):,}"),
             ("Longest full path", f"{longest} characters" + (" (over the old 260 limit)" if longest >= 260 else ""))]
    return Result(items=items, text=text,
                  note="Paste into an e-mail, a document, a command prompt or Excel. Nothing on disk was changed.")


SPEC = {
    "slug": "path-copier",
    "name": "Path Copier",
    "tagline": "Copy full paths of selected files",
    "button": "Copy paths",
    "inputs": [
        Input("files", "Selected files", "files", help="Pick one or more files (hold Ctrl to pick several)"),
        Input("folder", "Or every file in a folder", "folder"),
        Input("pattern", "Only files matching (folder)", value="*", help="Example: *.pdf; *.docx"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("format", "Format", "select", value=core.FORMATS[0], options=core.FORMATS),
        Input("separator", "Put paths", "select", value="One per line", options=list(core.SEPARATORS)),
        Input("sort", "Order", "select", value=core.SORTS[0], options=core.SORTS),
        Input("clipboard", "Put the list on the clipboard", "check", value=True),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
