"""Image Duplicate Finder — find duplicate images by hash (exact copies or the same picture)."""
from pathlib import Path

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result, fail, human_size, number


def settings(v: dict):
    folder = need_folder(v["folder"], "folder of images")
    mode = v.get("mode") or core.MODES[0]
    if mode not in core.MODES:
        fail("Choose how to compare images.")
    action = v.get("action") or core.ACTIONS[0]
    if action not in core.ACTIONS:
        fail("Choose what to do with duplicates.")
    bits = int(number(v.get("bits") or "5", "Allowed difference (bits)", integer=True, minimum=0, maximum=16))
    t = (v.get("target") or "").strip().strip('"')
    dup_dir = Path(t) if t else folder / "_duplicate images"
    return folder, mode, action, bits, dup_dir


def compute(v: dict) -> Result:
    folder, mode, action, bits, dup_dir = settings(v)
    # the duplicates folder is never scanned, so copies moved there earlier are not found again
    paths = core.scan(folder, bool(v.get("recursive")), skip=dup_dir)
    target = dup_dir if action == core.ACTIONS[1] else None
    if not paths:
        fail("No images found in that folder (JPG, PNG, WebP, BMP, GIF or TIFF).")
    if mode == core.MODES[0]:
        groups, bad = core.exact_groups(paths)
    else:
        groups, bad = core.similar_groups(paths, bits)
    extra = sum(i.size for g in groups for i in g[1:])
    moved_note = ""
    failed = []
    if target and groups:
        moved, failed = core.move_extras(groups, target)
        moved_note = f"Moved {moved} extra copies to {target} (see '{core.LOG}' there for where each came from). "
    failed_paths = {p for p, _ in failed}
    rows = []
    for gi, g in enumerate(groups, 1):
        for j, i in enumerate(g):
            if j == 0:
                act = "keep"
            elif target:
                act = "could not move" if i.path in failed_paths else "moved"
            else:
                act = "extra copy"
            if j == 0:
                diff = "—"
            elif i.hash is None or i.hash == g[0].hash:  # exact copies carry no picture hash
                diff = "identical" if i.hash is None else "looks identical"
            else:
                diff = f"{core.hamming(i.hash, g[0].hash)} of 64 bits"
            rows.append([gi, act, f"{i.w}×{i.h}" if i.w else "", human_size(i.size), diff, str(i.path)])
    for p, why in bad:
        rows.append(["", f"Skipped: {why}", "", "", "", str(p)])
    note = moved_note or ("Nothing was changed. " if groups else "No duplicate images found. ")
    if mode == core.MODES[1] and groups:
        note += "Check 'same picture' groups before deleting: very similar shots (burst photos) can match too."
    if failed:
        note += f" {len(failed)} file(s) could not be moved (in use or read-only)."
    return Result(items=[("Duplicate groups", str(len(groups))),
                         ("Extra copies", str(sum(len(g) - 1 for g in groups))),
                         ("Space used by extra copies", human_size(extra)),
                         ("Images scanned", f"{len(paths) - len(bad)} of {len(paths)}")],
                  columns=["Group", "Action", "Pixels", "File size", "Difference", "Path"], rows=rows,
                  note=note.strip())


def confirm(v: dict):
    if (v.get("action") or "") == core.ACTIONS[1]:
        return ("Move every extra copy into the duplicates folder? The best copy of each picture stays where it is, "
                "and nothing is deleted.")
    return None


SPEC = {
    "slug": "image-duplicate-finder",
    "name": "Image Duplicate Finder",
    "tagline": "Find duplicate images by hash",
    "button": "Find duplicates",
    "inputs": [
        Input("folder", "Folder of images", "folder"),
        Input("recursive", "Include subfolders", "check", value=True),
        Input("mode", "Compare", "select", value=core.MODES[1], options=core.MODES),
        Input("bits", "Allowed difference for 'same picture' (0-16 bits)", value="5",
              help="0 = only pictures that look identical; 5 catches resized and WhatsApp copies; higher finds more"),
        Input("action", "Then", "select", value=core.ACTIONS[0], options=core.ACTIONS),
        Input("target", "Duplicates folder (empty = '_duplicate images' inside the scanned folder)", "folder"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
