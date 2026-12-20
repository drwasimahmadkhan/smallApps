"""Disk Usage Report — HTML report of disk usage."""
import os
import re
import webbrowser
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.files import need_folder, output_file
from smallapps_win.spec import Input, Result, human_size, number


def default_report(folder: Path, now: datetime) -> Path:
    docs = Path.home() / "Documents"
    where = docs if docs.is_dir() else Path.home()
    name = re.sub(r'[<>:"/\\|?*]+', "", folder.name or str(folder)).strip(" .") or "drive"
    return where / f"Disk usage {name} {now:%Y-%m-%d}.html"


def compute(v: dict, now: datetime | None = None) -> Result:
    now = now or datetime.now()
    folder = need_folder(v["folder"], "folder or drive")
    top = int(number(v["top"], "Largest files to list", integer=True, minimum=1, maximum=500))
    m = core.measure(folder, top)
    out = output_file(v["out"], default_report(folder, now), ".html")
    out.write_text(core.report_html(folder, m, now), encoding="utf-8")
    if v.get("open") and os.name == "nt":
        webbrowser.open(out.as_uri())
    rows = [[name, human_size(size), f"{n:,}", core.pct(size, m["total"])] for name, size, n in m["children"]]
    items = [("Scanned", human_size(m["total"])), ("Files / folders", f"{m['files']:,} / {m['folders']:,}")]
    if m["drive"]:
        t, u, f = m["drive"]
        items.append(("Drive free", f"{human_size(f)} of {human_size(t)} ({core.pct(f, t)})"))
    items.append(("Report", str(out)))
    note = "Open the report in any browser; it has no outside links. "
    if m["errors"]:
        note += f"{m['errors']} item(s) could not be read. "
    if m["links"]:
        note += f"{m['links']} link(s) or junction(s) were not followed. "
    note += "Nothing was changed."
    return Result(items=items, columns=["Folder", "Size", "Files", "Share"], rows=rows, note=note)


SPEC = {
    "slug": "disk-usage-report",
    "name": "Disk Usage Report",
    "tagline": "HTML report of disk usage",
    "button": "Make report",
    "inputs": [
        Input("folder", "Folder or drive", "folder", help="For example C:\\Users\\you or D:\\"),
        Input("top", "Largest files to list", value="25"),
        Input("out", "Save the report as (optional)", "savefile", filetypes=[("Web page", "*.html")],
              help="Default: Documents. An existing file is never replaced"),
        Input("open", "Open the report when done", "check", value=True),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
