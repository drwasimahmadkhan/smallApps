"""Image Folder Gallery Exporter — export a folder of photos to an HTML gallery."""
import os
import shutil
from pathlib import Path

import core
from smallapps_win.files import need_folder, unique_path
from smallapps_win.spec import Input, Result, fail, human_size, number


def gallery_folder(value: str, photos: Path, title: str) -> Path:
    """An empty (or new) chosen folder is used as is; otherwise a new 'NAME gallery' folder is made."""
    v = (value or "").strip().strip('"')
    if v:
        out = Path(v)
        if out.exists() and not out.is_dir():
            fail(f"The output is a file, not a folder: {out}")
        if not out.exists() and not out.parent.is_dir():
            fail(f"Folder not found: {out.parent}")
        if out.exists() and any(out.iterdir()):
            out = unique_path(out / "gallery")
    else:
        safe = "".join("_" if ch in '<>:"/\\|?*' else ch for ch in title).strip(" .") or "photos"
        out = unique_path(photos.parent / f"{safe} gallery")
    out.mkdir(parents=True, exist_ok=True)
    return out


def compute(v: dict) -> Result:
    photos_dir = need_folder(v["folder"], "folder of photos")
    side = int(number(v["thumb"], "Thumbnail size (pixels)", integer=True, minimum=80, maximum=800))
    if v["copy"] not in core.COPY:
        fail("Choose whether to link to or copy the photos.")
    if v["sort"] not in core.SORT:
        fail("Choose how to sort the photos.")
    title = (v["title"] or "").strip() or photos_dir.name or "Photos"
    if len(title) > 120:
        fail("The title is too long (120 characters at most).")
    out_value = (v["out"] or "").strip().strip('"')
    paths = core.find_photos(photos_dir, bool(v["recursive"]), Path(out_value) if out_value else None)
    if not paths:
        fail("No photos found (JPG, PNG, WebP, BMP, GIF or TIFF).")
    if len(paths) > core.MAX_PHOTOS:
        fail(f"That is {len(paths):,} photos. Make galleries of smaller folders ({core.MAX_PHOTOS:,} at most).")
    gallery = gallery_folder(out_value, photos_dir, title)
    (gallery / core.MARKER).write_text("Made by Image Folder Gallery Exporter\n", encoding="utf-8")
    thumbs = gallery / "thumbs"
    thumbs.mkdir(exist_ok=True)
    mode = core.COPY.index(v["copy"])
    if mode:
        (gallery / "photos").mkdir(exist_ok=True)
    cards, rows, skipped = [], [], 0
    for p in paths:
        rel = os.path.relpath(p, photos_dir)
        try:
            img = core.open_image(p)
            when = core.taken(img, p)
            t = core.shrink(img, side)
            thumb = thumbs / f"{len(cards) + 1:05d}.jpg"
            t.save(thumb, "JPEG", quality=85)
            if mode == 0:
                link = core.href(p, gallery)
            else:
                if mode == 1:
                    dest = unique_path(gallery / "photos" / p.name)
                    shutil.copy2(p, dest)
                else:
                    dest = unique_path(gallery / "photos" / (p.stem + ".jpg"))
                    core.shrink(img, 1600).save(dest, "JPEG", quality=88)
                link = core.href(dest, gallery)
        except (ValueError, OSError) as e:
            skipped += 1
            rows.append([rel, "", "", f"skipped: {e}"])
            continue
        folder = os.path.dirname(rel)
        cards.append({"name": p.name, "caption": p.name, "href": link, "thumb": f"thumbs/{thumb.name}",
                      "w": t.width, "h": t.height, "folder": folder, "when": when,
                      "mtime": p.stat().st_mtime})
        rows.append([rel, f"{img.width}×{img.height}", when.strftime("%Y-%m-%d %H:%M"), "added"])
    if not cards:
        fail("None of the photos could be read.")
    key = {"File name": lambda c: (c["name"].casefold(),), "Date taken": lambda c: (c["when"], c["name"].casefold()),
           "File date": lambda c: (c["mtime"], c["name"].casefold())}[v["sort"]]
    groups: dict[str, list] = {}
    for c in sorted(cards, key=lambda c: c["folder"].casefold()):
        groups.setdefault(c["folder"], []).append(c)
    sections = [(folder.replace(os.sep, " / ") if len(groups) > 1 else "", sorted(cs, key=key))
                for folder, cs in groups.items()]
    if len(groups) > 1 and "" in groups:
        sections = [(s[0] or "(main folder)", s[1]) for s in sections]
    first, last = min(c["when"] for c in cards), max(c["when"] for c in cards)
    span = first.strftime("%d %b %Y") + ("" if first.date() == last.date() else " to " + last.strftime("%d %b %Y"))
    summary = f"{len(cards)} photo{'s' if len(cards) != 1 else ''}, {span}"
    index = gallery / "index.html"
    index.write_text(core.page(title, summary, sections, side, bool(v["captions"])), encoding="utf-8")
    size = sum(f.stat().st_size for f in gallery.rglob("*") if f.is_file())
    note = "Open index.html in any browser. "
    note += ("The gallery links to the photos where they are now, so keep it on this computer."
             if mode == 0 else "The photos are inside the gallery folder, so you can copy or share the whole folder.")
    if skipped:
        note += f" {skipped} file(s) could not be read and were left out."
    return Result(items=[("Photos in the gallery", str(len(cards))), ("Gallery", str(index)),
                         ("Gallery size", human_size(size)), ("Skipped", str(skipped))],
                  columns=["Photo", "Size", "Taken", "Status"], rows=rows, note=note)


SPEC = {
    "slug": "image-folder-gallery-exporter",
    "name": "Image Folder Gallery Exporter",
    "tagline": "Export a folder of photos to an HTML gallery",
    "button": "Make gallery",
    "inputs": [
        Input("folder", "Folder of photos", "folder"),
        Input("recursive", "Include subfolders (one section each)", "check", value=False),
        Input("title", "Gallery title", help="Blank = the folder's name, for example Shadi 2024"),
        Input("thumb", "Thumbnail size (pixels)", value="240"),
        Input("copy", "Photos", "select", value=core.COPY[0], options=core.COPY,
              help="Copy the photos to share the gallery on a USB stick or a website"),
        Input("sort", "Order", "select", value=core.SORT[0], options=core.SORT),
        Input("captions", "Show file names", "check", value=True),
        Input("out", "Save the gallery in (optional)", "folder", help="Default: a new folder next to the photos"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
