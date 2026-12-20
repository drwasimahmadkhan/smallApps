"""Media Library Indexer — index music and video files to a list."""
import csv
import os
from datetime import datetime

import core
from smallapps_win.files import need_folder, output_file
from smallapps_win.spec import Input, Result, fail, human_size

SORTS = ["Folder and name", "Artist, album, title", "Longest first", "Biggest first"]
COLUMNS = ["Title", "Artist", "Album", "Year", "Length", "Type", "Format", "Size", "Modified", "File"]


def compute(v: dict) -> Result:
    folder = need_folder(v["folder"], "music or video folder")
    if v["sort"] not in SORTS:
        fail("Choose how to sort the list.")
    files, errors = core.find_media(folder, v["kinds"], bool(v["recursive"]))
    if not files:
        fail("No music or video files found in this folder.")
    entries = []
    for p, size, kind in files:
        duration, tags = core.media_info(p, size) if v["read_tags"] else (None, {})
        try:
            mtime = p.stat().st_mtime
        except OSError:
            mtime = 0
        entries.append({"rel": os.path.relpath(p, folder), "title": tags.get("title") or p.stem,
                        "artist": tags.get("artist", ""), "album": tags.get("album", ""),
                        "year": tags.get("year", ""), "duration": duration, "kind": kind,
                        "fmt": p.suffix.lstrip(".").upper(), "size": size, "mtime": mtime})
    keys = {
        SORTS[0]: lambda e: e["rel"].casefold(),
        SORTS[1]: lambda e: (e["artist"].casefold() or "￿", e["album"].casefold(), e["title"].casefold()),
        SORTS[2]: lambda e: (-(e["duration"] or 0), e["rel"].casefold()),
        SORTS[3]: lambda e: (-e["size"], e["rel"].casefold()),
    }
    entries.sort(key=keys[v["sort"]])
    rows = [[e["title"], e["artist"], e["album"], e["year"], core.fmt_duration(e["duration"]), e["kind"], e["fmt"],
             human_size(e["size"]), datetime.fromtimestamp(e["mtime"]).strftime("%Y-%m-%d") if e["mtime"] else "",
             e["rel"]] for e in entries]
    music = [e for e in entries if e["kind"] == "Music"]
    video = [e for e in entries if e["kind"] == "Video"]

    def summary(group):
        known = [e["duration"] for e in group if e["duration"] is not None]
        text = f"{len(group):,} file(s)"
        if known:
            text += f", {core.fmt_duration(sum(known))} playing time"
            if len(known) < len(group):
                text += f" ({len(group) - len(known)} of unknown length)"
        return text

    items = [("Music", summary(music)), ("Video", summary(video)),
             ("Total size", human_size(sum(e["size"] for e in entries))),
             ("Artists", str(len({e['artist'].casefold() for e in music if e['artist']})))]
    notes = []
    out_value = (v["csv"] or "").strip()
    if out_value:
        out = output_file(out_value, folder / "media list.csv", ".csv")
        with open(out, "w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig so Excel shows Urdu names
            w = csv.writer(f)
            w.writerow(COLUMNS)
            w.writerows(rows)
        items.append(("Saved list", str(out)))
    if errors:
        notes.append(f"{errors} item(s) could not be read.")
    if v["read_tags"]:
        notes.append("Length is read from MP3, M4A, MP4, MOV, 3GP, FLAC, WAV and AVI files; other types "
                     "(MKV, WebM, OGG, WMA ...) show a blank length. Files without tags use the file name as title.")
    notes.append("Use Export CSV to save the table. Nothing was changed.")
    return Result(items=items, columns=COLUMNS, rows=rows, note=" ".join(notes))


SPEC = {
    "slug": "media-library-indexer",
    "name": "Media Library Indexer",
    "tagline": "Index music and video files to a list",
    "button": "Index",
    "inputs": [
        Input("folder", "Music or video folder", "folder"),
        Input("kinds", "List", "select", value=core.KINDS[0], options=core.KINDS),
        Input("recursive", "Include subfolders", "check", value=True),
        Input("read_tags", "Read length, title and artist (slower)", "check", value=True),
        Input("sort", "Order", "select", value=SORTS[0], options=SORTS),
        Input("csv", "Also save the list as CSV (optional)", "savefile", filetypes=[("CSV", "*.csv")],
              help="Opens in Excel; an existing file is never replaced"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
