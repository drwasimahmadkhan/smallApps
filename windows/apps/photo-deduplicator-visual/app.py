"""Photo Deduplicator (visual) — find near-duplicate photos and keep the sharpest of each set."""
from pathlib import Path

import core
from smallapps_win.files import WalkStats, need_folder
from smallapps_win.images import collect
from smallapps_win.spec import Input, Result, fail, human_size, number


def compute(v: dict) -> Result:
    folder = need_folder(v.get("folder"), "folder of photos")
    bits = int(number(v.get("bits") or "10", "Allowed difference (bits)", integer=True, minimum=0, maximum=24))
    window = number(v.get("window") or "0", "Only photos taken within (seconds)", minimum=0, maximum=86400)
    action = v.get("action") or core.ACTIONS[0]
    if action not in core.ACTIONS:
        fail("Choose what to do with the other photos.")
    t = (v.get("target") or "").strip().strip('"')
    target = Path(t) if t else folder / "_similar photos"
    stats = WalkStats()
    paths = collect(folder=str(folder), recursive=bool(v.get("recursive")), skip=[target],
                    skip_names=["_similar photos"], stats=stats)
    if len(paths) > core.MAX_PHOTOS:
        fail(f"The folder has {len(paths):,} photos; at most {core.MAX_PHOTOS:,} are compared at a time. "
             "Choose a smaller folder.")
    photos, bad = [], []
    for p in paths:
        try:
            photos.append(core.read_photo(p))
        except ValueError as e:
            bad.append((p, str(e)))
    sets = core.group(photos, bits, window)
    failed = []
    moved = 0
    if action == core.ACTIONS[1] and sets:
        moved, failed = core.move_others(sets, target)
    failed_paths = {p for p, _ in failed}
    rows = []
    for i, s in enumerate(sets, 1):
        best = s[0]
        for j, p in enumerate(s):
            if j == 0:
                what = "keep (sharpest)"
            elif action == core.ACTIONS[1]:
                what = "could not move" if p.path in failed_paths else "moved"
            else:
                what = "other shot"
            rows.append([i, what, core.sharpness_share(p, best), "—" if j == 0 else core.hamming(p.hash, best.hash),
                         core.nice_time(p.taken), f"{p.w}×{p.h}", human_size(p.size), str(p.path)])
    for p, why in bad:
        rows.append(["", f"skipped: {why}", "", "", "", "", "", str(p)])
    extra = sum(p.size for s in sets for p in s[1:])
    notes = []
    if moved:
        notes.append(f"Moved {moved} photo(s) to {target}; '{core.LOG}' there lists where each came from. "
                     "Look through them before deleting.")
    elif sets:
        notes.append("Nothing was changed. Sharpness is compared with the kept photo (100% = as sharp).")
    else:
        notes.append("No near-duplicate photos found.")
    if failed:
        notes.append(f"{len(failed)} could not be moved (in use or read-only).")
    if stats.links:
        notes.append(f"{stats.links} link(s) or junction(s) were not followed.")
    return Result(items=[("Sets of similar photos", str(len(sets))),
                         ("Other photos in those sets", str(sum(len(s) - 1 for s in sets))),
                         ("Space they use", human_size(extra)),
                         ("Photos compared", f"{len(photos):,} of {len(paths):,}")],
                  columns=["Set", "Action", "Sharpness", "Difference (bits)", "Taken", "Pixels", "File size", "Path"],
                  rows=rows, note=" ".join(notes))


def confirm(v: dict):
    if v.get("action") == core.ACTIONS[1]:
        return ("Move every photo except the sharpest of each set into the folder? Nothing is deleted; "
                "check the moved photos before you delete them.")
    return None


SPEC = {
    "slug": "photo-deduplicator-visual",
    "name": "Photo Deduplicator (visual)",
    "tagline": "Find near-duplicate photos",
    "button": "Find similar photos",
    "inputs": [
        Input("folder", "Folder of photos", "folder"),
        Input("recursive", "Include subfolders", "check", value=True),
        Input("bits", "Allowed difference (0-24 bits of 64)", value="10",
              help="0-4: only copies that look the same. 10: burst shots and retakes. Higher finds more but may "
                   "group different photos of the same scene"),
        Input("window", "Only photos taken within (seconds)", value="0",
              help="0 = any time. For burst shots try 10. Photos with no date taken are compared by look only"),
        Input("action", "Then", "select", value=core.ACTIONS[0], options=core.ACTIONS),
        Input("target", "Folder for the other photos (empty = '_similar photos' inside the folder)", "folder"),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
