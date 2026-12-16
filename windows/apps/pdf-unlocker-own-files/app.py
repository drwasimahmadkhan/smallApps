"""PDF Unlocker (own files) — remove a known password from your own PDF."""
import core
from smallapps_win.files import output_file, split_paths
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    src = split_paths(v["file"], "PDF", suffixes=(".pdf",))[0]
    password = v["password"] or ""
    if password and not password.strip():
        fail("The password is only spaces. Leave it empty if the PDF opens without one.")
    out = output_file(v["out"], src.with_name(f"{src.stem} unlocked.pdf"), ".pdf")
    dest, opened, removed = core.unlock(src, out, password)
    return Result(items=[("Saved as", str(dest)), ("Opened with", opened),
                         ("Limits removed", ", ".join(removed) if removed else "none")],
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
