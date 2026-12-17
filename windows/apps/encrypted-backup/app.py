"""Encrypted Backup — pack a folder into one password-protected archive (AES-256), check it, and restore it."""
from datetime import datetime

import core
from smallapps_win.spec import Input, Result, fail, human_size


def compute(v: dict) -> Result:
    mode = v["mode"]
    if mode == core.MODES[0]:
        r = core.backup(v["folder"], v["out"], v["password"], v["confirm"], v["skip"], datetime.now())
        if r["files"] == 0:
            core.remove_partial(r["archive"])
            fail("The folder has no files to back up (empty, or every file was skipped).")
        left_out = []
        if r["links"]:
            left_out.append(f"{r['links']} shortcut link(s)/junction(s) not followed")
        if r["skipped"]:
            left_out.append(f"{r['skipped']} skipped folder(s)")
        note = ("Keep the password safe: nobody, including this app, can open the archive without it. Copy the "
                "archive to another disk, USB drive or cloud storage. Empty folders are not stored. ")
        if left_out:
            note += "Left out: " + ", ".join(left_out) + ". "
        return Result(items=[("Archive", str(r["archive"])), ("Files backed up", f"{r['files']:,}"),
                             ("Original size", human_size(r["bytes"])), ("Archive size", human_size(r["size"])),
                             ("Could not be read", str(len(r["rows"])))],
                      columns=["File", "Problem"], rows=r["rows"], note=note + "Use Check to test the archive.")
    if mode == core.MODES[1]:
        r = core.restore(v["archive"], v["password"], v["out"])
        return Result(items=[("Restored into", str(r["root"])), ("Files restored", f"{r['files']:,}"),
                             ("Size", human_size(r["bytes"])), ("Problems", str(len(r["rows"])))],
                      columns=["File", "Problem"], rows=r["rows"],
                      note="Files go into a new folder, so nothing that exists is replaced. Dates are restored too.")
    if mode == core.MODES[2]:
        r = core.check(v["archive"], v["password"])
        return Result(items=[("Archive", str(r["archive"])), ("Files inside", f"{len(r['rows']):,}"),
                             ("Total size", human_size(r["bytes"])),
                             ("Result", "every file checks out" if not r["bad"] else f"{len(r['bad'])} DAMAGED")],
                      columns=["File", "Size (bytes)", "Modified", "Check"], rows=r["rows"],
                      note="Every file was decrypted and its checksum compared; nothing was written to disk.")
    fail("Choose what to do.")


SPEC = {
    "slug": "encrypted-backup",
    "name": "Encrypted Backup",
    "tagline": "Backup folders into encrypted archives",
    "button": "Go",
    "inputs": [
        Input("mode", "What to do", "select", value=core.MODES[0], options=core.MODES),
        Input("folder", "Folder to back up", "folder"),
        Input("archive", "Archive to restore or check (.sabk)", "file",
              filetypes=[("Encrypted backup", "*.sabk"), ("All files", "*.*")]),
        Input("out", "Save the archive into / restore into (empty = next to it)", "folder",
              help="Restoring always makes a new folder named '... restored'"),
        Input("password", "Password", "password", help=f"At least {core.MIN_PASSWORD} characters for a new backup"),
        Input("confirm", "Password again (for a new backup)", "password"),
        Input("skip", "Folders to leave out (names, comma separated)", "text",
              help="e.g. node_modules, .git, Temp"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
