"""Split a PDF into several files: every page, every N pages, custom ranges or by bookmarks."""
from __future__ import annotations

import re
from pathlib import Path

from smallapps_win.files import page_ranges, unique_path
from smallapps_win.pdf import open_pdf, save
from smallapps_win.spec import fail

MODES = ["Every page", "Every N pages", "Custom ranges", "By top-level bookmarks (chapters)"]


def plan(total: int, mode: str, every: int = 1, ranges: str = "") -> list[list[int]]:
    if mode == MODES[0]:
        return [[i] for i in range(total)]
    if mode == MODES[1]:
        if every < 1:
            fail("N must be at least 1.")
        return [list(range(i, min(i + every, total))) for i in range(0, total, every)]
    if mode != MODES[2]:
        fail("Choose how to split the PDF.")
    groups = [g for g in ranges.split(";") if g.strip()]
    if not groups:
        fail('Enter ranges like "1-3; 4-6; 7-" (each part becomes one file).')
    return [page_ranges(g, total) for g in groups]


def chapters(reader) -> list[tuple[str, list[int]]]:
    """(title, pages) for each top-level bookmark, in page order; pages before the first go to 'Start'."""
    try:
        outline = reader.outline
    except Exception:  # noqa: BLE001
        outline = []
    starts = []
    for item in outline:
        if isinstance(item, list):
            continue  # nested bookmarks belong to the chapter above them
        try:
            n = reader.get_destination_page_number(item)
        except Exception:  # noqa: BLE001
            continue
        if n is not None and n >= 0:
            starts.append((n, str(item.title or "").strip() or f"Part {len(starts) + 1}"))
    if not starts:
        fail("This PDF has no bookmarks to split by. Use pages or ranges instead.")
    starts.sort(key=lambda s: s[0])
    total = len(reader.pages)
    if starts[0][0] > 0:
        starts.insert(0, (0, "Start"))
    out = []
    for i, (page, title) in enumerate(starts):
        end = starts[i + 1][0] if i + 1 < len(starts) else total
        if end > page:  # two bookmarks on one page: the later one gets the pages
            out.append((title, list(range(page, end))))
    return out


def safe_name(title: str) -> str:
    t = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", title).strip(" .")
    return re.sub(r"\s+", " ", t)[:60] or "part"


def split(src: Path, out_dir: Path, groups: list[list[int]], titles: list[str] | None = None) -> list[Path]:
    from pypdf import PdfWriter

    r = open_pdf(src)
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        fail(f"Cannot create the folder {out_dir} ({e.strerror or e}).")
    digits = max(2, len(str(len(groups))))
    # Keep names short enough for Windows' 260-character path limit: a long file name is cut,
    # never the page numbers that tell the parts apart.
    room = max(20, 240 - len(str(out_dir.resolve())) - 40)
    stem = src.stem if len(src.stem) <= min(80, room) else src.stem[:min(80, room)].rstrip(" .") + "~"
    made = []
    for n, g in enumerate(groups, 1):
        w = PdfWriter()
        for i in g:
            w.add_page(r.pages[i])
        first, last = g[0] + 1, g[-1] + 1
        pages = f"(p{first}" + (f"-{last})" if last != first else ")")
        label = f" {safe_name(titles[n - 1])}" if titles else ""
        name = f"{stem} part {n:0{digits}d}{label} {pages}.pdf"
        dest = unique_path(out_dir / name)  # never overwrite an earlier split
        try:
            made.append(save(w, dest))
        except OSError as e:
            dest.with_name(dest.name + ".part").unlink(missing_ok=True)
            fail(f"Could not save {dest.name} ({e.strerror or e}); {len(made)} file(s) were saved before it.")
    return made
