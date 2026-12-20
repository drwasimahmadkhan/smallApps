"""PDF to Images — export PDF pages as PNG or JPG pictures with the PDF renderer built into Windows."""
import base64
import os
import subprocess

import core
from smallapps_win.spec import Input

PDF = [("PDF files", "*.pdf")]


def render(pdf, password, jobs):
    """Draw the pages with Windows.Data.Pdf through Windows PowerShell (one call per PDF)."""
    script = core.render_script(pdf, password, jobs)
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    limit = 60 + 20 * len(jobs)
    try:
        done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                               "-EncodedCommand", encoded], capture_output=True, timeout=limit,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        out = (done.stdout or b"").decode("utf-8", errors="replace")
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode("utf-8", errors="replace") if isinstance(e.stdout, bytes) else ""
        reasons = core.parse_render_output(out, [j[0] for j in jobs])
        late = f"Windows took longer than {limit} seconds"
        return {i: late if r == "the renderer stopped before this page" else r for i, r in reasons.items()}
    except OSError as e:
        return {j[0]: f"Windows PowerShell could not run ({e})" for j in jobs}
    return core.parse_render_output(out, [j[0] for j in jobs])


def compute(v: dict):
    return core.run(v, render if os.name == "nt" else None)


SPEC = {
    "slug": "pdf-to-images",
    "name": "PDF to Images",
    "tagline": "Export PDF pages as images",
    "button": "Export",
    "inputs": [
        Input("files", "PDF files (separated by ;)", "files", filetypes=PDF),
        Input("pages", "Pages", value="all", help="all, or like 1-3, 5, 8- (counted from page 1)"),
        Input("dpi", "Resolution (DPI)", "number", value="150",
              help="36 to 600. 150 for screens and WhatsApp, 300 for printing or small text"),
        Input("format", "Picture type", "select", value=next(iter(core.FORMATS)), options=list(core.FORMATS)),
        Input("quality", "JPG quality", "number", value="90", help="30 to 100; only for JPG"),
        Input("out", "Save in folder (empty = a new '<name> pages' folder next to each PDF)", "folder",
              help="Existing pictures are never replaced"),
        Input("password", "PDF password (only if it has one)", "password"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
