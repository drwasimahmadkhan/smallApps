"""Video Thumbnail Extractor — save one frame from each of many videos."""
import core
from smallapps_win.files import split_paths, unique_path
from smallapps_win.images import output_dir, save_image, size_text
from smallapps_win.spec import Input, Result, fail, number

VIDEO_TYPES = [("Videos", " ".join("*" + e for e in core.VIDEO_EXT)), ("All files", "*.*")]
FORMATS = {"JPG": ".jpg", "PNG": ".png"}
MAX_VIDEOS = 2000


def compute(v: dict) -> Result:
    kind, value = core.parse_when(v["when"])
    width = int(number(v.get("width") or "0", "Width", integer=True, minimum=0, maximum=8000))
    if 0 < width < 16:
        fail("Width must be at least 16 px (or 0 to keep the video's size).")
    fmt = v.get("format") or "JPG"
    if fmt not in FORMATS:
        fail("Choose JPG or PNG.")
    files, folder = (v.get("files") or "").strip(), (v.get("folder") or "").strip()
    if not files and not folder:
        fail("Choose some videos or a folder of videos.")
    videos = core.find_videos(split_paths(files, "videos") if files else [], folder, bool(v.get("recursive")))
    if not videos:
        fail("No videos found in that folder.")
    if len(videos) > MAX_VIDEOS:
        fail(f"Found {len(videos):,} videos; choose at most {MAX_VIDEOS:,} at a time.")
    out = output_dir(v["out"], videos[0], "thumbnails")
    rows, ok = [], 0
    for p in videos:
        try:
            img, at, length, note = core.grab(p, kind, value, bool(v.get("skip_dark")))
            if width and img.width > width:
                from PIL import Image

                img = img.resize((width, max(1, int(img.height * width / img.width + 0.5))), Image.Resampling.LANCZOS)
            dest = save_image(img, unique_path(out / (p.stem + FORMATS[fmt])), 90)
        except (ValueError, OSError) as e:
            rows.append([p.name, f"Skipped: {e}", "", "", ""])
            continue
        ok += 1
        rows.append([p.name, dest.name, core.clock(at), f"{img.width}×{img.height}, {size_text(dest.stat().st_size)}",
                     note or "—"])
    return Result(items=[("Thumbnails saved", f"{ok} of {len(videos)}"),
                         ("Taken at", f"{value:g}% of each video" if kind == "percent" else core.clock(value)),
                         ("Folder", str(out))],
                  columns=["Video", "Saved as", "Frame at", "Size", "Note"], rows=rows,
                  note="Videos are only read, never changed. Some formats jump to the nearest key frame, "
                       "so the time can be a fraction of a second off.")


SPEC = {
    "slug": "video-thumbnail-extractor",
    "name": "Video Thumbnail Extractor",
    "tagline": "Save a frame from many videos",
    "button": "Save frames",
    "inputs": [
        Input("files", "Videos (pick files, or a folder below)", "files", filetypes=VIDEO_TYPES),
        Input("folder", "Or a folder of videos", "folder"),
        Input("recursive", "Include subfolders", "check", value=False),
        Input("when", "Take the frame at", value="10%",
              help="A share of each video (10%) or a time: 90, 1:30 or 0:01:30"),
        Input("skip_dark", "Skip dark frames (fades, black screens)", "check", value=True),
        Input("width", "Width (px, 0 = video size)", value="0", help="Larger frames are scaled down, never up"),
        Input("format", "Save as", "select", value="JPG", options=list(FORMATS)),
        Input("out", "Save into folder (empty = a new 'thumbnails' folder next to the videos)", "folder"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
