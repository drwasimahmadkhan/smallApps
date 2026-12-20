"""File Encryptor — encrypt files with a password (AES-256-GCM, scrypt), and decrypt them again."""
from pathlib import Path

import core
from smallapps_win.files import split_paths
from smallapps_win.spec import Input, Result, fail, human_size


def compute(v: dict) -> Result:
    mode = v["mode"]
    if mode not in core.MODES:
        fail("Choose Encrypt or Decrypt.")
    paths = split_paths(v["files"], "files to " + mode.lower())
    core.check_password(v["password"], v["confirm"] if mode == "Encrypt" else None)
    out = (v["out"] or "").strip().strip('"')
    out_dir = None
    if out:
        out_dir = Path(out)
        if out_dir.exists() and not out_dir.is_dir():
            fail(f"The save folder is a file, not a folder: {out_dir}")
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            fail(f"Could not make the folder {out_dir} ({e.strerror or e}). Choose another folder.")
    rows = core.process(paths, mode, v["password"], out_dir)
    done = [r for r in rows if not r[1].startswith("FAILED")]
    failed = len(rows) - len(done)
    note = ("Keep the password safe: nobody, including this app, can open the files without it. "
            "The original files are not changed or deleted; delete them yourself once you have checked the "
            "encrypted copies open.") if mode == "Encrypt" else \
        "The encrypted files are not changed. Each file is checked as it is decrypted, so a changed file is refused."
    if failed:
        note = f"{failed} file(s) failed; see the table. " + note
    return Result(items=[(f"Files {mode.lower()}ed", f"{len(done)} of {len(rows)}"),
                         ("Failed", str(failed)),
                         ("Total size written", human_size(sum(r[3] for r in done))),
                         ("Method", "AES-256-GCM with a scrypt password key")],
                  columns=["File", "Result", "Saved as", "Size (bytes)"], rows=rows, note=note)


SPEC = {
    "slug": "file-encryptor",
    "name": "File Encryptor",
    "tagline": "Encrypt files with a password",
    "button": "Go",
    "inputs": [
        Input("mode", "What to do", "select", value="Encrypt", options=core.MODES),
        Input("files", "Files", "files", help="Encrypting adds .enc to the name; decrypting takes it off"),
        Input("password", "Password", "password", help=f"At least {core.MIN_PASSWORD} characters to encrypt"),
        Input("confirm", "Type the password again (to encrypt)", "password"),
        Input("out", "Save into folder (empty = next to each file)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
