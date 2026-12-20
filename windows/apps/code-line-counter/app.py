"""Code Line Counter — lines of code by language."""
from pathlib import Path

import core
from smallapps_win.files import need_folder
from smallapps_win.spec import Input, Result, number


def compute(v: dict) -> Result:
    folder = need_folder(v["folder"], "project folder")
    skip = core.parse_names(v["skip"])
    only = core.parse_exts(v["only"])
    max_mb = number(v["max_mb"], "Skip files bigger than (MB)", positive=True, maximum=100)
    res = core.count_folder(Path(folder), skip, only or None, int(max_mb * 1024 * 1024), bool(v["skip_min"]))
    langs = sorted(res["langs"].items(), key=lambda kv: (-kv[1]["code"], kv[0]))
    total = {k: sum(r[k] for _, r in langs) for k in ("files", "blank", "comment", "code")}
    rows = [[name, r["files"], r["blank"], r["comment"], r["code"],
             f"{r['code'] / total['code'] * 100:.1f}%" if total["code"] else "-"] for name, r in langs]
    if rows:
        rows.append(["Total", total["files"], total["blank"], total["comment"], total["code"], "100%" if total["code"] else "-"])
    sk = res["skipped"]
    notes = []
    parts = [f"{sk['minified']} minified file(s)" if sk["minified"] else "",
             f"{sk['big']} file(s) over {max_mb:g} MB" if sk["big"] else "",
             f"{sk['binary']} binary file(s)" if sk["binary"] else "",
             f"{sk['unreadable']} unreadable item(s)" if sk["unreadable"] else "",
             f"{sk['links']} link(s)/junction(s)" if sk["links"] else ""]
    if any(parts):
        notes.append("Skipped " + ", ".join(p for p in parts if p) + ".")
    if not rows:
        notes.append("No source files found (check the skipped folders and file types).")
    notes.append("A line with code and a comment counts as code. Python docstrings count as comments.")
    ratio = f"{total['comment'] / total['code'] * 100:.0f} per 100 code lines" if total["code"] else "-"
    return Result(items=[("Lines of code", f"{total['code']:,}"), ("Files counted", f"{total['files']:,}"),
                         ("Languages", str(len(langs))), ("Comment lines", f"{total['comment']:,} ({ratio})"),
                         ("Blank lines", f"{total['blank']:,}")],
                  columns=["Language", "Files", "Blank", "Comment", "Code", "Share of code"], rows=rows,
                  note=" ".join(notes))


SPEC = {
    "slug": "code-line-counter",
    "name": "Code Line Counter",
    "tagline": "Lines of code by language",
    "button": "Count",
    "inputs": [
        Input("folder", "Project folder", "folder"),
        Input("skip", "Skip folders named", value=core.DEFAULT_SKIP, help="Libraries and build output, not your code"),
        Input("only", "Only these file types (optional)", value="", help="Example: py, js, html. Blank = all known types"),
        Input("skip_min", "Skip minified files (.min.js, .min.css)", "check", True),
        Input("max_mb", "Skip files bigger than (MB)", value="5", help="Very big files are usually generated"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
