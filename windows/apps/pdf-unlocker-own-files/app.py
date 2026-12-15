"""PDF Unlocker (own files) — remove a password you know from your own PDF."""
import core
from smallapps_win.files import output_file, split_paths
from smallapps_win.spec import Input, Result


def compute(v: dict) -> Result:
    src = split_paths(v["file"], "PDF", suffixes=(".pdf",))[0]
    out = output_file(v["out"], src.with_name(f"{src.stem} unlocked.pdf"), ".pdf")
    core.unlock(src, out, v["password"])
    return Result(items=[("Saved as", str(out))],
                  note="This app never guesses passwords. Only use it on files you own or may change.")


SPEC = {
    "slug": "pdf-unlocker-own-files",
    "name": "PDF Unlocker (own files)",
    "tagline": "Remove a known password from your PDF",
    "button": "Unlock",
    "inputs": [
        Input("file", "PDF file", "file", filetypes=[("PDF files", "*.pdf")]),
        Input("password", "Current password (empty if it opens without one)", "password"),
        Input("out", "Save as (empty = '<name> unlocked.pdf')", "savefile", filetypes=[("PDF files", "*.pdf")]),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
