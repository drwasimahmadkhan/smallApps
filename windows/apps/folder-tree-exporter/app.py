"""Folder Tree Exporter — export a folder tree as text."""
import core
from smallapps_win.files import need_folder, output_file
from smallapps_win.spec import Input, Result, fail, human_size, number

TXT = [("Text file", "*.txt")]


def compute(v: dict) -> Result:
    folder = need_folder(v["folder"])
    depth = number(v["depth"], "Levels to show", integer=True, minimum=1, maximum=100)
    if v["style"] not in core.STYLES:
        fail("Choose a tree style.")
    root, errors = core.build(folder, bool(v["hidden"]))
    lines = core.render(root, v["style"], depth, bool(v["files"]), bool(v["sizes"]))
    text = "\n".join(lines) + "\n"
    items = [("Folders", f"{root.dirs:,}"), ("Files", f"{root.files:,}"), ("Total size", human_size(root.size)),
             ("Lines", f"{len(lines):,}")]
    note = []
    if (v.get("out") or "").strip():
        out = output_file(v["out"], folder / "folder tree.txt", ".txt")
        # UTF-8 with a BOM so Notepad on every Windows version shows the lines and Urdu names correctly
        out.write_text(text, encoding="utf-8-sig", newline="\r\n")
        items.append(("Saved as", str(out)))
    else:
        note.append("Not saved: choose 'Save as' to write a .txt file, or use Copy.")
    if errors:
        note.append(f"{errors} item(s) could not be opened and were left out.")
    if not v["hidden"]:
        note.append("Hidden files and folders are left out.")
    return Result(items=items, text=text, note=" ".join(note))


SPEC = {
    "slug": "folder-tree-exporter",
    "name": "Folder Tree Exporter",
    "tagline": "Export a folder tree as text",
    "button": "Make tree",
    "inputs": [
        Input("folder", "Folder", "folder"),
        Input("depth", "Levels to show", value="5", help="1 = only what is directly inside the folder"),
        Input("files", "Include files (not just folders)", "check", value=True),
        Input("sizes", "Show sizes (folders show their total)", "check", value=False),
        Input("hidden", "Include hidden files and folders", "check", value=False),
        Input("style", "Style", "select", value="Lines (├──)", options=list(core.STYLES)),
        Input("out", "Save as (optional .txt)", "savefile", filetypes=TXT),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
