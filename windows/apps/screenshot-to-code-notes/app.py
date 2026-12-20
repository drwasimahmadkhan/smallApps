"""Screenshot to Code Notes — mark a screenshot with numbered boxes and turn it into a Markdown bug note, with the
text in it read by Windows OCR into a code block."""
import base64
import os
import platform
import subprocess
from datetime import datetime

import core
from smallapps_win.images import FILETYPES
from smallapps_win.spec import Input, fail


def ocr(png, lang: str) -> str:
    script = core.ocr_script(png, lang)
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    try:
        done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                               "-EncodedCommand", encoded], capture_output=True, timeout=120,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        fail("Windows OCR did not finish within 2 minutes. Try a smaller screenshot.")
    except OSError as e:
        fail(f"Windows PowerShell could not run ({e}).")
    return (done.stdout or b"").decode("utf-8", errors="replace")


def system_text() -> str:
    if os.name != "nt":
        return f"{platform.system()} {platform.release()}"
    ver = platform.version()          # like 10.0.22631: build 22000 and later is Windows 11
    try:
        name = "Windows 11" if int(ver.split(".")[2]) >= 22000 else f"Windows {platform.release()}"
    except (IndexError, ValueError):
        name = f"Windows {platform.release()}"
    return f"{name} (version {ver}, {platform.machine()})"


def compute(v: dict):
    return core.run(v, datetime.now(), ocr if os.name == "nt" else None, system_text())


SPEC = {
    "slug": "screenshot-to-code-notes",
    "name": "Screenshot to Code Notes",
    "tagline": "Annotate screenshots for bug reports",
    "button": "Make note",
    "inputs": [
        Input("image", "Screenshot", "file", filetypes=FILETYPES, help="PNG or JPG. Win+Shift+S takes one"),
        Input("title", "Bug title", value="", help="Like: Total is wrong on the invoice page"),
        Input("boxes", "Boxes to mark (optional)", "multiline",
              help="One per line: left, top, width, height: note (pixels, as Paint shows them), e.g. "
                   "120, 40, 300, 60: total should be 4,500"),
        Input("steps", "Steps to reproduce (optional)", "multiline"),
        Input("expected", "Expected (optional)", "multiline"),
        Input("actual", "Actual (optional)", "multiline"),
        Input("read_text", "Read the text in the screenshot into a code block (Windows OCR)", "check", value=True),
        Input("lang", "Code block language", "select", value=core.LANGUAGES[0], options=core.LANGUAGES),
        Input("ocr_lang", "OCR language (optional)", help="Like en-US; empty = your Windows display language"),
        Input("out", "Save the note as (optional)", "savefile", filetypes=[("Markdown", "*.md")],
              help="Empty = '<screenshot> bug note.md' next to the screenshot. Never replaces a file"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
