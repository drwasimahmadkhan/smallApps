"""Photo Rotator by EXIF — fix sideways photos in bulk."""
import core
from smallapps_win.images import FILETYPES, collect, output_dir
from pathlib import Path

from smallapps_win.spec import Input, InputError, Result, fail, number


def compute(v: dict) -> Result:
    q = int(number(v["quality"], "JPG quality", integer=True, minimum=50, maximum=100))
    chosen = (v["out"] or "").strip().strip('"')
    if chosen and Path(chosen).exists() and not Path(chosen).is_dir():
        fail(f"The save folder is a file, not a folder: {chosen}")
    # Copies saved by earlier runs ("upright", "upright (2)"... or the chosen save folder) are left out,
    # so a re-run with subfolders does not list them again.
    paths = collect(v["files"], v["folder"], bool(v["recursive"]), skip=[chosen] if chosen else [],
                    skip_names=["upright"])
    folder = (v["folder"] or "").strip().strip('"')
    rows, fixed, upright, skipped, unsaved, out = [], 0, 0, 0, 0, None
    for p in paths:
        name = core.shown_name(p, Path(folder)) if folder else p.name
        try:
            o = core.orientation(p)
            if o == 1:
                upright += 1
                rows.append([name, "already upright", ""])
                continue
            out = out or output_dir(v["out"], Path(folder) / "x" if folder else paths[0], "upright")
            dest = core.fix(p, out, q)
            fixed += 1
            rows.append([name, core.NAMES.get(o, str(o)), dest.name])
        except ValueError as e:
            skipped += 1
            rows.append([name, f"Skipped: {e}", ""])
        except InputError as e:  # save_image could not write this copy (disk full, a file appeared...): go on
            unsaved += 1
            rows.append([name, f"Not saved: {e}", ""])
    items = [("Photos fixed", f"{fixed} of {len(paths)}"), ("Already upright", str(upright)),
             ("Could not be read", str(skipped)), ("Could not be saved", str(unsaved)),
             ("Folder", str(out) if out else "—")]
    if unsaved:
        note = f"{unsaved} fixed cop{'y' if unsaved == 1 else 'ies'} could not be saved (see the table). "
    else:
        note = ""
    if fixed:
        note += ("Fixed copies are saved in the folder above; your originals are unchanged. "
                 "JPG photos are saved again at the quality you chose, so set 95 or more to keep them sharp.")
    elif unsaved:
        note += "Your originals are unchanged. Free some space or choose another save folder, then run again."
    elif skipped and not upright:
        note = "None of these files could be read as a picture. Nothing was saved."
    elif skipped:
        note = "The readable photos are already upright; the others could not be read. Nothing was saved."
    else:
        note = "Every photo is already upright. Nothing was saved."
    return Result(items=items, columns=["Photo", "Fix applied", "Saved as"], rows=rows, note=note)


SPEC = {
    "slug": "photo-rotator-by-exif",
    "name": "Photo Rotator by EXIF",
    "tagline": "Fix sideways photos in bulk",
    "button": "Fix photos",
    "inputs": [
        Input("files", "Images (pick files, or a folder below)", "files", filetypes=FILETYPES),
        Input("folder", "Or a folder of images", "folder"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("quality", "JPG quality (50-100)", value="95"),
        Input("out", "Save into folder (empty = a new folder next to the images)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
