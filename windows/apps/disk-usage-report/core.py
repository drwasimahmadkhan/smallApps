"""Disk Usage Report core: measure a folder or drive and write a self-contained HTML report.

Sizes are the files' real lengths (what Explorer shows as "Size", not "Size on disk"). Links and
junctions are never followed, so nothing is counted twice and a scan cannot loop."""
from __future__ import annotations

import heapq
import html
import os
import shutil
import stat
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from smallapps_win.spec import fail, human_size

MOUNT_POINT = 0xA0000003
LOOSE = "(files directly in this folder)"
CATEGORIES = {
    "Videos": "mp4 mkv avi mov wmv flv webm m4v 3gp mpg mpeg ts vob",
    "Pictures": "jpg jpeg png gif bmp webp heic tif tiff raw cr2 nef arw svg ico psd",
    "Music": "mp3 m4a aac flac wav ogg opus wma amr",
    "Documents": "pdf doc docx xls xlsx ppt pptx txt rtf odt ods csv inp epub",
    "Archives and disk images": "zip rar 7z tar gz bz2 xz iso img cab",
    "Programs and installers": "exe msi dll sys apk bat cmd ps1 jar",
}
EXT_CATEGORY = {"." + e: c for c, exts in CATEGORIES.items() for e in exts.split()}


def is_link(path: str, st: os.stat_result | None = None) -> bool:
    try:
        if st is None or (getattr(st, "st_file_attributes", 0) & 0x400 and not getattr(st, "st_reparse_tag", 0)):
            st = os.lstat(path)  # a reparse point whose tag was not filled in: look again
    except OSError:
        return True
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) == MOUNT_POINT


def measure(folder: Path, top: int = 25) -> dict:
    """Sizes by top-level item, by category and extension, the largest files and totals."""
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
    children: dict[str, list] = defaultdict(lambda: [0, 0])          # name -> [bytes, files]
    cats: dict[str, list] = defaultdict(lambda: [0, 0])
    exts: dict[str, list] = defaultdict(lambda: [0, 0])
    biggest: list[tuple[int, str]] = []
    total = files = folders = errors = links = 0
    try:
        with os.scandir(folder) as it:
            first = list(it)
    except OSError as e:
        fail(f"Cannot read {folder} ({e.strerror or e}).")
    stack: list[tuple[str, str]] = []
    pending = [(e, LOOSE) for e in first]
    for e in first:
        if e.is_dir(follow_symlinks=False) and not is_link(e.path):
            children[e.name]  # an empty subfolder is still listed
    while pending or stack:
        if not pending:
            here, owner = stack.pop()
            try:
                with os.scandir(here) as it:
                    pending = [(e, owner) for e in it]
            except OSError:
                errors += 1
            continue
        e, owner = pending.pop()
        try:
            st = e.stat(follow_symlinks=False)
        except OSError:
            errors += 1
            continue
        if stat.S_ISDIR(st.st_mode) or stat.S_ISLNK(st.st_mode):
            if is_link(e.path, st):
                links += 1
                continue
            folders += 1
            stack.append((e.path, e.name if owner == LOOSE else owner))
            continue
        if not stat.S_ISREG(st.st_mode):
            continue
        size = st.st_size
        total += size
        files += 1
        children[owner][0] += size
        children[owner][1] += 1
        ext = os.path.splitext(e.name)[1].lower()
        cat = EXT_CATEGORY.get(ext, "Other")
        cats[cat][0] += size
        cats[cat][1] += 1
        exts[ext or "(none)"][0] += size
        exts[ext or "(none)"][1] += 1
        item = (size, e.path)
        if len(biggest) < top:
            heapq.heappush(biggest, item)
        elif item > biggest[0]:
            heapq.heapreplace(biggest, item)
    try:
        du = shutil.disk_usage(folder)
        drive = (du.total, du.used, du.free)
    except OSError:
        drive = None
    order = lambda d: sorted(((k, v[0], v[1]) for k, v in d.items()), key=lambda r: (-r[1], r[0].casefold()))  # noqa: E731
    return {"children": order(children), "categories": order(cats), "extensions": order(exts)[:15],
            "biggest": sorted(biggest, reverse=True), "total": total, "files": files, "folders": folders,
            "errors": errors, "links": links, "drive": drive}


