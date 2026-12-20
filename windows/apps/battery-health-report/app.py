"""Battery Health Report — how much of its original capacity a laptop battery still holds (read only)."""
import os
import subprocess
import tempfile
from pathlib import Path

import core
from smallapps_win.spec import Input, fail


def make_report() -> str:
    """Ask Windows' powercfg for a fresh battery report (XML) in a temporary folder and return its text."""
    if os.name != "nt":
        fail("A new report needs Windows' powercfg tool. On another computer, choose a saved battery report instead.")
    with tempfile.TemporaryDirectory(prefix="battery-report-") as tmp:
        out = Path(tmp) / "battery-report.xml"
        try:
            done = subprocess.run(core.report_args(str(out)), capture_output=True, timeout=60,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except FileNotFoundError:
            fail("powercfg was not found on this PC.")
        except subprocess.TimeoutExpired:
            fail("powercfg took longer than 60 seconds. Try again.")
        except OSError as e:
            fail(f"powercfg could not run ({e}).")
        if not out.is_file():
            fail("Windows did not make a battery report. This PC may have no battery (a desktop PC), or the "
                 f"battery driver is missing (powercfg code {done.returncode}).")
        return core.decode(out.read_bytes())


def compute(v: dict):
    if v.get("source") == core.SAVED:
        text = core.read_report_file(v.get("file"))
    elif v.get("source", core.THIS_PC) == core.THIS_PC:
        core.evaluate_options(v)          # check the numbers before running powercfg
        text = make_report()
    else:
        fail("Choose where the battery report comes from.")
    return core.evaluate(text, v)


SPEC = {
    "slug": "battery-health-report",
    "name": "Battery Health Report",
    "tagline": "Battery capacity and wear",
    "button": "Check battery",
    "inputs": [
        Input("source", "Report from", "select", value=core.THIS_PC, options=core.SOURCES),
        Input("file", "Saved battery report", "file",
              filetypes=[("Battery report", "*.xml *.html *.htm"), ("All files", "*.*")],
              help="Only for a saved report, e.g. one a seller made with: powercfg /batteryreport"),
        Input("limit", "Call the battery worn out below (% health)", "number", value="80",
              help="80% is the usual end-of-life mark for laptop batteries"),
        Input("hours", "Battery life when new (hours, optional)", "number",
              help="Gives a rough estimate of how long it lasts now"),
        Input("history", "Show the capacity history", "check", value=True),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
