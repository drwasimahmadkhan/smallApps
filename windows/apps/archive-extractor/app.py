"""Archive Extractor — extract zip archives in bulk."""
from pathlib import Path

import core
from smallapps_win.files import WalkStats, split_paths
from smallapps_win.spec import Input, Result, InputError, fail, human_size


def compute(v: dict) -> Result:
    files_value = (v.get("files") or "").strip()
    folder_value = (v.get("folder") or "").strip().strip('"')
    if files_value:
        zips = split_paths(files_value, "zip files", suffixes=(".zip",))
    elif folder_value:
        walk = WalkStats()
        zips = core.find_zips(Path(folder_value), bool(v.get("subfolders")), walk)
        if not zips:
            fail("There are no .zip files in that folder.")
    else:
        fail("Choose the zip files, or a folder that holds them.")
    skipped = ""
    if not files_value and (walk.links or walk.unreadable):
        skipped = (f" Not searched: {walk.links} link(s) or junction(s), {walk.unreadable} unreadable place(s)."
                   if walk.unreadable else f" {walk.links} link(s) or junction(s) were not followed.")
    dest_raw = (v.get("dest") or "").strip().strip('"')
    dest = Path(dest_raw) if dest_raw else None
    if dest is not None and not dest.is_dir():
        fail(f"Folder not found: {dest}")
    flatten = bool(v.get("flatten", True))
    password = v.get("password") or ""
    run = bool(v.get("extract"))
    rows, done, failed, files_out, bytes_out, preview_bytes, problems = [], 0, 0, 0, 0, 0, 0
    taken: set = set()
    for z in zips:
        info = core.inspect(z)
        problem = info["error"] or (f"unsafe path inside: {info['unsafe'][0]!r}" if info["unsafe"] else "")
        target = None if problem else core.target_for(info, dest, flatten, taken)
        if problem:
            problems += 1
            status = "not extracted: " + problem if run else problem
        elif run:
            try:
                n = core.extract(info, target, password, flatten)
                status = f"extracted {n} file(s)"
                done += 1
                files_out += n
                bytes_out += info["bytes"]
            except InputError as e:
                status = f"not extracted: {e}"
                problems += 1
                target = None
        else:
            status = "password needed" if info["encrypted"] and not password else "ready"
            preview_bytes += info["bytes"]
        rows.append([str(z), info["files"], human_size(info["bytes"]), str(target) if target else "", status])
    if run:
        items = [("Zips extracted", f"{done} of {len(zips)}"), ("Files written", f"{files_out:,}"),
                 ("Unpacked size", human_size(bytes_out)), ("Problems", str(problems))]
        note = "Each zip went into its own new folder; nothing was overwritten. The zips were kept."
    else:
        items = [("Zips found", str(len(zips))), ("Files inside", f"{sum(r[1] for r in rows):,}"),
                 ("Unpacked size", human_size(preview_bytes)), ("Problems", str(problems))]
        note = "Preview only. Tick 'Extract them' to unpack."
    return Result(items=items, columns=["Zip", "Files", "Unpacked size", "Extract to", "Status"], rows=rows,
                  note=note + skipped)


SPEC = {
    "slug": "archive-extractor",
    "name": "Archive Extractor",
    "tagline": "Extract zip archives in bulk",
    "button": "Run",
    "inputs": [
        Input("files", "Zip files", "files", filetypes=[("Zip archives", "*.zip")],
              help="Pick zips, or leave blank and choose a folder below."),
        Input("folder", "Or every zip in a folder", "folder"),
        Input("subfolders", "Include subfolders", "check", False),
        Input("dest", "Extract into (optional)", "folder",
              help="Default: next to each zip. Each zip always gets its own new folder."),
        Input("flatten", "If a zip holds one folder, don't nest it twice", "check", True),
        Input("password", "Password (if the zips have one)", "password",
              help="Works for classic zip passwords. AES-encrypted zips (7-Zip, WinRAR) need 7-Zip."),
        Input("extract", "Extract them", "check", False),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
