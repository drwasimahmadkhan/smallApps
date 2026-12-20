"""MP3 Tag Editor — set title, artist, album, year and track numbers of many MP3s at once (ID3 tags only)."""
import core
from smallapps_win.spec import Input, Result

MP3 = [("MP3 files", "*.mp3"), ("All files", "*.*")]


def compute(v: dict) -> Result:
    rows, c = core.run(v)
    write = c["write"]
    items = [("Files changed" if write else "Files that will change", str(c["changed"])),
             ("Already as asked", str(c["same"])), ("Could not be changed", str(c["failed"])),
             ("Files checked", str(c["files"]))]
    if write and c["out"]:
        items.append(("Copies saved in", c["out"]))
    note = [] if write else ["Nothing was written. Choose \"Write the tags\" to change the files."]
    if c["links"]:
        note.append(f"{c['links']} linked folder(s) or file(s) were not followed.")
    note += c["notes"][:20]
    note.append("Only the tags change: the sound is copied byte for byte.")
    return Result(items=items, columns=["File", "Title", "Artist", "Album", "Year", "Track", "Result"], rows=rows,
                  note=" ".join(note))


def confirm(v: dict):
    if v.get("action") != core.WRITE:
        return None
    if str(v.get("out") or "").strip():
        return "Save tagged copies of the MP3s in the chosen folder? The original files are not touched."
    return ("Change the tags inside the chosen MP3 files? The files themselves are changed (the sound is not). "
            "To keep the originals as they are, choose a folder for copies instead.")


SPEC = {
    "slug": "mp3-tag-editor",
    "name": "MP3 Tag Editor",
    "tagline": "Edit title, artist and album in bulk",
    "button": "Go",
    "inputs": [
        Input("files", "MP3 files (separated by ;)", "files", filetypes=MP3),
        Input("folder", "Or a folder of MP3s", "folder"),
        Input("subfolders", "Include subfolders", "check", value=False),
        Input("order", "Order (for track numbers)", "select", value="As listed", options=["As listed", "By file name"],
              help="By file name puts 2 before 10"),
        Input("title", "Title", help="Empty keeps each file's title. {name} = the file name without its leading "
                                     "number ('03 - Tere Bina.mp3' gives Tere Bina), {n} = its place in the list"),
        Input("artist", "Artist", help="Empty keeps each file's artist"),
        Input("album", "Album", help="Empty keeps each file's album"),
        Input("year", "Year", help="Four digits, e.g. 2024. Empty keeps each file's year"),
        Input("track", "Track numbers", "select", value=core.KEEP, options=core.TRACK_MODES),
        Input("action", "What to do", "select", value=core.PREVIEW, options=[core.PREVIEW, core.WRITE]),
        Input("out", "Save changed copies in this folder (empty = change the files themselves)", "folder"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
