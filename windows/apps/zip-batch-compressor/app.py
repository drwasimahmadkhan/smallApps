"""Zip Batch Compressor — zip each subfolder into its own archive."""
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail, human_size


def compute(v: dict) -> Result:
    raw = (v.get("folder") or "").strip().strip('"')
    if not raw:
        fail("Choose the folder whose sub-folders should be zipped.")
    parent = Path(raw)
    if not parent.is_dir():
        fail(f"Folder not found: {parent}")
    out_raw = (v.get("output") or "").strip().strip('"')
    out_dir = Path(out_raw) if out_raw else parent
    level = v.get("level", list(core.LEVELS)[0])
    if level not in core.LEVELS:
        fail("Choose a compression level.")
    existing = v.get("existing", core.EXISTING[0])
    subs = core.subfolders(parent, out_dir)
    if not subs:
        fail(f"{parent.name or parent} has no sub-folders to zip.")
    if out_raw and any(out_dir.resolve().is_relative_to(s.resolve()) for s in subs):
        fail("Save the zips outside the folders being zipped.")
    rows, made, failed, total_in, total_zip = [], 0, 0, 0, 0
    create = bool(v.get("create"))
    if create:
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            fail(f"Cannot create {out_dir} ({e.strerror or e}).")
    for s in subs:
        target = core.target_for(s, out_dir, existing)
        if target is None:
            rows.append([s.name, "", "", "", "", f"skipped: {s.name}.zip already exists"])
            continue
        if not create:
            files, _, size = core.contents(s, True)
            total_in += size
            rows.append([s.name, len(files), human_size(size), target.name, "", "to zip"])
            continue
        try:
            res = core.make_zip(s, target, level, bool(v.get("top", True)))
        except (OSError, ValueError) as e:  # disk full, no permission...
            failed += 1
            rows.append([s.name, "", "", target.name, "", f"failed: {getattr(e, 'strerror', None) or e}"])
            continue
        made += 1
        total_in += res["bytes"]
        total_zip += res["zip"]
        saved = _saved(res["bytes"], res["zip"])
        status = "zipped" if not res["unreadable"] else \
            f"zipped WITHOUT {len(res['unreadable'])} unreadable file(s): " + ", ".join(res["unreadable"][:3])
        rows.append([s.name, res["files"], human_size(res["bytes"]), target.name, saved, status])
    skipped = sum(r[5].startswith("skipped") for r in rows)
    if create:
        items = [("Zips made", f"{made} of {len(subs)}"), ("Original size", human_size(total_in)),
                 ("Zip size", human_size(total_zip)), ("Skipped / failed", f"{skipped} / {failed}")]
        note = f"Saved in {out_dir}. The original folders were not changed."
    else:
        items = [("Folders to zip", str(len(subs) - skipped)), ("Original size", human_size(total_in)),
                 ("Already zipped (skipped)", str(skipped)), ("Save in", str(out_dir))]
        note = "Preview only. Tick 'Create the zips' to make them."
    return Result(items=items, columns=["Folder", "Files", "Size", "Zip", "Saved", "Status"], rows=rows, note=note)


def _saved(original: int, zipped: int) -> str:
    if not original:
        return "—"
    change = (1 - zipped / original) * 100
    return f"{change:.0f}% smaller" if change >= 0 else f"{-change:.0f}% larger (already compressed)"


SPEC = {
    "slug": "zip-batch-compressor",
    "name": "Zip Batch Compressor",
    "tagline": "Zip each subfolder into its own archive",
    "button": "Run",
    "inputs": [
        Input("folder", "Folder with the sub-folders", "folder", help="Each sub-folder becomes its own .zip."),
        Input("output", "Save zips in (optional)", "folder", help="Default: the same folder, next to the sub-folders."),
        Input("level", "Compression", "select", list(core.LEVELS)[0], list(core.LEVELS),
              help="Photos, videos and PDFs are already compressed; 'Store only' is much faster for them."),
        Input("top", "Put the folder itself inside the zip (like Windows 'Send to > Compressed folder')", "check", True),
        Input("existing", "If the zip already exists", "select", core.EXISTING[0], core.EXISTING),
        Input("create", "Create the zips", "check", False),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
