"""PDF Password Protect — add an open password to a PDF (AES-256)."""
import core
from smallapps_win.files import output_file, split_paths
from smallapps_win.spec import Input, Result, fail


def compute(v: dict) -> Result:
    src = split_paths(v["file"], "PDF", suffixes=(".pdf",))[0]
    if v["password"] != v["confirm"]:
        fail("The two passwords do not match.")
    out = output_file(v["out"], src.with_name(f"{src.stem} protected.pdf"), ".pdf")
    core.protect(src, out, v["password"], v["owner"], bool(v["print"]), bool(v["copy"]))
    limits = [x for x, ok in (("printing", v["print"]), ("copying text", v["copy"])) if not ok]
    note = "Keep the password safe: without it the file cannot be opened. The original file is unchanged."
    if limits and not v["owner"]:
        note += " The limits are locked with a random owner password; to change them later, protect the original again."
    return Result(items=[("Saved as", str(out)), ("Encryption", "AES-256"),
                         ("Password strength", core.strength(v["password"])),
                         ("Not allowed", ", ".join(limits) if limits else "nothing (open password only)")],
                  note=note)


SPEC = {
    "slug": "pdf-password-protect",
    "name": "PDF Password Protect",
    "tagline": "Add a password to a PDF",
    "button": "Protect",
    "inputs": [
        Input("file", "PDF file", "file", filetypes=[("PDF files", "*.pdf")]),
        Input("password", "Open password", "password"),
        Input("confirm", "Type the password again", "password"),
        Input("owner", "Owner password for changing permissions (optional)", "password"),
        Input("print", "Allow printing", "check", value=True),
        Input("copy", "Allow copying text", "check", value=False),
        Input("out", "Save as (empty = '<name> protected.pdf')", "savefile", filetypes=[("PDF files", "*.pdf")]),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
