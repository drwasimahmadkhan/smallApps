"""File Shredder — overwrite the files you pick, then delete them."""
import os

import core
from smallapps_win.spec import Input, Result, human_size

LIMITS = ("Limits: on SSDs, USB sticks and memory cards the drive decides where data really goes, so old copies "
          "of the data can survive overwriting; and copies kept elsewhere (OneDrive, Dropbox, Google Drive and "
          "their online version history, File History, System Restore, backups, the Recycle Bin) are not touched. "
          "On an ordinary hard disk one pass is enough.")


def confirm(v: dict, env: dict | None = None):
    env = dict(os.environ) if env is None else env
    files = core.pick_files(v.get("files", ""), env)
    return core.confirm_text(files, core.pass_plan(v.get("passes", "1")))


def compute(v: dict, env: dict | None = None) -> Result:
    env = dict(os.environ) if env is None else env
    plan = core.pass_plan(v.get("passes", "1"))
    files = core.pick_files(v.get("files", ""), env)
    core.shred(files, plan, bool(v.get("wipe_name", True)))
    done = [f for f in files if f.result.startswith("shredded")]
    notes = []
    if len(done) < len(files):
        notes.append(f"{len(files) - len(done)} file(s) were not shredded; the table says why.")
    if any(core.cloud_like(f.path) for f in done):
        notes.append("Some files were in a cloud-synced folder: delete them on the website too, including its "
                     "version history and recycle bin.")
    notes.append(LIMITS)
    return Result(items=[("Files shredded", f"{len(done)} of {len(files)}"),
                         ("Data overwritten", human_size(sum(f.size for f in done))),
                         ("Passes", f"{len(plan)}: " + ", then ".join(plan)),
                         ("Not shredded", str(len(files) - len(done)))],
                  columns=["File", "Size", "Result"],
                  rows=[[str(f.path), human_size(f.size), f.result] for f in files], note=" ".join(notes))


SPEC = {
    "slug": "file-shredder",
    "name": "File Shredder",
    "tagline": "Overwrite files before deleting",
    "button": "Shred",
    "inputs": [
        Input("files", "Files to shred", "files",
              help=f"Up to {core.MAX_FILES} files. You will see the full list and be asked before anything is destroyed"),
        Input("passes", "Number of overwrite passes", value="1",
              help="1 to 7. The last pass is random data; one pass is enough for modern hard disks (NIST SP 800-88)"),
        Input("wipe_name", "Also hide the file name (rename to random letters before deleting)", "check", value=True),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