def pct(part: float, whole: float) -> str:
    return f"{part / whole * 100:.1f}%" if whole else "0.0%"


def _bars(rows: list[tuple[str, int, int]], whole: int, first: str) -> str:
    out = [f"<table><tr><th>{first}</th><th>Size</th><th>Files</th><th>Share</th><th></th></tr>"]
    for name, size, n in rows:
        w = size / whole * 100 if whole else 0
        out.append(f"<tr><td>{html.escape(name)}</td><td class=n>{human_size(size)}</td><td class=n>{n:,}</td>"
                   f"<td class=n>{pct(size, whole)}</td><td class=bar><span style='width:{w:.1f}%'></span></td></tr>")
    out.append("</table>")
    return "\n".join(out)


def report_html(folder: Path, m: dict, now: datetime) -> str:
    title = f"Disk usage of {folder}"
    drive = ""
    if m["drive"]:
        t, u, f = m["drive"]
        drive = (f"<div class=cards><div><b>{human_size(t)}</b>drive size</div><div><b>{human_size(u)}</b>used "
                 f"({pct(u, t)})</div><div><b>{human_size(f)}</b>free ({pct(f, t)})</div>"
                 f"<div><b>{human_size(m['total'])}</b>in this folder ({pct(m['total'], t)} of the drive)</div></div>"
                 f"<div class=meter><span style='width:{u / t * 100 if t else 0:.1f}%'></span></div>")
    big = ["<table><tr><th>File</th><th>Size</th><th>Share</th></tr>"]
    for size, path in m["biggest"]:
        big.append(f"<tr><td>{html.escape(os.path.relpath(path, folder))}</td><td class=n>{human_size(size)}</td>"
                   f"<td class=n>{pct(size, m['total'])}</td></tr>")
    big.append("</table>")
    ext_rows = [(k, s, n) for k, s, n in m["extensions"]]
    skipped = []
    if m["errors"]:
        skipped.append(f"{m['errors']} item(s) could not be read (no permission or in use)")
    if m["links"]:
        skipped.append(f"{m['links']} link(s) or junction(s) were not followed")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;margin:24px;color:#1d2433;background:#f6f7fb}}
h1{{font-size:24px;margin:0}} h2{{font-size:18px;margin:28px 0 8px;color:#3554d1}} .muted{{color:#5d6679}}
.cards{{display:flex;flex-wrap:wrap;gap:12px;margin:16px 0}} .cards div{{background:#fff;border:1px solid #e3e7ef;
border-radius:8px;padding:12px 16px;min-width:150px}} .cards b{{display:block;font-size:20px}}
.meter{{height:14px;background:#e3e7ef;border-radius:7px;overflow:hidden;max-width:640px}}
.meter span,.bar span{{display:block;height:100%;background:#3554d1}}
table{{border-collapse:collapse;background:#fff;width:100%;max-width:960px}}
th,td{{text-align:left;padding:6px 10px;border-bottom:1px solid #e3e7ef;font-size:14px;word-break:break-all}}
td.n{{text-align:right;white-space:nowrap;word-break:normal}} td.bar{{width:30%}} .bar span{{height:12px;border-radius:6px}}
</style></head><body>
<h1>{html.escape(title)}</h1>
<p class=muted>Made {now:%d %b %Y %H:%M} · {m['files']:,} files in {m['folders']:,} folders · {human_size(m['total'])}</p>
{drive}
<h2>Folders</h2>
{_bars(m['children'], m['total'], 'Folder')}
<h2>Kinds of files</h2>
{_bars(m['categories'], m['total'], 'Kind')}
<h2>Top file types</h2>
{_bars(ext_rows, m['total'], 'Type')}
<h2>Largest files</h2>
{''.join(big)}
<p class=muted>{html.escape('. '.join(skipped) + '.' if skipped else 'Every item was read.')} Sizes are file sizes;
"size on disk" can be a little larger. Made with Disk Usage Report (smallApps).</p>
</body></html>
"""
