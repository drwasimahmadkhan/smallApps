"""Font Viewer — list installed fonts, find the ones that have your letters (e.g. Urdu), preview them."""
import os
from pathlib import Path

import core
from smallapps_win.files import output_file
from smallapps_win.spec import Input


def default_folder() -> str:
    return os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Fonts") if os.name == "nt" else "/usr/share/fonts"


def default_picture() -> Path:
    pics = Path.home() / "Pictures"
    return (pics if pics.is_dir() else Path.home()) / "Font preview.png"


def compute(v: dict):
    folders = core.font_folders(v.get("folder"), bool(v.get("own")))
    core.sample_text(v.get("sample"))
    out = output_file(v["out"], default_picture(), ".png") if str(v.get("out") or "").strip() else None
    res = core.run(v, folders, out)
    if res.saved and v.get("open") and os.name == "nt":
        try:
            os.startfile(res.saved)
        except OSError:
            res.note += " The picture could not be opened automatically; open it from its folder."
    return res


SPEC = {
    "slug": "font-viewer",
    "name": "Font Viewer",
    "tagline": "Preview installed fonts",
    "button": "Show fonts",
    "inputs": [
        Input("folder", "Fonts folder", "folder", value=default_folder(),
              help="Windows keeps installed fonts in C:\\Windows\\Fonts"),
        Input("own", "Also fonts installed only for me", "check", value=True,
              help="Windows 10/11 keeps these in AppData\\Local\\Microsoft\\Windows\\Fonts"),
        Input("filter", "Name contains (optional)", help="e.g. Noto, Jameel, Arial"),
        Input("sample", "Sample text", value=core.DEFAULT_SAMPLE,
              help="Type Urdu here (e.g. پاکستان زندہ باد) to find fonts that have every letter"),
        Input("only_complete", "Only fonts that have every letter of the sample", "check", value=False),
        Input("size", "Preview size (px)", "number", value="32"),
        Input("out", "Save the preview sheet as (.png)", "savefile", value=str(default_picture()),
              filetypes=[("PNG picture", "*.png")],
              help="An existing picture is never replaced. Empty = only the list"),
        Input("open", "Open the preview when done", "check", value=True),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
